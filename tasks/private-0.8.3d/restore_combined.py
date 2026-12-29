#!/usr/bin/env python3
"""Restore the exact build inputs for the archived combined Windows installer."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


FINAL_SHA = "3a938c32058a6473472e74eff685b03659add92fb75b2218cd5be46a5a45dde5"
BASE_SHA = "eac6f2f22b131ed843159d54a2af7481a344653a929f47dae095eef00069b9cc"
EDITIONS = {
    "THRUST-Windows-Installer-0.8.3d-r2.zip":
        "caae0379da99892cc78a919925afe90a2a567f5bc760b7bcc63612eda580856b",
    "THRUST-Steam-Demo-26630951-Windows-Installer-r3.zip":
        "0a35216c0b07708f63158ef1a2a92138c5dd7bd25a805803e2db9652bc53b6dd",
}
WORKERS = {"install.ps1", "Editions/Private/install.ps1", "Editions/SteamDemo/install.ps1"}


def digest(value):
    return hashlib.sha256(value).hexdigest()


def restore(final, inputs, destination):
    if digest(final.read_bytes()) != FINAL_SHA:
        raise ValueError("Unexpected final installer SHA-256")
    with ZipFile(final) as published, ZipFile(inputs) as retained:
        published_names = published.namelist()
        if len(set(published_names)) != len(published_names) or not (
            WORKERS | {"vnrevival-release.json"}
        ).issubset(published_names):
            raise ValueError("Unexpected final archive inventory")
        retained_names = retained.namelist()
        expected = set(EDITIONS) | {f"base/{name}" for name in WORKERS}
        if len(retained_names) != len(expected) or set(retained_names) != expected:
            raise ValueError("Unexpected recovery input inventory")
        editions = {name: retained.read(name) for name in EDITIONS}
        for name, contents in editions.items():
            if digest(contents) != EDITIONS[name]:
                raise ValueError(f"Incorrect installer input: {name}")
        destination.mkdir()
        base = destination / "THRUST-Windows-Installer-0.8.3d-ui-fixes.zip"
        with ZipFile(base, "x") as archive:
            for name in sorted(set(published_names) - {"vnrevival-release.json"}):
                contents = retained.read(f"base/{name}") if name in WORKERS else published.read(name)
                archive.writestr(ZipInfo(name, (2026, 1, 1, 0, 0, 0)), contents,
                                 compress_type=ZIP_DEFLATED, compresslevel=9)
        if digest(base.read_bytes()) != BASE_SHA:
            raise ValueError("Restored combined input SHA-256 differs from the pinned build")
        for name, contents in editions.items():
            with (destination / name).open("xb") as output:
                output.write(contents)
    return base


def reproduce(published, base, output):
    if output.exists() or output.is_symlink():
        raise ValueError("Rebuild output already exists")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "installer"))
    from build_both_editions import update_workers

    # Reuse the immutable release record only for byte-for-byte archive verification.
    with ZipFile(published) as archive:
        provenance = json.loads(archive.read("vnrevival-release.json"))
    update_workers(base, output, provenance)
    if digest(output.read_bytes()) != FINAL_SHA:
        raise ValueError("Rebuilt installer differs from the archived release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("final", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("destination", type=Path, help="A new directory for the verified build inputs.")
    parser.add_argument("--reproduce", metavar="OUTPUT", type=Path,
                        help="Rebuild the exact known release with its archived provenance.")
    args = parser.parse_args()
    base = restore(args.final, args.inputs, args.destination)
    if args.reproduce:
        reproduce(args.final, base, args.reproduce)
