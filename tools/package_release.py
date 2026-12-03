"""Create the reviewable beta download, practice pack and checksums. No upload."""
import gzip
import hashlib
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0-beta.1"

def main():
    app = ROOT / "dist/Able Warp.app"
    if not app.exists():
        raise SystemExit("Build the app first.")
    stage = ROOT / "release" / f"Able-Warp-{VERSION}-macOS-AppleSilicon"
    if stage.exists():
        raise SystemExit("A release staging folder already exists; preserve it or choose a new version.")
    stage.mkdir(parents=True)
    shutil.copytree(app, stage / app.name, symlinks=True)
    shutil.copy2(ROOT / "docs/START-HERE.html", stage / "START HERE.html")
    shutil.copy2(ROOT / "LICENSE", stage / "LICENSE.txt")
    shutil.copy2(ROOT / "README.md", stage / "README.txt")
    source = ROOT / ".build/audio-tools/ffmpeg-9.0.2.tar.xz"
    shutil.copy2(source, stage / source.name)
    shutil.copy2(ROOT / ".build/audio-tools/FFmpeg-BUILD.txt", stage / "FFmpeg-BUILD.txt")
    (stage / "BETA READ ME FIRST.txt").write_text(
        "Able Warp 0.1.0 beta — ready for hands-on testing\n\n"
        "Apple Silicon Mac, macOS 15+. Projects use a Live 12.4.16 template and Complex warping.\n"
        "The app bundles its model, Python runtime and audio tools. No installs or accounts required.\n\n"
        "This build is ad-hoc signed and NOT Apple-notarized. macOS may block a downloaded copy.\n"
        "After verifying the source and checksum, macOS Privacy & Security > Open Anyway is the\n"
        "supported per-app exception. Never disable Gatekeeper.\n\n"
        "Start with the practice groove, listen against Live's metronome, then test a song you know.\n"
        "In-app instructions explain the additional Save Default Clip step for reusable .asd files.\n"
        "Real-song audition, fresh Live import and fresh physical Mac testing remain to be done.\n\n"
        "Full licenses are inside the app's Contents/Resources/Notices folder.\n"
        "The matching unmodified FFmpeg source and exact build options are included alongside the app.\n"
        "https://github.com/vro3/abletonwarp-public\n"
    )
    archive = stage.with_name(stage.name + ".zip")
    subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(stage), str(archive)], check=True)
    # The free practice pack does not require the app to open in compatible Live.
    practice = ROOT / "release/Practice Pack"
    practice.mkdir()
    engine = app / "Contents/Resources/Engine/ablewarp-engine"
    subprocess.run([str(engine), "prepare", str(ROOT / "demo/Practice Groove.wav"), "--destination", str(practice)], check=True)
    shutil.copy2(ROOT / "demo/LICENSE.txt", practice / "PRACTICE AUDIO LICENSE.txt")
    for als in practice.rglob("*.als"):
        tree = ET.fromstring(gzip.decompress(als.read_bytes()))
        for file_ref in tree.iter("FileRef"):
            absolute = file_ref.find("Path")
            if absolute is not None:
                absolute.set("Value", "")
        als.write_bytes(gzip.compress(ET.tostring(tree, encoding="utf-8", xml_declaration=True)))
    practice_zip = ROOT / "release/Able-Warp-Practice-Pack.zip"
    subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(practice), str(practice_zip)], check=True)
    hashes = []
    for path in (archive, practice_zip):
        digest = hashlib.file_digest(path.open("rb"), "sha256").hexdigest()
        hashes.append(f"{digest}  {path.name}")
    (ROOT / "release/SHA256SUMS.txt").write_text("\n".join(hashes) + "\n")
    print(archive)
    print(practice_zip)

if __name__ == "__main__":
    main()
