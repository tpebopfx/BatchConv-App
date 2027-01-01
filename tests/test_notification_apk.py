import shlex
from configparser import ConfigParser
from pathlib import Path
from xml.etree import ElementTree

import pytest

from scripts.check_android_apk import NOTIFICATION_PERMISSIONS, check_processing_service

MANIFEST = """      E: service (line=72)
        A: android:name(0x01010003)="org.batchconv.bridge.ProcessingService"
        A: android:exported(0x01010010)=(type 0x12)0x0
        A: android:stopWithTask(0x0101036a)=(type 0x12)0xffffffff
        A: android:foregroundServiceType(0x01010599)=(type 0x11)0x2001
"""


def test_service_is_declared_for_android_packaging():
    config = ConfigParser(interpolation=None)
    config.read("buildozer.spec")
    app = config["app"]
    enabled = {"android.permission." + x.strip() for x in app["android.permissions"].split(",")}
    assert enabled == NOTIFICATION_PERMISSIONS | {"android.permission.INTERNET"}
    (arg,) = shlex.split(app["p4a.extra_args"])
    prefix = "--extra-manifest-application-xml="
    assert arg.startswith(prefix)
    android = "http://schemas.android.com/apk/res/android"
    xml = arg.removeprefix(prefix)
    (service,) = ElementTree.fromstring(f'<application xmlns:android="{android}">{xml}</application>')
    assert service.tag == "service"
    assert {k.removeprefix("{" + android + "}"): v for k, v in service.attrib.items()} == {
        "name": "org.batchconv.bridge.ProcessingService",
        "exported": "false",
        "stopWithTask": "true",
        "foregroundServiceType": "dataSync|mediaProcessing",
    }
    assert Path("android_res/drawable/bc_status.xml").is_file()
    check_processing_service(MANIFEST, enabled)


@pytest.mark.parametrize("missing", sorted(NOTIFICATION_PERMISSIONS))
def test_missing_notification_permission_is_rejected(missing):
    with pytest.raises(ValueError, match="Missing processing"):
        check_processing_service(MANIFEST, NOTIFICATION_PERMISSIONS - {missing})


@pytest.mark.parametrize(
    "bad",
    [
        "",
        MANIFEST * 2,
        MANIFEST.replace(")0x0\n", ")0xffffffff\n"),
        MANIFEST.replace("0x2001", "0x1"),
        MANIFEST.replace("0xffffffff", "0x0"),
        MANIFEST + '        A: android:process(0x01010011)=":other"\n',
    ],
)
def test_unsafe_processing_service_is_rejected(bad):
    with pytest.raises(ValueError, match="ProcessingService"):
        check_processing_service(bad, NOTIFICATION_PERMISSIONS)
