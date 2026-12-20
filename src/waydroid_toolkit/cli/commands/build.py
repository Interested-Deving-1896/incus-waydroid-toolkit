"""wdt build — request an Android image build from BDFS."""

from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from waydroid_toolkit.modules.builder.builder import build_android_image
from waydroid_toolkit.utils.android_shared import AndroidShared

console = Console()

_VALID_VARIANTS = [
    AndroidShared.VARIANT_WAYDROID,
    AndroidShared.VARIANT_BLISSOS,
    AndroidShared.VARIANT_AOSP,
    AndroidShared.VARIANT_GRAPHENEOS,
    AndroidShared.VARIANT_LINEAGEOS,
    AndroidShared.VARIANT_CUTTLEFISH,
    AndroidShared.VARIANT_BASSOS,
    AndroidShared.VARIANT_CUSTOM,
]
_VALID_ARCHES = [
    AndroidShared.ABI_X8664,
    AndroidShared.ABI_ARM64,
    AndroidShared.ABI_X86,
    AndroidShared.ABI_ARM32,
    AndroidShared.ABI_RISCV64,
]


@click.command("build")
@click.option("--variant", type=click.Choice(_VALID_VARIANTS),
              default=AndroidShared.VARIANT_WAYDROID, show_default=True,
              help="Android target family to request from BDFS.")
@click.option("--arch", type=click.Choice(_VALID_ARCHES),
              default=AndroidShared.ABI_X8664, show_default=True,
              help="Target CPU ABI.")
@click.option("--output", type=click.Path(path_type=Path),
              default=Path.home() / "waydroid-images", show_default=True,
              help="Directory for image files and the BDFS manifest.")
@click.option("--avb-sign", is_flag=True,
              help="Request AVB signing from the configured BDFS policy.")
def cmd(variant: str, arch: str, output: Path, avb_sign: bool) -> None:
    """Build an Android image through BDFS (requires a separately installed backend)."""
    def progress(msg: str) -> None:
        console.print(f"  [cyan]→[/cyan] {msg}")

    console.print(
        f"[bold]Requesting Android build[/bold] "
        f"(variant=[green]{variant}[/green], arch=[green]{arch}[/green])"
    )
    try:
        manifest = build_android_image(
            output_dir=output,
            variant=variant,
            arch=arch,
            avb_sign=avb_sign,
            progress=progress,
        )
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Build failed:[/red] {exc}")
        raise SystemExit(1) from exc

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()
    table.add_row("Variant", manifest.get(AndroidShared.MANIFEST_VARIANT, ""))
    table.add_row("Arch", manifest.get(AndroidShared.MANIFEST_ARCH, ""))
    table.add_row("Android version", manifest.get(AndroidShared.MANIFEST_ANDROID_VER, ""))
    table.add_row("Build ID", manifest.get(AndroidShared.MANIFEST_BUILD_ID, ""))
    table.add_row("AVB signed", str(manifest.get(AndroidShared.MANIFEST_AVB_SIGNED, False)))
    table.add_row("system.img", manifest.get(AndroidShared.MANIFEST_SYSTEM_IMG, ""))
    table.add_row("Manifest", str(output / "waydroid-image-manifest.json"))
    console.print("\\n[green]BDFS build request completed.[/green]")
    console.print(table)
    console.print(
        f"\\nRun [bold]wdt install --from-manifest "
        f"{output / 'waydroid-image-manifest.json'}[/bold] to install the image."
    )
