"""Build one launcher around the verified Private and Steam Demo payloads."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_windows import ROOT, WINDOWS, compile_native_launcher, fingerprint, verify, write_installer_worker, write_zip
from interface_payload import approved_menus, extend_shape_map, read_menu_entries, update_interface_pack
from windows_icon import application_icon

PRIVATE_SHA256 = "caae0379da99892cc78a919925afe90a2a567f5bc760b7bcc63612eda580856b"
DEMO_SHA256 = "0a35216c0b07708f63158ef1a2a92138c5dd7bd25a805803e2db9652bc53b6dd"
VERIFIED_COMBINED_SHA256 = "eac6f2f22b131ed843159d54a2af7481a344653a929f47dae095eef00069b9cc"
PUBLISHED_COMBINED_SHA256 = "3a938c32058a6473472e74eff685b03659add92fb75b2218cd5be46a5a45dde5"
PUBLISHED_RUSSIAN_UI_SHA256 = "3aa39df53d183795a678ab5c6b0e1f9ab71e1e16f016838b8c83df8ecc6ebc58"
PUBLISHED_TITLE_MENU_SHA256 = "47fb69002d470a6fed6cd3413ff6fc65508d2e4de988c3908d358aa6ba05ddf8"
COMPATIBLE_BUILDS = "installer/compatible-builds.json"
LAUNCHER = "THRUST Localization.exe"
CONFIG = "Resources/PackageConfig.json"
PAYLOAD = "Resources/LocalizationPayload/"
LAYOUT_PATH = "Runtime/Managed/Thrust.ScriptLayout.dll"
GAME_PATH = "Runtime/Managed/Assembly-CSharp.dll"
ARABIC_CORRECTIONS = "ar-0.8.3/interface-corrections.json"
RUSSIAN_CORRECTIONS = "ru-0.8.3/interface-corrections.json"
PRIVATE_MENU_SHAPES = "installer/private-menu-shapes.json"
PRIVATE_MENU_LOCALES = ("ru", "hi", "th")
UNITY_REFERENCE_HASHES = {
    "Unity.TextMeshPro.dll": "046875ddd93b856075959e78c0fad7dbcd8b012ef78807b50d1bd24d19ff6275",
    "UnityEngine.CoreModule.dll": "3ec6453ff7c9dc6f9d372e95935edc04113117051517386a9735bb4de9cb18d1",
    "UnityEngine.UI.dll": "4e631e34c964866c4f1f4e8b38daf3620f2ddec36549aa02ad2759a5e17647f6",
    "UnityEngine.UIModule.dll": "5eded5648977d690e032ed78717e3a8b66b867fc0fb4d68e5cf22ec180932669",
}
PUBLIC_REPOSITORY = "https://github.com/Master1C8/project-thrust-localization"
BUILD_SOURCES = (
    "installer/build_both_editions.py", "installer/build_windows.py", "installer/windows_icon.py",
    "installer/interface_payload.py", ARABIC_CORRECTIONS, RUSSIAN_CORRECTIONS, PRIVATE_MENU_SHAPES, COMPATIBLE_BUILDS,
    "installer/Windows/ThrustInstaller.c", "installer/Windows/Installer.rc",
    "installer/Windows/Installer.manifest", "installer/Windows/install-both.ps1", "installer/Windows/install.ps1",
    "installer/PLAYER-BOTH-EDITIONS.txt", "extra-text/Patcher", "extra-text/Runtime",
    "extra-text/ScriptLayout",
)


def release_provenance(source_commit):
    if re.fullmatch(r"[0-9a-f]{40}", source_commit) is None:
        raise ValueError("The public build commit must be a full Git object ID")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("status", "--porcelain", "--untracked-files=all", "--", *BUILD_SOURCES):
        raise ValueError("The tracked build sources or their dependency directories contain local changes")
    subprocess.run(["git", "diff", "--quiet", "HEAD", source_commit, "--", *BUILD_SOURCES],
                   cwd=ROOT, check=True)
    for remote in git("remote").splitlines():
        if git("remote", "get-url", remote).removesuffix(".git") == PUBLIC_REPOSITORY:
            branches = git("ls-remote", "--heads", remote, "refs/heads/main")
            if branches.split() == [source_commit, "refs/heads/main"]:
                break
    else:
        raise ValueError("The exact build sources must be available on public main")

    return {
        "schemaVersion": 1, "gameSlug": "project-thrust", "platform": "windows",
        "version": "0.8.3d", "repositoryUrl": PUBLIC_REPOSITORY, "sourceCommit": source_commit,
        "sourceTreeClean": True,
    }


def stage_edition(path, sha256, target, package_id, codes):
    verify(path, sha256)
    with ZipFile(path) as archive:
        config = json.loads(archive.read(CONFIG))
        if (config["packageID"] != package_id or config["schemaVersion"] != 1 or not config["payloadReady"]
                or [row["runtimeCode"] for row in config["languages"]] != codes or len(config["files"]) != 5):
            raise ValueError(f"Unexpected edition or language roster in {path.name}")

        payloads = {PAYLOAD + row["path"]: row["sha256"] for row in config["artifacts"]}
        expected = {CONFIG, "install.ps1", *payloads.keys()}
        entries = [name for name in archive.namelist() if name == "install.ps1" or name.startswith("Resources/")]
        if len(entries) != len(expected) or set(entries) != expected:
            raise ValueError(f"Unexpected edition payload inventory in {path.name}")
        for name in entries:
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
                raise ValueError(f"Invalid payload path: {name}")
            data = archive.read(name)
            if name in payloads and hashlib.sha256(data).hexdigest() != payloads[name]:
                raise ValueError(f"Incorrect payload checksum: {name}")
            output = target / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
        return application_icon(archive.read(LAUNCHER))


def rebuild_layout(edition, build, unity_managed, patcher, corrections, extra_name,
                   *, menu_overrides=None, menu_shapes=None):
    config_path = edition / CONFIG
    config = json.loads(config_path.read_bytes())
    artifact, = (row for row in config["artifacts"] if row["path"] == LAYOUT_PATH)
    game_file, = (row for row in config["files"] if row.get("payloadPath") == LAYOUT_PATH)
    layout = edition / PAYLOAD / LAYOUT_PATH
    if game_file["payloadSHA256"] != artifact["sha256"]:
        raise ValueError("The script layout payload has conflicting hashes")
    verify(layout, artifact["sha256"])

    build.mkdir()
    shape_map = build / "shape-map.bin"
    subprocess.run(["dotnet", patcher, "extract-shape-map", layout, shape_map], check=True)
    map_hash = fingerprint(shape_map)
    additions = dict(corrections["shapeMapAdditions"][map_hash])
    if menu_shapes is not None:
        additions.update(menu_shapes[map_hash])
    menus = {corrections["locale"]: corrections["nativeMenus"], **(menu_overrides or {})}
    height_sample = corrections["height"]["after"].format(200, 6, 7)
    extend_shape_map(shape_map, additions,
                     [height_sample, *(value for labels in menus.values() for value in labels.values())])
    compile_layout(layout, build, unity_managed, patcher, shape_map)
    artifact["sha256"] = game_file["payloadSHA256"] = fingerprint(layout)

    game = edition / PAYLOAD / GAME_PATH
    updated_game = build / game.name
    subprocess.run(["dotnet", patcher, "patch-interface", game, layout, updated_game], check=True)
    shutil.copyfile(updated_game, game)
    update_hash(config, game, GAME_PATH, config["files"])

    pack_hashes = {}
    for locale, labels in menus.items():
        language, = (row["file"] for row in config["languages"] if row["runtimeCode"] == locale)
        pack = edition / PAYLOAD / language["payloadPath"]
        verify(pack, language["payloadSHA256"])
        height = corrections["height"] if locale == corrections["locale"] else None
        update_interface_pack(pack, labels, extra_name, height)
        update_hash(config, pack, language["payloadPath"], [language])
        pack_hashes[locale] = language["payloadSHA256"]

    result = {
        "scriptLayoutSHA256": artifact["sha256"], "shapeMapSHA256": fingerprint(shape_map),
        "gameAssemblySHA256": fingerprint(game), "arabicSHA256": pack_hashes.pop(corrections["locale"]),
    }
    if pack_hashes:
        result["menuLangPackSHA256"] = pack_hashes
    result.setdefault("menuLangPackSHA256", {})["ru"] = repair_russian_pack(edition, config)
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return result


def compile_layout(layout, build, unity_managed, patcher, shape_map):
    subprocess.run(["dotnet", "build", ROOT / "extra-text/ScriptLayout", "-c", "Release",
                    f"-p:UnityManaged={unity_managed}", f"-p:ShapeMap={shape_map}", "-o", build], check=True)
    rebuilt = build / layout.name
    rebuilt_map = build / "verified-shape-map.bin"
    subprocess.run(["dotnet", patcher, "extract-shape-map", rebuilt, rebuilt_map], check=True)
    if shape_map.read_bytes() != rebuilt_map.read_bytes():
        raise ValueError(f"{layout} changed the font cluster map")
    shutil.copyfile(rebuilt, layout)


def repair_russian_pack(edition, config):
    corrections = json.loads((ROOT / RUSSIAN_CORRECTIONS).read_text(encoding="utf-8"))
    russian, = (row["file"] for row in config["languages"] if row["runtimeCode"] == "ru")
    pack = edition / PAYLOAD / russian["payloadPath"]
    verify(pack, russian["payloadSHA256"])
    hints = corrections["hints"]
    if edition.name == "SteamDemo":
        # The demo can already have approved wording for a reused source hint.
        with ZipFile(pack) as archive:
            present = read_menu_entries(archive, hints, ("Hints.txt",))
        hints = {key: value for key, value in hints.items() if key not in present}
    update_interface_pack(pack, corrections["menus"], None, hints=hints)
    update_hash(config, pack, russian["payloadPath"], [russian])
    return fingerprint(pack)


def update_hash(config, path, payload_path, files):
    artifact, = (row for row in config["artifacts"] if row["path"] == payload_path)
    destination, = (row for row in files if row.get("payloadPath") == payload_path)
    artifact["sha256"] = destination["payloadSHA256"] = fingerprint(path)


def write_combined_installer(work, package, icon):
    builds = json.loads((ROOT / COMPATIBLE_BUILDS).read_bytes())
    editions = {"Private": False, "SteamDemo": True}
    if builds.keys() != editions.keys():
        raise ValueError("Compatibility must be tracked separately for both game editions")
    hashes = {"executableSHA256", "unityPlayerSHA256", "gameManagersSHA256"}
    for name, steam_demo in editions.items():
        entries = builds[name]
        if not isinstance(entries, list) or not entries or any(
            not isinstance(entry, dict) or entry.keys() != hashes or any(
                not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None
                for value in entry.values()
            ) for entry in entries
        ):
            raise ValueError(f"Invalid compatibility fingerprints for {name}")
        if len({tuple(entry[key] for key in sorted(hashes)) for entry in entries}) != len(entries):
            raise ValueError(f"Duplicate compatibility fingerprints for {name}")
        edition = package / "Editions" / name
        path = edition / CONFIG
        config = json.loads(path.read_bytes())
        config["compatibleBuilds"] = entries
        path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        write_installer_worker(edition, steam_demo=steam_demo)
    shutil.copyfile(WINDOWS / "install-both.ps1", package / "install.ps1")
    shutil.copyfile(ROOT / "installer/PLAYER-BOTH-EDITIONS.txt", package / "Read me.txt")
    compile_native_launcher(work, package, icon, ("-DTHRUST_DUAL_EDITION",))


def update_workers(source, output, provenance):
    if fingerprint(source) not in (VERIFIED_COMBINED_SHA256, PUBLISHED_TITLE_MENU_SHA256):
        raise ValueError("Expected the verified combined installer or the published title-menu installer")
    with TemporaryDirectory(prefix=".thrust-installer-workers-", dir=output.parent) as temporary:
        work = Path(temporary).resolve()
        package = work / "package"
        with ZipFile(source) as archive:
            icon = application_icon(archive.read(LAUNCHER))
            archive.extractall(package)
        write_combined_installer(work, package, icon)
        (package / "vnrevival-release.json").unlink(missing_ok=True)
        if provenance:
            (package / "vnrevival-release.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        write_zip(package, output)


def update_interface(source, output, unity_managed, provenance, *, repair_russian):
    verify(source, PUBLISHED_COMBINED_SHA256 if repair_russian else PUBLISHED_RUSSIAN_UI_SHA256)
    for name, sha256 in UNITY_REFERENCE_HASHES.items():
        verify(unity_managed / name, sha256)
    with TemporaryDirectory(prefix=".thrust-interface-", dir=output.parent) as temporary:
        work = Path(temporary).resolve()
        package = work / "package"
        with ZipFile(source) as archive:
            icon = application_icon(archive.read(LAUNCHER))
            archive.extractall(package)
        (package / "vnrevival-release.json").unlink()
        tools = work / "tools"
        subprocess.run(["dotnet", "publish", ROOT / "extra-text/Patcher", "-c", "Release", "--no-self-contained",
                        "-p:UseAppHost=false", "-o", tools], check=True)
        patcher = tools / "Patcher.dll"
        evidence_path = package / "thrust-editions.json"
        evidence = json.loads(evidence_path.read_bytes())
        for edition_name, evidence_name in (("Private", "private"), ("SteamDemo", "steamDemo")):
            build = work / edition_name
            build.mkdir()
            edition = package / "Editions" / edition_name
            config_path = edition / CONFIG
            config = json.loads(config_path.read_bytes())
            layout = edition / PAYLOAD / LAYOUT_PATH
            game = edition / PAYLOAD / GAME_PATH
            shape_map = build / "shape-map.bin"
            subprocess.run(["dotnet", patcher, "extract-shape-map", layout, shape_map], check=True)
            compile_layout(layout, build, unity_managed, patcher, shape_map)
            update_hash(config, layout, LAYOUT_PATH, config["files"])
            edition_report = evidence[evidence_name]
            edition_report["scriptLayoutSHA256"] = fingerprint(layout)
            if repair_russian:
                updated_game = build / game.name
                subprocess.run(["dotnet", patcher, "patch-interface", game, layout, updated_game], check=True)
                shutil.copyfile(updated_game, game)
                update_hash(config, game, GAME_PATH, config["files"])
                edition_report["gameAssemblySHA256"] = fingerprint(game)
                edition_report.setdefault("menuLangPackSHA256", {})["ru"] = repair_russian_pack(edition, config)
            config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        write_combined_installer(work, package, icon)
        if provenance:
            (package / "vnrevival-release.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        write_zip(package, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("private_installer", "demo_installer", "output"):
        parser.add_argument(name, type=Path, nargs="?")
    parser.add_argument("--unity-managed", type=Path,
                        help="Original managed Unity assemblies from either supported edition.")
    updates = parser.add_mutually_exclusive_group()
    updates.add_argument("--update-workers", type=Path, nargs=2, metavar=("VERIFIED_ZIP", "OUTPUT"),
                        help="Update the launcher and workers in a pinned combined installer.")
    updates.add_argument("--update-russian-ui", type=Path, nargs=2, metavar=("PUBLISHED_ZIP", "OUTPUT"),
                        help="Repair the Russian interface in both editions of the pinned published installer.")
    updates.add_argument("--update-title-menu", type=Path, nargs=2, metavar=("PUBLISHED_ZIP", "OUTPUT"),
                         help="Rebuild only the script layout runtime from the pinned Russian UI release.")
    parser.add_argument("--public-source-commit", help="Publishable build from this verified public main commit.")
    args = parser.parse_args()
    build_inputs = (args.private_installer, args.demo_installer, args.output, args.unity_managed)
    interface_update = args.update_russian_ui or args.update_title_menu
    if args.update_workers:
        if any(build_inputs):
            parser.error("--update-workers takes the verified combined ZIP and output instead of separate build inputs")
        previous, args.output = args.update_workers
    elif interface_update:
        if any(build_inputs[:3]) or not args.unity_managed:
            parser.error("interface updates take an input ZIP, output ZIP and --unity-managed")
        previous, args.output = interface_update
    elif not all(build_inputs):
        parser.error("provide both edition installers, an output and --unity-managed")
    if args.output.exists() or args.output.is_symlink():
        parser.error(f"Output already exists: {args.output}")
    provenance = release_provenance(args.public_source_commit) if args.public_source_commit else None
    if args.update_workers:
        update_workers(previous, args.output, provenance)
    elif interface_update:
        update_interface(previous, args.output, args.unity_managed.resolve(), provenance,
                         repair_russian=args.update_russian_ui is not None)
    else:
        build_from_editions(args, provenance)
    print(f"{args.output}: {args.output.stat().st_size} bytes, SHA-256 {fingerprint(args.output)}")


def build_from_editions(args, provenance):
    ui = (WINDOWS / "ThrustInstaller.c").read_text(encoding="utf-8")
    codes = re.findall(r'L"([^"]+)"', ui.split("runtimeCodes[] = {", 1)[1].split("};", 1)[0])
    if len(codes) != 30 or len(set(codes)) != 30:
        raise ValueError("The launcher must offer all 30 languages exactly once")
    unity_managed = args.unity_managed.resolve()
    for name, sha256 in UNITY_REFERENCE_HASHES.items():
        verify(unity_managed / name, sha256)
    corrections = json.loads((ROOT / ARABIC_CORRECTIONS).read_text(encoding="utf-8"))
    menu_shapes = json.loads((ROOT / PRIVATE_MENU_SHAPES).read_text(encoding="utf-8"))

    with TemporaryDirectory(prefix=".thrust-both-editions-", dir=args.output.parent) as temporary:
        work = Path(temporary).resolve()
        package = work / "package"
        private = package / "Editions/Private"
        demo = package / "Editions/SteamDemo"
        icon = stage_edition(args.private_installer, PRIVATE_SHA256, private,
                             "VNRevival.ProjectThrust.083d", codes)
        demo_icon = stage_edition(args.demo_installer, DEMO_SHA256, demo,
                                  "VNRevival.ProjectThrust.SteamDemo.26630951", codes)
        if icon != demo_icon:
            raise ValueError("The input installers disagree on the game icon")

        demo_config = json.loads((demo / CONFIG).read_bytes())
        menu_overrides = {
            row["runtimeCode"]: approved_menus(demo / PAYLOAD / row["file"]["payloadPath"],
                                              corrections["nativeMenus"])
            for row in demo_config["languages"] if row["runtimeCode"] in PRIVATE_MENU_LOCALES
        }

        tools = work / "tools"
        subprocess.run(["dotnet", "publish", ROOT / "extra-text/Patcher", "-c", "Release", "--no-self-contained",
                        "-p:UseAppHost=false", "-o", tools], check=True)
        patcher = tools / "Patcher.dll"
        private_layout = rebuild_layout(private, work / "private-layout", unity_managed, patcher,
                                        corrections, "ThrustExtra-0.8.3d.tsv",
                                        menu_overrides=menu_overrides, menu_shapes=menu_shapes)
        demo_layout = rebuild_layout(demo, work / "demo-layout", unity_managed, patcher,
                                     corrections, "ThrustExtra-0.8.1.tsv")
        write_combined_installer(work, package, icon)
        evidence = {
            "private": {"version": "0.8.3d", "sourceArchiveSHA256": PRIVATE_SHA256, **private_layout},
            "steamDemo": {"version": "0.8.1", "steamBuildId": 26630951,
                          "sourceArchiveSHA256": DEMO_SHA256, **demo_layout},
        }
        (package / "thrust-editions.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        if provenance:
            (package / "vnrevival-release.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        write_zip(package, args.output)


if __name__ == "__main__":
    main()
