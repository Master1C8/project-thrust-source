"""Package the verified Steam-demo patch using the normal Windows launcher."""

from argparse import ArgumentParser
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from source import APP_ID, BUILD_ID, INPUTS_SHA256, ROOT, STEAM_DEMO_VERSION, verified_stock

sys.path.insert(0, str(ROOT / "installer"))
from build_windows import WINDOWS, compile_launcher, copy_payload, download_tools, fingerprint, write_zip

PACKAGE = "VNRevival.ProjectThrust.SteamDemo.26630951"
MANAGED = ("Assembly-CSharp.dll", "Unity.TextMeshPro.dll", "Thrust.ExtraText.dll", "Thrust.ScriptLayout.dll")
ASSET = "sharedassets0.assets"


def read_json(path):
    return json.loads(path.read_bytes())


def stage_packs(packs, payload, report):
    ui = (WINDOWS / "ThrustInstaller.c").read_text(encoding="utf-8")
    codes = re.findall(r'L"([^"]+)"', ui.split("runtimeCodes[] = {", 1)[1].split("};", 1)[0])
    if len(codes) != 30 or set(codes) != report["locales"].keys():
        raise ValueError("Demo package and language picker disagree")
    roster = []
    for code in codes:
        info = report["locales"][code]
        name = info["output"]
        pack = packs / name
        if Path(name).name != name or fingerprint(pack) != info["sha256"]:
            raise ValueError(f"Unexpected demo LangPack: {code}")
        with ZipFile(pack) as archive:
            manifest = dict(line.split("=", 1) for line in archive.read("manifest.txt").decode("utf-8").splitlines()
                            if "=" in line)
            if (manifest["code"] != code or manifest["game_version"] != STEAM_DEMO_VERSION
                    or f"ThrustExtra-{STEAM_DEMO_VERSION}.tsv" not in archive.namelist()):
                raise ValueError(f"Unexpected demo LangPack manifest: {code}")
        relative = f"LangPacks/{name}"
        copy_payload(pack, payload, relative)
        roster.append({"runtimeCode": code, "file": {"root": "language", "path": name, "payloadPath": relative,
                       "originalSHA256": "", "payloadSHA256": info["sha256"]}})
    return roster


def stage_delta(stock, fonts, payload, encoder, stamp, work):
    original = stock / ASSET
    patched = fonts / ASSET
    before, after = fingerprint(original), fingerprint(patched)
    if before != stamp["stock_asset_sha256"] or after != stamp["asset_sha256"]:
        raise ValueError("The demo font asset does not match the verified build")
    relative = "Fonts/original.vcdiff"
    delta = payload / relative
    delta.parent.mkdir()
    subprocess.run([encoder, "-D", "-A", "-S", "none", "-e", "-s", original, patched, delta], check=True)
    decoded = work / "decoded.assets"
    subprocess.run([encoder, "-D", "-d", "-s", original, delta, decoded], check=True)
    if fingerprint(decoded) != after:
        raise ValueError("Demo font delta failed exact decode")
    return {"root": "game", "path": ASSET, "originalSHA256": before, "payloadSHA256": after,
            "deltas": [{"path": relative, "sourceSHA256": before}]}


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("stock", "packs", "managed", "fonts", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--tool-cache", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error(f"Output already exists: {args.output}")
    stock = verified_stock(args.stock)
    originals = {row["path"]: row["sha256"] for row in stock["files"]}
    report = read_json(args.packs / "coverage.json")
    stamp = read_json(args.fonts / "verification.json")
    if report["steam_inputs_sha256"] != INPUTS_SHA256 or stamp["steam_inputs_sha256"] != INPUTS_SHA256:
        raise ValueError("All inputs must use the same Steam demo build")

    with TemporaryDirectory(prefix=".steam-demo-installer-", dir=args.output.parent) as temporary:
        work = Path(temporary).resolve()
        package = work / "package"
        payload = package / "Resources/LocalizationPayload"
        payload.mkdir(parents=True)
        languages = stage_packs(args.packs, payload, report)
        files = []
        for name in MANAGED:
            path = f"Managed/{name}"
            relative = f"Runtime/{path}"
            source = args.managed / name
            copy_payload(source, payload, relative)
            files.append({"root": "game", "path": path, "payloadPath": relative,
                          "originalSHA256": originals.get(path, ""), "payloadSHA256": fingerprint(source)})
        encoder = download_tools(args.tool_cache, work, payload)
        files.append(stage_delta(args.stock.resolve(), args.fonts.resolve(), payload, encoder, stamp, work))
        copy_payload(args.fonts / "OFL-1.1.txt", payload, "OFL-1.1.txt")
        artifacts = [{"path": path.relative_to(payload).as_posix(), "sha256": fingerprint(path)}
                     for path in sorted(payload.rglob("*")) if path.is_file()]
        config = {"schemaVersion": 1, "packageID": PACKAGE, "payloadReady": True,
                  "languages": languages, "files": files, "artifacts": artifacts}
        (package / "Resources/PackageConfig.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        compile_launcher(work, package, demo_executable=args.stock / "Project THRUST.exe")
        evidence = {"steamAppId": APP_ID, "steamBuildId": BUILD_ID, "steamInputsSha256": INPUTS_SHA256,
                    "baseReleaseSha256": report["source_release_sha256"],
                    "coverageSha256": fingerprint(args.packs / "coverage.json"),
                    "fontAssetSha256": stamp["asset_sha256"]}
        (package / "steam-demo-build.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        archive = work / args.output.name
        write_zip(package, archive)
        archive.rename(args.output)
    print(f"{args.output}: {args.output.stat().st_size} bytes, SHA-256 {fingerprint(args.output)}")


if __name__ == "__main__":
    main()
