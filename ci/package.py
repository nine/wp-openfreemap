#!/usr/bin/env python3
"""Build or verify the installable WP OpenFreeMap ZIP."""

import argparse
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
import stat
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
SLUG = "wp-openfreemap"
DIRECTORY_MODE = stat.S_IFDIR | 0o755
FILE_MODE = stat.S_IFREG | 0o644
PACKAGE_FILES = {
    "README.md",
    "openfreemap.php",
    "assets/loader.js",
    "assets/openfreemap.js",
    "vendor/maplibre-gl/LICENSE.txt",
    "vendor/maplibre-gl/maplibre-gl.css",
    "vendor/maplibre-gl/maplibre-gl.mjs",
    "vendor/maplibre-gl/maplibre-gl.mjs.map",
    "vendor/maplibre-gl/maplibre-gl-shared.mjs",
    "vendor/maplibre-gl/maplibre-gl-shared.mjs.map",
    "vendor/maplibre-gl/maplibre-gl-worker.mjs",
    "vendor/maplibre-gl/maplibre-gl-worker.mjs.map",
    "vendor/openfreemap/LICENSE.md",
    "vendor/openfreemap/styles/bright",
    "vendor/openfreemap/styles/dark",
    "vendor/openfreemap/styles/fiord",
    "vendor/openfreemap/styles/liberty",
    "vendor/openfreemap/styles/positron",
}


def build(archive):
    if archive.is_relative_to(ROOT) or archive.suffix != ".zip":
        raise ValueError("the output must be a .zip path outside the plugin checkout")

    checkout = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True
    ).rstrip("\n")
    if Path(checkout).resolve() != ROOT:
        raise ValueError("the plugin directory must be the root of a Git checkout")
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=ROOT, text=True
    ).strip()

    archive.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=archive.parent) as temp:
        source = Path(temp) / "plugin.tar"
        staged = Path(temp) / "plugin.zip"
        subprocess.run(
            ["git", "archive", "--format=tar", f"--prefix={SLUG}/", "-o", str(source), commit],
            cwd=ROOT,
            check=True,
        )
        write_zip(source, staged)
        verify(staged, report=False)
        staged.replace(archive)
    print(f"Built {archive} from Git commit {commit}")


def write_zip(source, staged):
    with tarfile.open(source, "r:") as export, ZipFile(staged, "w") as package:
        for member in export:
            if member.isdir():
                entry = ZipInfo(f"{member.name}/")
                entry.create_system = 3  # Unix
                entry.external_attr = (DIRECTORY_MODE << 16) | 0x10  # DOS directory flag
                package.writestr(entry, b"")
            elif member.isfile():
                entry = ZipInfo(member.name)
                entry.create_system = 3  # Unix
                entry.external_attr = FILE_MODE << 16
                entry.compress_type = ZIP_DEFLATED
                entry.file_size = member.size
                with export.extractfile(member) as payload, package.open(entry, "w") as output:
                    copyfileobj(payload, output)
            else:
                raise ValueError(f"unsupported Git archive entry: {member.name}")


def verify(archive, *, report=True):
    expected_files = {f"{SLUG}/{path}" for path in PACKAGE_FILES}
    expected_dirs = {
        f"{parent}/"
        for path in expected_files
        for parent in PurePosixPath(path).parents
        if parent != PurePosixPath(".")
    }
    expected_paths = expected_files | expected_dirs

    with ZipFile(archive) as package:
        seen = set()
        for item in package.infolist():
            path = item.filename
            if item.orig_filename != path or path not in expected_paths:
                raise ValueError(f"unexpected archive entry: {item.orig_filename!r}")
            if path in seen:
                raise ValueError(f"duplicate archive entry: {path}")
            seen.add(path)

            expected_mode = DIRECTORY_MODE if item.is_dir() else FILE_MODE
            mode = item.external_attr >> 16
            if item.create_system != 3 or mode != expected_mode:
                raise ValueError(
                    f"invalid Unix mode for {path}: expected {expected_mode:#o}, "
                    f"found {mode:#o} (ZIP creator system {item.create_system})"
                )
            if not item.is_dir() and item.file_size == 0:
                raise ValueError(f"empty package file: {path}")

        missing = expected_paths - seen
        if missing:
            raise ValueError(f"missing package entries: {', '.join(sorted(missing))}")
        corrupt = package.testzip()
        if corrupt:
            raise ValueError(f"corrupt package file: {corrupt}")
    if report:
        print(f"Verified {archive}: one {SLUG}/ directory with {len(expected_files)} package files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify"))
    parser.add_argument("zip", type=Path, help="path to the plugin ZIP")
    args = parser.parse_args()
    command = build if args.command == "build" else verify

    try:
        command(args.zip.resolve())
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError, tarfile.TarError) as error:
        parser.exit(1, f"{args.command}: {error}\n")


if __name__ == "__main__":
    main()
