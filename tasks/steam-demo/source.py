"""Export the Steam demo's serialized text from the verified local build."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "english-0.8.3"))
from extract import STEAM_DEMO_BUNDLE_VERSION, STEAM_DEMO_VERSION, read_assets, write_export

APP_ID = 5050020
BUILD_ID = 26630951
DEPOT_MANIFEST = "3124116937666337539"
INPUTS_SHA256 = "a6442de4e545416afe558127fdeea46cc4da1a1b5e97c501465f0247bb90c1e9"


def verified_stock(stock):
    receipt = json.loads((stock / "steam-inputs.json").read_text(encoding="utf-8-sig"))
    receipt["files"].sort(key=lambda row: row["path"])
    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()
    if sha256(canonical).hexdigest() != INPUTS_SHA256:
        raise ValueError("Unexpected Steam demo build or file inventory")
    actual = {path.relative_to(stock).as_posix() for path in stock.rglob("*") if path.is_file()}
    expected = {row["path"] for row in receipt["files"]} | {"steam-inputs.json"}
    if actual != expected or any(path.is_symlink() for path in stock.rglob("*")):
        raise ValueError("The Steam demo snapshot contains unexpected paths")
    for row in receipt["files"]:
        path = stock / row["path"]
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != row["sha256"]:
                raise ValueError(f"Steam demo input changed: {row['path']}")
    return receipt


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error(f"Output already exists: {args.output}")
    inputs = verified_stock(args.stock)
    extracted = read_assets(args.stock, bundle_version=STEAM_DEMO_BUNDLE_VERSION)
    write_export(args.output, STEAM_DEMO_VERSION, *extracted, {
        "steam_app": APP_ID,
        "steam_build": BUILD_ID,
        "steam_depot_manifest": DEPOT_MANIFEST,
        "steam_inputs_sha256": INPUTS_SHA256,
        "archive_inputs": inputs["files"],
    })


if __name__ == "__main__":
    main()
