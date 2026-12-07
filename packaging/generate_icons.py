"""Generate PNG, ICO (Windows), and ICNS (macOS) application icons from icon.svg."""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

# Ensure headless execution works in CI environments without a display server
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT_DIR = Path(__file__).resolve().parent.parent
PNG_SRC_PATH = ROOT_DIR / "src" / "roostime" / "assets" / "icon.png"
SVG_PATH = ROOT_DIR / "src" / "roostime" / "assets" / "icon.svg"
OUT_DIR = ROOT_DIR / "packaging" / "generated"


def render_icon_to_png_bytes(size: int) -> bytes:
    if PNG_SRC_PATH.exists():
        src = QImage(str(PNG_SRC_PATH))
        if src.isNull():
            raise RuntimeError(f"Invalid PNG asset: {PNG_SRC_PATH}")
        image = src.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    else:
        renderer = QSvgRenderer(str(SVG_PATH))
        if not renderer.isValid():
            raise RuntimeError(f"Invalid SVG asset: {SVG_PATH}")

        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)

        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter)
        painter.end()

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")
    return bytes(buf.data())


def write_ico(ico_path: Path) -> None:
    """Write a multi-resolution PNG-encoded Windows .ico file."""
    sizes = (16, 32, 48, 64, 128, 256)
    images = [(sz, render_icon_to_png_bytes(sz)) for sz in sizes]

    header = struct.pack("<HHH", 0, 1, len(images))
    entries = bytearray()
    payload = bytearray()
    offset = 6 + 16 * len(images)

    for sz, png_bytes in images:
        dim = 0 if sz >= 256 else sz
        entries.extend(
            struct.pack(
                "<BBBBHHII",
                dim,
                dim,
                0,
                0,
                1,
                32,
                len(png_bytes),
                offset,
            )
        )
        payload.extend(png_bytes)
        offset += len(png_bytes)

    ico_path.write_bytes(header + bytes(entries) + bytes(payload))


def write_icns(icns_path: Path) -> None:
    """Generate macOS .icns using iconutil."""
    iconset_dir = icns_path.with_suffix(".iconset")
    if iconset_dir.exists():
        shutil.rmtree(iconset_dir)
    iconset_dir.mkdir(parents=True, exist_ok=True)

    specs = [
        ("icon_16x16.png", 16),
        ("icon_16x16@2x.png", 32),
        ("icon_32x32.png", 32),
        ("icon_32x32@2x.png", 64),
        ("icon_128x128.png", 128),
        ("icon_128x128@2x.png", 256),
        ("icon_256x256.png", 256),
        ("icon_256x256@2x.png", 512),
        ("icon_512x512.png", 512),
        ("icon_512x512@2x.png", 1024),
    ]
    for filename, sz in specs:
        (iconset_dir / filename).write_bytes(render_icon_to_png_bytes(sz))

    subprocess.run(
        ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(icns_path)],
        check=True,
    )
    shutil.rmtree(iconset_dir)


def generate_all() -> dict[str, Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    _ = app

    png_512 = OUT_DIR / "icon.png"
    png_256 = OUT_DIR / "icon_256.png"
    ico_path = OUT_DIR / "icon.ico"

    png_512.write_bytes(render_icon_to_png_bytes(512))
    png_256.write_bytes(render_icon_to_png_bytes(256))
    write_ico(ico_path)

    outputs = {"png": png_512, "png_256": png_256, "ico": ico_path}

    if sys.platform == "darwin" and shutil.which("iconutil"):
        icns_path = OUT_DIR / "icon.icns"
        write_icns(icns_path)
        outputs["icns"] = icns_path

    return outputs


if __name__ == "__main__":
    generated = generate_all()
    for kind, path in generated.items():
        print(f"Generated {kind}: {path}")
