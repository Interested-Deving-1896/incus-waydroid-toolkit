"""Android image build adapter backed by the BDFS OS build engine.

The toolkit never installs a build engine implicitly. It invokes the configured
BDFS-compatible executable using the versioned JSON request/response contract
documented in docs/bdfs-build-backend.md.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from waydroid_toolkit.utils.android_shared import AndroidShared

_MANIFEST_FILENAME = "waydroid-image-manifest.json"
_REQUEST_PROTOCOL = "bdfs.android-build.v1"


def _find_bdfs_builder() -> str:
    """Resolve an explicitly configured BDFS executable; never auto-install it."""
    configured = os.environ.get("BDFS_BUILD_EXECUTABLE", "bdfs").strip()
    if not configured:
        raise RuntimeError("BDFS_BUILD_EXECUTABLE is empty; configure a BDFS build executable.")
    executable = shutil.which(configured)
    if executable is None:
        raise RuntimeError(
            f"BDFS build executable '{configured}' was not found. "
            "Install/configure BDFS separately; wdt will not install or substitute "
            "another build engine."
        )
    return executable


def read_manifest(manifest_path: Path) -> dict:
    """Read and validate a BDFS-produced Waydroid image manifest."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    version = data.get(AndroidShared.MANIFEST_VERSION, "")
    if not AndroidShared.is_manifest_version_supported(version):
        raise ValueError(
            f"Unsupported manifest version '{version}' in {manifest_path}. "
            f"Expected '{AndroidShared.MANIFEST_SCHEMA_VER}'."
        )
    variant = data.get(AndroidShared.MANIFEST_VARIANT, "")
    if not AndroidShared.is_known_variant(variant):
        raise ValueError(f"Unknown Android variant '{variant}' in manifest.")
    return data


def build_android_image(
    output_dir: Path,
    variant: str = AndroidShared.VARIANT_WAYDROID,
    arch: str = AndroidShared.ABI_X8664,
    avb_sign: bool = False,
    progress: Callable[[str], None] | None = None,
) -> dict:
    """Request an Android image build from BDFS and return its manifest.

    BDFS receives a JSON request on stdin and must return a manifest JSON object
    on stdout. Build logs belong on stderr. The adapter does not pass arbitrary
    CLI arguments, install packages, or invoke penguins-eggs.
    """
    if not AndroidShared.is_known_variant(variant):
        raise ValueError(
            f"Unknown variant '{variant}'. Valid values: waydroid, blissos, aosp, "
            "grapheneos, lineageos, cuttlefish, bassos, custom."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    executable = _find_bdfs_builder()
    request = {
        "protocol": _REQUEST_PROTOCOL,
        "operation": "build",
        "family": "android",
        "variant": variant,
        "architecture": arch,
        "output_directory": str(output_dir.resolve()),
        "avb_sign": bool(avb_sign),
    }
    command = [executable, "build", "android", "--request-stdin"]
    if progress:
        progress(f"Submitting {variant}/{arch} build request to BDFS.")

    result = subprocess.run(
        command,
        input=json.dumps(request),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or "no diagnostic output"
        raise RuntimeError(f"BDFS Android build failed with exit code {result.returncode}: {detail}")

    try:
        manifest_data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("BDFS returned invalid manifest JSON on stdout.") from exc

    manifest_path = output_dir / _MANIFEST_FILENAME
    manifest_path.write_text(
        json.dumps(manifest_data, indent=2, sort_keys=True) + "\\n",
        encoding="utf-8",
    )
    if progress:
        progress("Validating BDFS image manifest...")
    return read_manifest(manifest_path)
