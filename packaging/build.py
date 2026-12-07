"""Cross-platform local & CI packaging script for Roostime.

Produces native artifacts for the current host OS and CPU architecture:
  - macOS (x64 / arm64): dist/Roostime-<version>-macos-<arch>.dmg
  - Windows (x64 / arm64): dist/Roostime-<version>-win-<arch>.exe
  - Linux (x64 / arm64): dist/Roostime-<version>-linux-<arch>.tar.gz (+ .AppImage if appimagetool available)
"""

from __future__ import annotations

import os
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
DIST_DIR = ROOT_DIR / "dist"
SPEC_PATH = ROOT_DIR / "packaging" / "roostime.spec"

sys.path.insert(0, str(SRC_DIR))
from roostime import APP_NAME, __version__  # noqa: E402


def normalized_arch() -> str:
    machine = platform.machine().lower()
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("amd64", "x86_64", "x64"):
        return "x64"
    return machine


def run(cmd: list[str], env: dict[str, str] | None = None) -> None:
    print(f"+ {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(ROOT_DIR), check=True, env=env)


def build_macos_dmg(arch: str) -> Path:
    app_bundle = DIST_DIR / f"{APP_NAME}.app"
    if not app_bundle.exists():
        raise FileNotFoundError(f"Expected macOS app bundle at {app_bundle}")

    dmg_path = DIST_DIR / f"{APP_NAME}-{__version__}-macos-{arch}.dmg"
    if dmg_path.exists():
        dmg_path.unlink()

    with tempfile.TemporaryDirectory(prefix="roostime_dmg_") as tmp:
        staging = Path(tmp) / "dmg_root"
        staging.mkdir()
        shutil.copytree(app_bundle, staging / f"{APP_NAME}.app", symlinks=True)
        os.symlink("/Applications", staging / "Applications")

        run(
            [
                "hdiutil",
                "create",
                "-volname",
                APP_NAME,
                "-srcfolder",
                str(staging),
                "-ov",
                "-format",
                "UDZO",
                str(dmg_path),
            ]
        )
    return dmg_path


def build_windows_exe(arch: str) -> Path:
    raw_exe = DIST_DIR / f"{APP_NAME}.exe"
    if not raw_exe.exists():
        raise FileNotFoundError(f"Expected Windows executable at {raw_exe}")

    target_exe = DIST_DIR / f"{APP_NAME}-{__version__}-win-{arch}.exe"
    if target_exe.exists():
        target_exe.unlink()
    shutil.copy2(raw_exe, target_exe)
    return target_exe


def build_linux_packages(arch: str) -> list[Path]:
    bundle_dir = DIST_DIR / APP_NAME
    if not bundle_dir.exists():
        raise FileNotFoundError(f"Expected Linux bundle dir at {bundle_dir}")

    outputs: list[Path] = []

    # 1. Portable .tar.gz archive
    tar_path = DIST_DIR / f"{APP_NAME}-{__version__}-linux-{arch}.tar.gz"
    if tar_path.exists():
        tar_path.unlink()
    with tarfile.open(tar_path, "w:gz") as tf:
        tf.add(bundle_dir, arcname=f"{APP_NAME}-{__version__}-linux-{arch}")
    outputs.append(tar_path)

    # 2. Optional .AppImage if appimagetool is installed
    appimagetool = os.environ.get("APPIMAGETOOL") or shutil.which("appimagetool")
    if appimagetool:
        appimage_path = DIST_DIR / f"{APP_NAME}-{__version__}-linux-{arch}.AppImage"
        if appimage_path.exists():
            appimage_path.unlink()

        with tempfile.TemporaryDirectory(prefix="roostime_appdir_") as tmp:
            appdir = Path(tmp) / f"{APP_NAME}.AppDir"
            usr_bin = appdir / "usr" / "bin"
            shutil.copytree(bundle_dir, usr_bin, symlinks=True)

            desktop_src = ROOT_DIR / "packaging" / "linux" / "roostime.desktop"
            shutil.copy2(desktop_src, appdir / "roostime.desktop")

            icon_src = ROOT_DIR / "packaging" / "generated" / "icon_256.png"
            if icon_src.exists():
                shutil.copy2(icon_src, appdir / "roostime.png")

            apprun = appdir / "AppRun"
            apprun.write_text(
                '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/Roostime" "$@"\n',
                encoding="utf-8",
            )
            apprun.chmod(apprun.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

            env = os.environ.copy()
            env["ARCH"] = "aarch64" if arch == "arm64" else "x86_64"
            run([appimagetool, "--appimage-extract-and-run", str(appdir), str(appimage_path)], env=env)
        outputs.append(appimage_path)

    return outputs


def main() -> int:
    arch = normalized_arch()
    print(f"Building {APP_NAME} v{__version__} for {sys.platform} ({arch})...")

    # 1. Generate platform icons from icon.svg
    run([sys.executable, str(ROOT_DIR / "packaging" / "generate_icons.py")])

    # 2. Run PyInstaller
    run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            str(SPEC_PATH),
        ]
    )

    # 3. Create platform distribution package
    if sys.platform == "darwin":
        artifact = build_macos_dmg(arch)
        print(f"Created macOS DMG: {artifact}")
    elif sys.platform == "win32":
        artifact = build_windows_exe(arch)
        print(f"Created Windows EXE: {artifact}")
    else:
        artifacts = build_linux_packages(arch)
        for art in artifacts:
            print(f"Created Linux package: {art}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
