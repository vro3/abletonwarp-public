"""Build a self-contained Apple Silicon Able Warp.app from pinned local inputs."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
from release_inputs import release_version, engine_sources, check_engine_sources

ROOT = Path(__file__).resolve().parents[1]
VERSION, BUILD = release_version()

def run(command, **kwargs):
    print("Running", command[0], command[1] if len(command) > 1 else "", flush=True)
    subprocess.run([str(p) for p in command], check=True, cwd=ROOT, **kwargs)

def collect_notices(site, destination, runtime_python):
    destination.mkdir(parents=True, exist_ok=True)
    intro = (
        "Able Warp third-party notices\n\n"
        "Application: MIT, copyright Vince Romanelli. See LICENSE.txt.\n"
        "Beat This! code and published final0 model: MIT, Institute of Computational Perception, JKU Linz.\n"
        "https://github.com/CPJKU/beat_this\n"
        "F. Foscarin, J. Schlüter, G. Widmer, Beat This! Accurate Beat Tracking Without DBN Postprocessing, ISMIR 2024.\n\n"
        "FFmpeg 9.0.2 is an unmodified, LGPLv2.1-or-later audio-only build, used as a separate executable.\n"
        "No GPL or nonfree components are enabled. Complete matching source and build instructions are included in this download.\n"
        "You may replace the ffmpeg/ffprobe executables in Contents/Resources/Engine/_internal/bin (direct download)\n"
        "or Contents/Helpers/AudioEngine.app/Contents/Frameworks/bin (Mac App Store).\n"
        "https://ffmpeg.org/legal.html\n\n"
        "Python runtime and bundled Python distributions: upstream license texts follow.\n\n"
    )
    texts = [intro]
    python_license = subprocess.check_output([
        str(runtime_python), "-c",
        "import builtins;builtins.license._Printer__setup();print('\\n'.join(builtins.license._Printer__lines))"
    ], text=True)
    texts.append("\n" + "=" * 72 + "\nPython runtime license\n" + python_license)
    packages = []
    distributions = list(importlib.metadata.distributions(path=[str(site)])) + list(importlib.metadata.distributions())
    seen = set()
    for distribution in sorted(distributions, key=lambda d: d.metadata.get("Name", "").lower()):
        name = distribution.metadata.get("Name", "Unknown")
        if (name, distribution.version) in seen:
            continue
        seen.add((name, distribution.version))
        # These runtime packages may be pulled in by PyTorch's dynamic imports.
        # Include notices generously rather than dropping a transitive notice.
        packages.append({"name": name, "version": distribution.version})
        license_files = [f for f in distribution.files or [] if any(part.lower().startswith(("license", "copying", "notice", "copyright")) for part in f.parts)]
        if license_files:
            texts.append(f"\n{'=' * 72}\n{name} {distribution.version}\n")
            for file in license_files:
                path = distribution.locate_file(file)
                if path.is_file():
                    try:
                        text = path.read_text()
                    except (UnicodeError, OSError):
                        continue
                    texts.append(f"\n--- {file} ---\n{text}\n")
        elif distribution.metadata.get("License"):
            texts.append(f"\n{name} {distribution.version}\n{distribution.metadata['License']}\n")
    (destination / "THIRD-PARTY-NOTICES.txt").write_text("".join(texts))
    (destination / "build-runtime-packages.json").write_text(json.dumps(packages, indent=2) + "\n")
    shutil.copy2(ROOT / "LICENSE", destination / "LICENSE.txt")
    for file in (ROOT / ".build/audio-tools").glob("FFmpeg-*"):
        shutil.copy2(file, destination / file.name)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime-python", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--skip-engine", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/Able Warp.app")
    args = parser.parse_args()
    site = Path(subprocess.check_output([str(args.runtime_python), "-c", "import torch;from pathlib import Path;print(Path(torch.__file__).parents[1])"], text=True).strip())
    build = ROOT / ".build"
    build.mkdir(exist_ok=True)
    if not args.skip_engine:
        manifest = build / "engine-source.json"
        manifest.write_text(json.dumps(engine_sources(), indent=2) + "\n")
        env = dict(os.environ, PYTHONPATH=str(site), PYINSTALLER_CONFIG_DIR=str(build / "pyinstaller-cache"))
        command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--name", "ablewarp-engine",
                   "--distpath", str(build / "engine-dist"), "--workpath", str(build / "engine-work"), "--specpath", str(build),
                   "--paths", str(site), "--paths", str(ROOT / "scripts"),
                   "--add-data", f"{ROOT / 'scripts/template.als'}:.",
                   "--add-data", f"{manifest}:.",
                   "--add-data", f"{args.checkpoint.resolve()}:.",
                   "--add-data", f"{ROOT / 'docs/START-HERE.html'}:.",
                   "--add-binary", f"{build / 'audio-tools/ffmpeg'}:bin",
                   "--add-binary", f"{build / 'audio-tools/ffprobe'}:bin",
                   "--collect-data", "beat_this", "--collect-data", "torch",
                   "--copy-metadata", "beat-this", "--copy-metadata", "rotary-embedding-torch",
                   "--exclude-module", "tkinter", "--exclude-module", "matplotlib", "--exclude-module", "pandas",
                   "--exclude-module", "IPython", "--exclude-module", "pytest",
                   "--exclude-module", "demucs", "--exclude-module", "mlx",
                   str(ROOT / "scripts/desktop_engine.py")]
        with (build / "engine-build.log").open("w") as log:
            run(command, env=env, stdout=log, stderr=log)
    engine = build / "engine-dist/ablewarp-engine"
    if not (engine / "ablewarp-engine").is_file():
        raise SystemExit("Build the audio engine first.")
    check_engine_sources(engine)
    # Keep replaceable native audio executables and the offline guide current
    # even when reusing an unchanged frozen Python engine.
    for name in ("ffmpeg", "ffprobe"):
        shutil.copy2(build / "audio-tools" / name, engine / "_internal/bin" / name)
    shutil.copy2(ROOT / "docs/START-HERE.html", engine / "_internal/START-HERE.html")
    run(["xcrun", "swiftc", "-parse-as-library", "-swift-version", "5", "-O", "-target", "arm64-apple-macos15.0", "-module-cache-path", str(build / "swift-cache"), ROOT / "mac/AbleWarp.swift", ROOT / "mac/BrandMark.swift", ROOT / "mac/SandboxJobs.swift", "-o", build / "AbleWarp", "-framework", "SwiftUI", "-framework", "AppKit"])
    run(["xcrun", "swiftc", "-parse-as-library", ROOT / "mac/Icon.swift", ROOT / "mac/BrandMark.swift", "-o", build / "make-icon", "-module-cache-path", build / "swift-cache", "-framework", "AppKit", "-framework", "SwiftUI"])
    run([build / "make-icon", build / "AppIcon.iconset"])
    run(["iconutil", "-c", "icns", build / "AppIcon.iconset", "-o", build / "AppIcon.icns"])
    app = args.output.resolve()
    if app.name != "Able Warp.app":
        raise SystemExit("Choose an output ending in Able Warp.app.")
    if app.exists():
        info = app / "Contents/Info.plist"
        if not info.is_file() or plistlib.loads(info.read_bytes()).get("CFBundleIdentifier") != "com.vrcg.ablewarp":
            raise SystemExit("The output is not an Able Warp build; it was preserved.")
        # Only this reproducible generated bundle is replaced.
        shutil.rmtree(app)
    macos = app / "Contents/MacOS"
    resource = app / "Contents/Resources"
    macos.mkdir(parents=True)
    resource.mkdir()
    shutil.copy2(build / "AbleWarp", macos / "AbleWarp")
    shutil.copytree(engine, resource / "Engine", symlinks=True)
    shutil.copy2(build / "AppIcon.icns", resource / "AppIcon.icns")
    shutil.copy2(ROOT / "docs/START-HERE.html", resource / "START-HERE.html")
    collect_notices(site, resource / "Notices", args.runtime_python)
    plist = {
        "CFBundleName": "Able Warp", "CFBundleDisplayName": "Able Warp", "CFBundleIdentifier": "com.vrcg.ablewarp",
        "CFBundleExecutable": "AbleWarp", "CFBundlePackageType": "APPL", "CFBundleIconFile": "AppIcon",
        "CFBundleShortVersionString": VERSION, "CFBundleVersion": BUILD, "LSMinimumSystemVersion": "15.0",
        "NSHighResolutionCapable": True, "NSHumanReadableCopyright": "Copyright Vince Romanelli. MIT license.",
        "CFBundleDocumentTypes": [{"CFBundleTypeName": "Audio", "CFBundleTypeRole": "Viewer", "LSHandlerRank": "Alternate", "LSItemContentTypes": ["public.audio", "public.folder"]}],
    }
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(plist))
    # Remove only copied Finder display/resource metadata from this generated
    # bundle. Quarantine and other security attributes are not modified.
    for attribute in ("com.apple.FinderInfo", "com.apple.ResourceFork"):
        subprocess.run(["xattr", "-r", "-d", attribute, str(app)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run(["codesign", "--force", "--deep", "--sign", "-", app])
    run(["codesign", "--verify", "--deep", "--strict", app])
    print(app, flush=True)

if __name__ == "__main__":
    main()
