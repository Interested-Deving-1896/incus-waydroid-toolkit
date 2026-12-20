"""Tests for the BDFS-backed Android builder."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from waydroid_toolkit.modules.builder.builder import build_android_image, read_manifest
from waydroid_toolkit.utils.android_shared import AndroidShared

_VALID_MANIFEST = {
    AndroidShared.MANIFEST_VERSION: AndroidShared.MANIFEST_SCHEMA_VER,
    AndroidShared.MANIFEST_ARCH: "x86_64",
    AndroidShared.MANIFEST_VARIANT: "waydroid",
    AndroidShared.MANIFEST_ANDROID_VER: "14",
    AndroidShared.MANIFEST_SDK_LEVEL: "34",
    AndroidShared.MANIFEST_BUILD_ID: "TEST.001",
    AndroidShared.MANIFEST_SYSTEM_IMG: "/tmp/system.img",
    AndroidShared.MANIFEST_BOOT_IMG: "/tmp/boot.img",
    AndroidShared.MANIFEST_VENDOR_IMG: "",
    AndroidShared.MANIFEST_AVB_SIGNED: False,
    AndroidShared.MANIFEST_AVB_ALGO: "",
    AndroidShared.MANIFEST_SOURCE_TYPE: "build-output",
    AndroidShared.MANIFEST_BUILT_AT: "2025-01-01T00:00:00Z",
}


class TestReadManifest:
    def test_reads_valid_manifest(self, tmp_path: Path) -> None:
        path = tmp_path / "manifest.json"
        path.write_text(json.dumps(_VALID_MANIFEST))
        assert read_manifest(path)[AndroidShared.MANIFEST_ARCH] == "x86_64"

    def test_rejects_missing_manifest(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            read_manifest(tmp_path / "missing.json")

    def test_rejects_invalid_json(self, tmp_path: Path) -> None:
        path = tmp_path / "bad.json"
        path.write_text("{")
        with pytest.raises(json.JSONDecodeError):
            read_manifest(path)

    def test_rejects_unsupported_version(self, tmp_path: Path) -> None:
        data = {**_VALID_MANIFEST, AndroidShared.MANIFEST_VERSION: "99"}
        path = tmp_path / "manifest.json"
        path.write_text(json.dumps(data))
        with pytest.raises(ValueError, match="Unsupported manifest version"):
            read_manifest(path)


class TestBuildAndroidImage:
    def test_rejects_unknown_variant(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="Unknown variant"):
            build_android_image(tmp_path, variant="not-real")

    def test_fails_closed_when_bdfs_os_backend_missing(self, tmp_path: Path) -> None:
        with patch.dict("os.environ", {"BDFS_OS_BUILD_EXECUTABLE": "bdfs-os-not-installed"}):
            with patch("waydroid_toolkit.modules.builder.builder.shutil.which", return_value=None):
                with pytest.raises(RuntimeError, match="will not install"):
                    build_android_image(tmp_path)

    def test_invokes_dedicated_bdfs_os_protocol(self, tmp_path: Path) -> None:
        completed = MagicMock(returncode=0, stdout=json.dumps(_VALID_MANIFEST), stderr="")
        with patch("waydroid_toolkit.modules.builder.builder._find_bdfs_builder",
                   return_value="/usr/bin/bdfs-os"):
            with patch("waydroid_toolkit.modules.builder.builder.subprocess.run",
                       return_value=completed) as run:
                result = build_android_image(tmp_path, variant="waydroid", arch="x86_64")
        args, kwargs = run.call_args
        assert args[0] == ["/usr/bin/bdfs-os", "build", "android", "--request-stdin"]
        request = json.loads(kwargs["input"])
        assert request["protocol"] == "bdfs.android-build.v1"
        assert request["family"] == "android"
        assert request["variant"] == "waydroid"
        assert result[AndroidShared.MANIFEST_ARCH] == "x86_64"
        manifest = json.loads((tmp_path / "waydroid-image-manifest.json").read_text())
        assert manifest[AndroidShared.MANIFEST_VARIANT] == "waydroid"

    def test_reports_backend_failure(self, tmp_path: Path) -> None:
        completed = MagicMock(returncode=2, stdout="", stderr="target is not qualified")
        with patch("waydroid_toolkit.modules.builder.builder._find_bdfs_builder",
                   return_value="/usr/bin/bdfs-os"):
            with patch("waydroid_toolkit.modules.builder.builder.subprocess.run",
                       return_value=completed):
                with pytest.raises(RuntimeError, match="target is not qualified"):
                    build_android_image(tmp_path)

    def test_rejects_non_json_backend_output(self, tmp_path: Path) -> None:
        completed = MagicMock(returncode=0, stdout="build finished", stderr="")
        with patch("waydroid_toolkit.modules.builder.builder._find_bdfs_builder",
                   return_value="/usr/bin/bdfs-os"):
            with patch("waydroid_toolkit.modules.builder.builder.subprocess.run",
                       return_value=completed):
                with pytest.raises(RuntimeError, match="invalid manifest JSON"):
                    build_android_image(tmp_path)
