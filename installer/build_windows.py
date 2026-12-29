"""Build the offline Windows installer for the verified Private 0.8.3d payload."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from windows_icon import application_icon

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "installer/Windows"
BUILD = ROOT / "dist/0.8.3d"
GAME_ARCHIVE = "69a44d481de394527f04b2e977d6def38f0aa7361ec6d5771995e5be6e59b614"
GAME_EXE = "0c8e88ffc2644386a721bd42d3e2f7c96fa867b653508ded0c55fa88b447b25c"
GAME_ASSET = "8842c8c78c4a8a31004f84cebbefbeced7d5b18a5785b2825228074edd140066"
PREVIOUS_ASSET = "e026f3b66fbf5ed633260fb15f8355f451215846097ca0a89a0a7be179eca6d4"
SCRIPT_ASSET = "0b3c858bf04cd867647f4e8f31edc8293dd2fdc91267a0f60064f336d0006ba9"
PATCHED = {
    "Managed/Assembly-CSharp.dll": (
        "a54c9921e39e54a9b93d19367d1c5d11e625106fcf5e6a417b1235cbe9c4525f",
        "bb8d4679a8376dbf3816327b856ff4ea52b22717ef79ca8aef7701286dfb7248"),
    "Managed/Unity.TextMeshPro.dll": (
        "046875ddd93b856075959e78c0fad7dbcd8b012ef78807b50d1bd24d19ff6275",
        "df430578296c4ced88e5c26e525f6cafb92142cb9fb0ca1c81983d203a240087"),
    "Managed/Thrust.ExtraText.dll": (
        "", "6397b5b6092b9f89a34995e538de5b69535fe1740fbce341bd8705a01a87da17"),
    "Managed/Thrust.ScriptLayout.dll": (
        "", "24a05b755f24f9fbb92e78fd4f3064321b234ac6925494323e01aeb3ca469b72"),
}
FONT_PATCH = "4d548ecfdd74618caa57c3f20080b5ec5ce75bd059de6bd09abaee7a0928be0d"
DELTA_RELEASE = "https://github.com/jmacd/xdelta/releases/download/v3.3.0/"
DELTA_DOWNLOADS = {
    "xdelta3-3.3.0-macos-arm64.tar.gz": (
        DELTA_RELEASE + "xdelta3-3.3.0-macos-arm64.tar.gz",
        "ac09793448a22b526bdd493334891c6bdfb9cb6b6f1dcd3537f5d57da0920a5c"),
    "xdelta3-3.3.0-windows-x86_64.zip": (
        DELTA_RELEASE + "xdelta3-3.3.0-windows-x86_64.zip",
        "06e24bbefb3260242e5a183c81c8eef66734d595708a435d1df2087956438851"),
    "XDELTA-LICENSE": (
        "https://raw.githubusercontent.com/jmacd/xdelta/v3.3.0/xdelta3/LICENSE",
        "6cf63d87586c7c25c3ab8e62eef5c75bbaa982b0a6f9c00c59e2720255aac9ec"),
}
MAX_DOWNLOAD = 100_000_000


def fingerprint(path):
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def verify(path, expected):
    if fingerprint(path) != expected:
        raise ValueError(f"Unexpected checksum: {path}")
    return path


def download_tools(cache, work, payload):
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in DELTA_DOWNLOADS.items():
        path = cache / name
        if not path.exists():
            with urlopen(url, timeout=30) as source:
                content = source.read(16 * 1024 * 1024 + 1)
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError(f"Unexpected checksum for upstream {name}")
            with path.open("xb") as output:
                output.write(content)
        verify(path, expected)
    tools = payload / "Tools"
    tools.mkdir()
    with ZipFile(cache / "xdelta3-3.3.0-windows-x86_64.zip") as archive:
        (tools / "xdelta3.exe").write_bytes(archive.read("xdelta3-3.3.0-windows-x86_64/xdelta3.exe"))
    shutil.copyfile(cache / "XDELTA-LICENSE", tools / "XDELTA-LICENSE.txt")
    encoder = work / "xdelta3"
    with tarfile.open(cache / "xdelta3-3.3.0-macos-arm64.tar.gz") as archive:
        with archive.extractfile("xdelta3-3.3.0-macos-arm64/xdelta3") as source, encoder.open("xb") as target:
            shutil.copyfileobj(source, target)
    encoder.chmod(0o700)
    return encoder


def make_font_deltas(work, payload, encoder, args):
    verify(args.archive, GAME_ARCHIVE)
    baseline = work / "original.assets"
    with ZipFile(args.archive) as archive:
        entry = "Project Thrust Private PC/Project T.H.R.U.S.T._Private_0.8.3d_Data/sharedassets0.assets"
        with archive.open(entry) as source, baseline.open("xb") as target:
            shutil.copyfileobj(source, target)
    verify(baseline, GAME_ASSET)
    after = verify(args.patch / "sharedassets0.assets", FONT_PATCH)
    sources = [("original", baseline, GAME_ASSET)]
    if args.previous_font is not None:
        sources.append(("previous", verify(args.previous_font, PREVIOUS_ASSET), PREVIOUS_ASSET))
    sources.append(("script-layout", verify(args.script_font, SCRIPT_ASSET), SCRIPT_ASSET))
    deltas = []
    for name, source, digest in sources:
        relative = f"Fonts/{name}.vcdiff"
        delta = payload / relative
        delta.parent.mkdir(exist_ok=True)
        subprocess.run([encoder, "-D", "-A", "-S", "none", "-e", "-s", source, after, delta], check=True)
        decoded = work / f"decoded-{name}.assets"
        subprocess.run([encoder, "-D", "-d", "-s", source, delta, decoded], check=True)
        verify(decoded, FONT_PATCH)
        deltas.append({"path": relative, "sourceSHA256": digest})
    return {"root": "game", "path": "sharedassets0.assets", "originalSHA256": GAME_ASSET,
            "payloadSHA256": FONT_PATCH, "deltas": deltas}


def copy_payload(source, payload, relative):
    target = payload / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def stage_languages(packs, patch, payload):
    report = json.loads((packs / "build-report.json").read_text(encoding="utf-8"))
    receipt = json.loads((patch / "verification.json").read_text(encoding="utf-8"))
    ui = (WINDOWS / "ThrustInstaller.c").read_text(encoding="utf-8")
    codes = re.findall(r'L"([^"]+)"', ui.split("runtimeCodes[] = {", 1)[1].split("};", 1)[0])
    locales = report["locales"]
    runtime = {site_locale.lower(): site_locale for site_locale in locales}
    if (len(codes) != 30 or set(codes) != runtime.keys() or report["archive_sha256"] != GAME_ARCHIVE
            or receipt["langpacks"] != {code: item["sha256"] for code, item in locales.items()}):
        raise ValueError("The game pack roster, installer and runtime verification disagree")
    languages = []
    for code in codes:
        record = locales[runtime[code]]
        name, expected = record["output"], record["sha256"]
        if Path(name).name != name or not name.endswith(".zip"):
            raise ValueError(f"Invalid LangPack filename for {code}")
        source = verify(packs / name, expected)
        with ZipFile(source) as archive:
            manifest = dict(line.split("=", 1) for line in
                            archive.read("manifest.txt").decode("utf-8-sig").splitlines() if "=" in line)
            if manifest.get("code") != code or manifest.get("game_version") != "0.8.3d":
                raise ValueError(f"Invalid LangPack manifest for {code}")
        relative = f"LangPacks/{name}"
        copy_payload(source, payload, relative)
        languages.append({"runtimeCode": code, "siteLocale": runtime[code], "file": {"root": "language", "path": name,
            "payloadPath": relative, "originalSHA256": "", "payloadSHA256": expected}})
    return languages


def compile_native_launcher(work, package, icon, defines=()):
    (work / "Game.ico").write_bytes(icon)
    for name in ("Installer.rc", "Installer.manifest"):
        shutil.copyfile(WINDOWS / name, work / name)
    cc = os.environ.get("WINDOWS_CC", "/opt/homebrew/bin/x86_64-w64-mingw32-gcc")
    windres = os.environ.get("WINDOWS_WINDRES", "/opt/homebrew/bin/x86_64-w64-mingw32-windres")
    resource = work / "InstallerResources.o"
    launcher = package / "THRUST Localization.exe"
    subprocess.run([windres, "Installer.rc", "-O", "coff", "-o", resource], cwd=work, check=True)
    subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-municode", "-mwindows", *defines,
                    WINDOWS / "ThrustInstaller.c", resource, "-o", launcher,
                    "-Wl,--no-insert-timestamp", "-lcomctl32", "-lshell32", "-lole32", "-ldwmapi"], check=True)
    if application_icon(launcher.read_bytes()) != icon:
        raise ValueError("Installer icon does not match the original game resources")


def write_installer_worker(package, *, steam_demo=False):
    worker = (WINDOWS / "install.ps1").read_bytes()
    if steam_demo:
        marker = b"$SteamDemo = $false"
        if worker.count(marker) != 1:
            raise ValueError("Missing or ambiguous Steam demo installer switch")
        worker = worker.replace(marker, b"$SteamDemo = $true", 1)
    (package / "install.ps1").write_bytes(worker)


def compile_launcher(work, package, archive=None, *, demo_executable=None):
    if demo_executable is None:
        with ZipFile(archive) as game:
            source = game.read("Project Thrust Private PC/Project T.H.R.U.S.T._Private_0.8.3d.exe")
    else:
        source = demo_executable.read_bytes()
    if hashlib.sha256(source).hexdigest() != GAME_EXE:
        raise ValueError("Unexpected game executable for the installer icon")
    defines = ("-DTHRUST_STEAM_DEMO",) if demo_executable else ()
    compile_native_launcher(work, package, application_icon(source), defines)
    write_installer_worker(package, steam_demo=demo_executable is not None)
    if demo_executable is None:
        shutil.copyfile(ROOT / "installer/PLAYER-README.txt", package / "Read me.txt")
    else:
        shutil.copyfile(ROOT / "installer/PLAYER-STEAM-DEMO.txt", package / "Read me.txt")


def write_zip(package, archive):
    with ZipFile(archive, "x", compression=ZIP_DEFLATED, compresslevel=9) as output:
        for path in sorted(p for p in package.rglob("*") if p.is_file()):
            entry = ZipInfo(path.relative_to(package).as_posix(), (2026, 1, 1, 0, 0, 0))
            output.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    if archive.stat().st_size > MAX_DOWNLOAD:
        raise ValueError("The Windows installer exceeds 100 MB")
    with ZipFile(archive) as saved:
        for name in saved.namelist():
            with saved.open(name) as stored:
                if hashlib.sha256(stored.read()).hexdigest() != fingerprint(package / name):
                    raise ValueError(f"Archive read-back failed: {name}")


def assemble_public_release(work, package, args):
    """Build the launcher with the exact release payload as a versioned input."""
    lock = json.loads((ROOT / "installer/release-inputs.json").read_text(encoding="utf-8"))
    verify(args.archive, GAME_ARCHIVE)
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"],
                               cwd=ROOT, text=True):
        raise ValueError("Build the public release from a clean source checkout.")
    origin = subprocess.check_output(["git", "remote", "get-url", "origin"], cwd=ROOT, text=True).strip()
    if origin.removesuffix(".git") != lock["repositoryUrl"]:
        raise ValueError("The source checkout must point to the release repository.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with ZipFile(args.release_payload) as template:
        names = [entry.filename for entry in template.infolist()
                 if entry.filename not in {"THRUST Localization.exe", "vnrevival-release.json"}]
        if len(names) != len(lock["files"]) or set(names) != lock["files"].keys():
            raise ValueError("The release payload entries differ from the verified inventory.")
        for name, expected in lock["files"].items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts or "\\" in name:
                raise ValueError(f"Invalid release entry: {name}")
            content = template.read(name)
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError(f"The release payload changed: {name}")
            target = package / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    compile_launcher(work, package, args.archive)
    for name, expected in lock["files"].items():
        verify(package / name, expected)
    provenance = {
        "schemaVersion": 1, "gameSlug": lock["gameSlug"], "platform": "windows",
        "version": lock["version"], "repositoryUrl": lock["repositoryUrl"],
        "sourceCommit": commit, "sourceTreeClean": True,
    }
    (package / "vnrevival-release.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Original Windows game ZIP")
    parser.add_argument("output", type=Path, help="New installer ZIP")
    parser.add_argument("--packs", type=Path, default=BUILD / "ported-packs")
    parser.add_argument("--patch", type=Path, default=BUILD / "display-fixes")
    parser.add_argument("--previous-font", type=Path, default=BUILD / "font-patch-verified/sharedassets0.assets")
    parser.add_argument("--script-font", type=Path, default=BUILD / "script-rendering/sharedassets0.assets")
    parser.add_argument("--release-payload", type=Path,
                        help="Verified installer ZIP supplying the pinned localization payload")
    args = parser.parse_args()
    args.output = args.output.resolve()
    if args.output.exists():
        raise FileExistsError(args.output)
    with TemporaryDirectory(prefix=".thrust-installer-", dir=args.output.parent) as temporary:
        work = Path(temporary)
        package = work / "package"
        if args.release_payload:
            assemble_public_release(work, package, args)
        else:
            assemble_local_build(work, package, args)
        staged = work / "installer.zip"
        write_zip(package, staged)
        os.link(staged, args.output)
    print(f"{args.output}: {args.output.stat().st_size:,} bytes, SHA-256 {fingerprint(args.output)}")


def assemble_local_build(work, package, args):
    payload = package / "Resources/LocalizationPayload"
    payload.mkdir(parents=True)
    encoder = download_tools(BUILD / "installer-work/xdelta", work, payload)
    files = []
    for name, (original, patched) in PATCHED.items():
        relative = "Runtime/" + name
        copy_payload(verify(args.patch / name, patched), payload, relative)
        files.append({"root": "game", "path": name, "payloadPath": relative,
                      "originalSHA256": original, "payloadSHA256": patched})
    files.append(make_font_deltas(work, payload, encoder, args))
    languages = stage_languages(args.packs, args.patch, payload)
    copy_payload(verify(args.patch / "OFL-1.1.txt", "0dab92d0544f7b233403f14b84a663bdbfa746982eda629e7f4f9ffe1b036feb"),
                 payload, "Fonts/OFL-1.1.txt")
    artifacts = [{"path": p.relative_to(payload).as_posix(), "sha256": fingerprint(p)}
                 for p in sorted(payload.rglob("*")) if p.is_file()]
    config = {"schemaVersion": 1, "packageID": "VNRevival.ProjectThrust.083d", "payloadReady": True,
              "languages": languages, "files": files, "artifacts": artifacts}
    (payload.parent / "PackageConfig.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    compile_launcher(work, package, args.archive)


if __name__ == "__main__":
    main()
