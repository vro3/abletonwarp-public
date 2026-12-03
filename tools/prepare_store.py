"""Stage pinned, already-built runtime and generated artwork for Xcode."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from release_inputs import check_engine_sources

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--app", type=Path, required=True, help="A verified direct-distribution Able Warp.app")
    p.add_argument("--ffmpeg-source", type=Path, required=True)
    a = p.parse_args()
    build = ROOT / ".build"
    build.mkdir(exist_ok=True)
    engine = a.app / "Contents/Resources/Engine"
    if not (engine / "ablewarp-engine").is_file():
        raise SystemExit("Complete bundled engine required")
    check_engine_sources(engine)
    store = build / "StoreEngine"
    if store.exists(): shutil.rmtree(store)
    shutil.copytree(engine, store, symlinks=True)
    notices = build / "StoreNotices"
    shutil.copytree(a.app / "Contents/Resources/Notices", notices, dirs_exist_ok=True)
    shutil.copy2(a.ffmpeg_source, notices / a.ffmpeg_source.name)
    subprocess.run(["xcrun", "swiftc", "-parse-as-library", str(ROOT / "mac/Icon.swift"), str(ROOT / "mac/BrandMark.swift"), "-o", str(build / "make-icon"), "-module-cache-path", str(build / "swift-cache"), "-framework", "AppKit", "-framework", "SwiftUI"], check=True)
    subprocess.run([str(build / "make-icon"), str(build / "AppIcon.iconset")], check=True)
    subprocess.run(["iconutil", "-c", "icns", str(build / "AppIcon.iconset"), "-o", str(build / "AppIcon.icns")], check=True)
    catalog = build / "StoreAssets.xcassets/AppIcon.appiconset"
    catalog.mkdir(parents=True, exist_ok=True)
    images = []
    for size in (16,32,128,256,512):
        for scale in (1,2):
            filename = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "") + ".png"
            shutil.copy2(build / "AppIcon.iconset" / filename, catalog / filename)
            images.append({"idiom":"mac", "size":f"{size}x{size}", "scale":f"{scale}x", "filename":filename})
    (catalog / "Contents.json").write_text(json.dumps({"images":images,"info":{"version":1,"author":"xcode"}},indent=2)+"\n")
    subprocess.run(["xcodegen", "generate", "--spec", str(ROOT / "mac/project.yml")], check=True)

if __name__ == "__main__": main()
