"""Diagnostic GPL build. No network, OpenSSL or nonfree in FFmpeg."""

from pathlib import Path

import sh
from pythonforandroid.recipes.ffmpeg import FFMpegRecipe
from pythonforandroid.toolchain import shprint
from pythonforandroid.util import current_directory


class MobileFFmpeg(FFMpegRecipe):
    version = "8.0.2"
    url = "https://ffmpeg.org/releases/ffmpeg-{version}.tar.xz"
    sha256sum = "5d16962332603c427b3d0887fc12b9166d6ee2cb1108b1865dd2d5eb06a09505"
    depends = [("sdl2", "sdl3"), "libx264", "lame", "opus"]
    patches = []
    built_libraries = {**FFMpegRecipe.built_libraries, "libffprobebin.so": "./lib"}

    def build_arch(self, arch):
        with current_directory(self.get_build_dir(arch.arch)):
            env = arch.get_env()
            roots = [
                Path(self.get_recipe(name, self.ctx).get_build_dir(arch.arch)) / sub
                for name, sub in (("libx264", "."), ("opus", "out"), ("lame", "out"))
            ]
            env["PKG_CONFIG_LIBDIR"] = ":".join(str(p / "lib/pkgconfig") for p in roots)
            env["PKG_CONFIG_PATH"] = ""
            ndk = self.ctx.ndk
            flags = [
                "--disable-network",
                "--disable-openssl",
                "--disable-autodetect",
                "--disable-nonfree",
                "--enable-gpl",
                "--enable-libx264",
                "--enable-libopus",
                "--enable-libmp3lame",
                "--pkg-config=pkg-config",
                "--pkg-config-flags=--static",
                "--disable-doc",
                "--disable-debug",
                "--enable-pic",
                "--enable-shared",
                "--disable-static",
                "--disable-symver",
                "--enable-small",
                "--target-os=android",
                "--enable-cross-compile",
                f"--cross-prefix={arch.target}-",
                "--arch=aarch64",
                "--enable-neon",
                f"--strip={ndk.llvm_strip}",
                f"--nm={ndk.llvm_nm}",
                f"--sysroot={ndk.sysroot}",
                f"--prefix={Path.cwd()}",
                "--extra-cflags=" + " ".join(f"-I{p}/include" for p in roots),
                "--extra-ldflags=-Wl,-z,max-page-size=16384 " + " ".join(f"-L{p}/lib" for p in roots),
            ]
            shprint(sh.Command("./configure"), *flags, _env=env)
            shprint(sh.make, "-j4", _env=env)
            shprint(sh.make, "install", _env=env)
            for binary in ("ffmpeg", "ffprobe"):
                shprint(sh.cp, binary, f"./lib/lib{binary}bin.so")


recipe = MobileFFmpeg()
