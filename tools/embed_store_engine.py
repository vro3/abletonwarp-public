"""Xcode build phase: package a conventional nested helper app, then sign it."""
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
from sign_engine import sign_engine, ENTITLEMENTS
from check_store_icon import check_icon
from check_bundle_links import check_bundle_links
from release_inputs import release_version, check_engine_sources

ROOT = Path(__file__).resolve().parents[1]
version, build = release_version()
if os.environ.get("CURRENT_PROJECT_VERSION") != build or os.environ.get("MARKETING_VERSION") != version:
    raise ValueError("Xcode release version differs from mac/Version.xcconfig")
source = ROOT / ".build/StoreEngine"
check_engine_sources(source)
app = (Path(os.environ["TARGET_BUILD_DIR"]) / os.environ["CONTENTS_FOLDER_PATH"]).resolve()
helpers = app / "Helpers"
# Only generated Able Warp helper output is replaced on rebuild.
legacy = helpers / "Engine"
if legacy.exists(): shutil.rmtree(legacy)
engine_app = helpers / "AudioEngine.app"
if engine_app.exists(): shutil.rmtree(engine_app)
contents = engine_app / "Contents"
macos = contents / "MacOS"
resources = contents / "Resources"
frameworks = contents / "Frameworks"
macos.mkdir(parents=True)
resources.mkdir(); frameworks.mkdir()
shutil.copy2(source / "ablewarp-engine", macos / "ablewarp-engine")
internal = resources / "_internal"
shutil.copytree(source / "_internal", internal, symlinks=True)
# Torch's protobuf compiler is a development tool, not a runtime dependency.
# Remove it before splitting code/data so no dangling links are created.
for protoc in (internal / "torch/bin").glob("protoc*"):
    if protoc.is_file() or protoc.is_symlink(): protoc.unlink()
(macos / "_internal").symlink_to("../Resources/_internal", target_is_directory=True)
# Preserve PyInstaller's directory relationships while separating code from
# data according to Apple's bundle layout. Python imports follow these links.
for framework in list(internal.rglob("*.framework")):
    if framework.is_symlink(): continue
    target = frameworks / framework.relative_to(internal)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(framework, target)
    framework.symlink_to(os.path.relpath(target, framework.parent), target_is_directory=True)
for path in list(internal.rglob("*")):
    if path.is_symlink() or not path.is_file(): continue
    with path.open("rb") as stream: magic = stream.read(4)
    if magic not in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"): continue
    target = frameworks / path.relative_to(internal)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(path, target)
    path.symlink_to(os.path.relpath(target, path.parent))
# Dot-prefixed dylib directories are data-package names, not Apple bundles.
# Keep loader-relative paths valid through a symlink to a plain directory name.
for directory in sorted(frameworks.rglob("*"), key=lambda p: len(p.parts), reverse=True):
    if directory.is_dir() and not directory.is_symlink() and "." in directory.name and directory.suffix != ".framework" and not any(p.suffix == ".framework" for p in directory.parents):
        target = directory.with_name("runtime-" + directory.name.replace(".", "-").lstrip("-"))
        directory.rename(target)
        directory.symlink_to(target.name, target_is_directory=True)
# PyInstaller recognizes .app layout and uses Contents/Frameworks as _MEIPASS.
# Link data into that import tree without placing real data directories in a
# code location. Mixed packages get links only for their non-code children.
def link_data(data, code):
    for item in data.iterdir():
        target = code / item.name
        if target.exists() or target.is_symlink():
            if item.is_dir() and not item.is_symlink() and target.is_dir():
                link_data(item, target.resolve())
        else:
            target.symlink_to(os.path.relpath(item, target.parent), target_is_directory=item.is_dir())
link_data(internal, frameworks)
for py_plist in frameworks.glob("Python.framework/**/Info.plist"):
    if py_plist.is_file() and not py_plist.is_symlink():
        metadata = plistlib.loads(py_plist.read_bytes())
        metadata["CFBundleSupportedPlatforms"] = ["MacOSX"]
        py_plist.write_bytes(plistlib.dumps(metadata))
(contents / "Info.plist").write_bytes(plistlib.dumps({
    "CFBundleIdentifier":"com.vrcg.ablewarp.audioengine", "CFBundleName":"Able Warp Audio Engine",
    "CFBundleExecutable":"ablewarp-engine", "CFBundlePackageType":"APPL", "CFBundleVersion":build,
    "CFBundleShortVersionString":version, "LSMinimumSystemVersion":"15.0", "LSUIElement":True,
    "CFBundleSupportedPlatforms":["MacOSX"],
    "CFBundleIconFile":"AppIcon",
}))
shutil.copy2(ROOT / ".build/AppIcon.icns", resources / "AppIcon.icns")
check_bundle_links(engine_app)
identity = os.environ.get("EXPANDED_CODE_SIGN_IDENTITY") or "-"
sign_engine(contents, identity)
subprocess.run(["codesign", "--force", "--sign", identity, "--options", "runtime", "--entitlements", str(ENTITLEMENTS), str(engine_app)], check=True)
outer_resources = app / "Resources"
outer_resources.mkdir(exist_ok=True)
shutil.copytree(ROOT / ".build/StoreNotices", outer_resources / "Notices", dirs_exist_ok=True)
shutil.copy2(ROOT / "docs/START-HERE.html", outer_resources / "START-HERE.html")

# Keep the full native ICNS, including 512pt @2x, even if actool emits a
# reduced legacy icon alongside Assets.car.
shutil.copy2(ROOT / ".build/AppIcon.icns", outer_resources / "AppIcon.icns")
# Fail before archive/export if asset staging omitted the required icon.
check_icon(outer_resources / "AppIcon.icns")
