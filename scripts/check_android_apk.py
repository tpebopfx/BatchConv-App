#!/usr/bin/env python3
"""Verify Android APK target SDK, APK zip alignment and ELF 16-KB PT_LOAD alignment."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import BytesHeaderParser
from pathlib import Path


def find_tool(name: str, roots: list[Path]) -> Path | None:
    on_path = shutil.which(name)
    if on_path:
        return Path(on_path)
    for root in roots:
        if root.exists():
            candidates = sorted(root.rglob(name), reverse=True)
            if candidates:
                return candidates[0]
    return None


def run(command: list[str]) -> str:
    result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}\n{result.stdout}")
    return result.stdout


def read_load_alignments(readelf: Path, library: Path) -> list[int]:
    output = run([str(readelf), "--program-headers", "--wide", str(library)])
    alignments = []
    for line in output.splitlines():
        if re.match(r"\s*LOAD\s", line):
            values = re.findall(r"0x[0-9a-fA-F]+", line)
            if values:
                if (int(values[0], 16) - int(values[1], 16)) % 16384:
                    raise RuntimeError("Inconsistent ELF load offsets")
                alignments.append(int(values[-1], 16))
    if not alignments:
        raise RuntimeError(f"No PT_LOAD segments were found in {library.name}")
    return alignments


def check_flags(flags):
    if b"--enable-nonfree" in flags or any(
        k not in flags
        for k in (b"--disable-network", b"--enable-libx264", b"--enable-libmp3lame", b"--enable-libopus")
    ):
        raise ValueError("Invalid FFmpeg configuration")


def tar_entries(archive, name):
    # python-for-android packages Python as a gzip tar named libpybundle.so.
    # Read members in memory. Never unpack paths supplied by an APK.
    with archive.open(name) as stream, tarfile.open(fileobj=stream, mode="r|gz") as bundle:
        for entry in bundle:
            if entry.isfile():
                if entry.size > 250_000_000:
                    raise ValueError("Unreasonable archive member size")
                yield entry.name, bundle.extractfile(entry).read()


def inspect_bundle(archive, components):
    versions = {}
    compiled = set()
    for path, data in tar_entries(archive, "lib/arm64-v8a/libpybundle.so"):
        if path.endswith(".dist-info/METADATA"):
            meta = BytesHeaderParser().parsebytes(data)
            if meta["Name"] and meta["Version"]:
                key = meta["Name"].lower()
                versions[key] = meta["Version"]
                components.append(
                    {
                        "type": "library",
                        "name": key,
                        "version": meta["Version"],
                        "purl": f"pkg:pypi/{key}@{meta['Version']}",
                    }
                )
        if path.endswith(".so"):
            compiled.add(Path(path).name.split(".")[0])
            yield path, data
    print("Python packages", versions)
    if versions.get("flask") != "3.1.3" or versions.get("pillow") != "13.0.0":
        raise ValueError("Unexpected or missing Flask/Pillow distribution")
    if not {"_imaging", "_webp", "_sqlite3"}.issubset(compiled):
        raise ValueError("Missing Pillow or SQLite module")
    root = Path(__file__).resolve().parents[1]
    catalog = json.loads((root / "ui/licenses.json").read_text(encoding="utf-8"))
    notices = {"ui/licenses.json"}
    covered = set()
    for entries in catalog.values():
        for item in entries:
            if "package" in item:
                covered.add(item["package"])
            notices.update("LICENSES/upstream/" + name for name in item["files"])
    if set(versions) - covered:
        raise ValueError("Missing Python package license entries")
    assets = set()
    for path, data in tar_entries(archive, "assets/private.tar"):
        name = path.removeprefix("./")
        assets.add(name)
        if name.startswith("ui/") and name.endswith((".js", ".css", ".html", ".json")):
            path = (root / name).resolve()
            if not path.is_relative_to(root / "ui") or not path.is_file() or path.read_bytes() != data:
                raise ValueError("Unexpected or outdated UI resource in APK")
        if name in notices and (root / name).read_bytes() != data:
            raise ValueError("Outdated license text in APK")
    check_modules(assets)
    if notices - assets:
        raise ValueError("Missing offline license files")
    print(f"Verified {len(notices) - 1} license files and the offline index")
    required = {
        "ui/app.js",
        "ui/messages.json",
        "ui/style.css",
        "ui/index.html",
        "colab/BatchConv_Encoder.ipynb",
    }
    required.update(
        path.relative_to(root).as_posix()
        for path in (root / "ui").rglob("*")
        if path.is_file() and path.suffix in {".css", ".js"}
    )
    if required - assets or not {"main.py", "main.pyc"}.intersection(assets):
        raise ValueError("Missing application resources")
    if any(name.endswith((".sqlite3", ".keystore", ".jks", ".env")) for name in assets):
        raise ValueError("Private files inside APK")


def check_modules(assets):
    root = Path(__file__).resolve().parents[1]
    modules = {p.relative_to(root).as_posix() for p in (root / "batchconv").rglob("*.py")}
    missing = sorted(m for m in modules if m not in assets and m + "c" not in assets)
    if missing:
        raise ValueError("Missing BatchConv modules: " + ", ".join(missing))
    if any(name.startswith("batchconv_server/") for name in assets):
        raise ValueError("Unexpected server code inside APK")
    print(f"Verified {len(modules)} BatchConv modules")


def all_libraries(archive, libraries, components):
    for name in libraries:
        if not name.endswith("/libpybundle.so"):
            yield name, archive.read(name)
    yield from inspect_bundle(archive, components)


NOTIFICATION_PERMISSIONS = {
    "android.permission.FOREGROUND_SERVICE",
    "android.permission.FOREGROUND_SERVICE_DATA_SYNC",
    "android.permission.FOREGROUND_SERVICE_MEDIA_PROCESSING",
    "android.permission.POST_NOTIFICATIONS",
    "android.permission.WAKE_LOCK",
}


def check_processing_service(manifest, permissions):
    missing = NOTIFICATION_PERMISSIONS - permissions
    if missing:
        raise ValueError("Missing processing permissions: " + ", ".join(sorted(missing)))
    services = re.findall(r"E: service\b[^\n]*\n((?: +A: [^\n]*\n?)+)", manifest)
    found = [s for s in services if '"org.batchconv.bridge.ProcessingService"' in s]
    if len(found) != 1:
        raise ValueError("Missing or duplicated ProcessingService")
    attributes = dict(
        re.findall(r"android:(\w+)\([^)]*\)=\(type 0x\w+\)(0x\w+)", found[0])
    )
    if (
        "android:process(" in found[0]
        or int(attributes.get("exported", "-1"), 0) != 0
        or int(attributes.get("stopWithTask", "0"), 0) != 0xFFFFFFFF
        or int(attributes.get("foregroundServiceType", "0"), 0) != 0x2001
    ):
        raise ValueError("ProcessingService must be private, in-process and limited to dataSync/mediaProcessing")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("apk", type=Path)
    parser.add_argument(
        "--android-home",
        type=Path,
        default=Path.home() / ".buildozer" / "android" / "platform" / "android-sdk",
    )
    parser.add_argument("--ndk-home", type=Path, default=None)
    parser.add_argument("--target-sdk", type=int, default=36)
    parser.add_argument("--package-id", default="org.batchconv.batchconv")
    parser.add_argument("--version-name", required=True)
    parser.add_argument("--sbom", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--release", action="store_true")
    mode.add_argument("--unsigned-release", action="store_true")
    parser.add_argument("--previous-code", type=int)
    parser.add_argument("--certificate", default="")
    args = parser.parse_args()

    if args.release or args.unsigned_release:
        if args.previous_code is None or args.previous_code < 0:
            raise SystemExit("Set the last published versionCode (0 only for first release)")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", args.certificate.replace(":", "")):
            raise SystemExit("Invalid release certificate fingerprint")
    apk = args.apk.resolve()
    if not apk.is_file():
        raise SystemExit(f"APK not found: {apk}")

    build_tools_root = args.android_home / "build-tools"
    roots = [build_tools_root]
    zipalign = find_tool("zipalign", roots)
    apksigner = find_tool("apksigner", roots)
    aapt = find_tool("aapt", roots)
    if not all((zipalign, apksigner, aapt)):
        raise SystemExit("Could not locate zipalign, apksigner and aapt under Android SDK build-tools")

    print("[1/5] APK ZIP alignment")
    print(run([str(zipalign), "-c", "-P", "16", "-v", "4", str(apk)]))

    print("[2/5] APK signature")
    if args.unsigned_release:
        print("Unsigned preflight only. Signed verification still required.")
    else:
        signature = run([str(apksigner), "verify", "--verbose", "--print-certs", str(apk)])
    if args.release:
        for scheme in ("v2", "v3"):
            if not re.search(rf"^Verified using {scheme} scheme .+: true$", signature, re.M):
                raise SystemExit(f"Missing verified {scheme} signature")
        digests = re.findall(r"Signer #\d+ certificate SHA-256 digest: ([a-f0-9]+)", signature, re.I)
        expected = args.certificate.lower().replace(":", "")
        if [s.lower() for s in digests] != [expected]:
            raise SystemExit("Unexpected signing key")

    print("[3/5] Target SDK")
    badging = run([str(aapt), "dump", "badging", str(apk)])
    match = re.search(r"targetSdkVersion:'(\d+)'", badging)
    if not match:
        raise SystemExit("targetSdkVersion missing from aapt badging output")
    target = int(match.group(1))
    print(f"targetSdkVersion={target}")
    if target != args.target_sdk:
        raise SystemExit(f"APK target SDK {target} differs from required {args.target_sdk}")
    code = re.search(r"versionCode='(\d+)'", badging)
    if "sdkVersion:'24'" not in badging or not code or int(code[1]) <= (args.previous_code or 0):
        raise SystemExit("Invalid minSdk or versionCode")
    if (args.release or args.unsigned_release) and "application-debuggable" in badging:
        raise SystemExit("Debuggable release")
    manifest = run([str(aapt), "dump", "xmltree", str(apk), "AndroidManifest.xml"])
    if "networkSecurityConfig" not in manifest:
        raise SystemExit("Missing network security config")
    if not re.search(r"android:allowBackup.*(?:0x0+|false)\s*$", manifest, re.MULTILINE):
        raise SystemExit("Unsafe Android backup setting")
    if not re.search(r"android:extractNativeLibs.*(?:0xffffffff|true)\s*$", manifest, re.MULTILINE):
        raise SystemExit("Native extraction is required by FFmpeg")
    print(f"versionCode={code[1]} minSdk=24 allowBackup=false extractNativeLibs=true")
    package_match = re.search(r"^package: name='([^']+)'", badging, re.MULTILINE)
    version_match = re.search(r"^package:.*?versionName='([^']*)'", badging, re.MULTILINE)
    if not package_match or package_match.group(1) != args.package_id:
        raise SystemExit(
            f"Unexpected applicationId: {package_match.group(1) if package_match else 'missing'}"
        )
    if not version_match or version_match.group(1) != args.version_name:
        raise SystemExit(f"Unexpected versionName: {version_match.group(1) if version_match else 'missing'}")
    print(f"applicationId={package_match.group(1)} versionName={version_match.group(1)}")

    print("[4/5] Manifest and permissions")
    permission_dump = run([str(aapt), "dump", "permissions", str(apk)])
    permissions = set(re.findall(r"uses-permission(?:-sdk-\d+)?\s*:\s*name='([^']+)'", permission_dump))
    if "android.permission.INTERNET" not in permissions:
        raise SystemExit("INTERNET permission is required for the local loopback WebView server")
    forbidden_permissions = {
        "android.permission.READ_EXTERNAL_STORAGE",
        "android.permission.WRITE_EXTERNAL_STORAGE",
        "android.permission.MANAGE_EXTERNAL_STORAGE",
        "android.permission.READ_MEDIA_IMAGES",
        "android.permission.READ_MEDIA_VIDEO",
        "android.permission.READ_MEDIA_AUDIO",
        "android.permission.READ_MEDIA_VISUAL_USER_SELECTED",
        "android.permission.READ_MEDIA_DOCUMENTS",
        "android.permission.ACCESS_MEDIA_LOCATION",
    }
    unexpected = sorted(
        (permissions & forbidden_permissions)
        | (
            permissions
            - NOTIFICATION_PERMISSIONS
            - {"android.permission.INTERNET", args.package_id + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"}
        )
    )
    if unexpected:
        raise SystemExit("Unexpected broad storage/media permissions: " + ", ".join(unexpected))
    check_processing_service(manifest, permissions)
    print("Permissions: " + ", ".join(sorted(permissions)))

    print("[5/5] ELF PT_LOAD 16-KB alignment")
    ndk_home = args.ndk_home
    if ndk_home is None:
        candidates = [
            p
            for p in (Path.home() / ".buildozer" / "android" / "platform").glob("android-ndk-r*")
            if p.is_dir()
        ]
        if not candidates:
            raise SystemExit("Android NDK was not found. Pass --ndk-home explicitly.")
        ndk_home = sorted(candidates)[-1]
    readelf_candidates = list((ndk_home / "toolchains" / "llvm" / "prebuilt").glob("*/bin/llvm-readelf"))
    if not readelf_candidates:
        raise SystemExit(f"llvm-readelf not found under {ndk_home}")
    readelf = readelf_candidates[0]

    with zipfile.ZipFile(apk) as archive, tempfile.TemporaryDirectory(prefix="batchconv-apk-") as temp:
        libraries = [name for name in archive.namelist() if name.endswith(".so")]
        if archive.testzip() is not None:
            raise SystemExit("Corrupt APK")
        abis = {p.split("/")[1] for p in libraries if p.startswith("lib/")}
        if abis != {"arm64-v8a"}:
            raise SystemExit("Unexpected ABI")
        expected = {"libffmpegbin.so", "libffprobebin.so", "libwebp.so", "libsharpyuv.so", "libavcodec.so"}
        if not expected.issubset({Path(p).name for p in libraries}):
            raise SystemExit("Missing media libraries")
        classes = b"".join(archive.read(n) for n in archive.namelist() if n.endswith(".dex"))
        for cls in (b"BatchConvBridge;", b"BatchConvWebViewClient;", b"DocumentTransfers;", b"ProjectLink;"):
            if cls not in classes:
                raise SystemExit("Missing bridge class")
        if not libraries:
            raise SystemExit("APK contains no native shared libraries; verify the package contents")
        components = []
        for name, data in all_libraries(archive, libraries, components):
            if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\xb7\x00":
                raise ValueError(f"Not AArch64 ELF: {name}")
            components.append(
                {
                    "type": "file",
                    "name": name,
                    "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(data).hexdigest()}],
                }
            )
            extracted = Path(temp) / "member.so"
            extracted.write_bytes(data)
            if Path(name).name == "libavutil.so":
                flags = extracted.read_bytes()
                check_flags(flags)
            alignments = read_load_alignments(readelf, extracted)
            smallest = min(alignments)
            print(f"{name}: PT_LOAD alignments={','.join(hex(v) for v in alignments)}")
            if smallest < 0x4000 or any(value % 0x4000 for value in alignments):
                raise SystemExit(f"16-KB ELF alignment check failed for {name}")

    if args.sbom:
        document = {
            "bomFormat": "CycloneDX",
            "specVersion": "1.5",
            "version": 1,
            "metadata": {
                "component": {
                    "type": "application",
                    "name": args.package_id,
                    "version": args.version_name,
                    "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(apk.read_bytes()).hexdigest()}],
                }
            },
            "components": components,
        }
        args.sbom.write_text(json.dumps(document, indent=2) + "\n")
    print("APK verification passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, tarfile.TarError, zipfile.BadZipFile) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
