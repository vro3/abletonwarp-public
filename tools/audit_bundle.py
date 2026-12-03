"""Reject machine-specific dylib links and report deployment requirements."""
import argparse
import json
from pathlib import Path
import re
import subprocess

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("app", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    checked, dependencies, minimums, seen = [], [], {}, set()
    for path in args.app.rglob("*"):
        if not path.is_file() or path.resolve() in seen:
            continue
        seen.add(path.resolve())
        with path.open("rb") as handle:
            magic = handle.read(4)
        if magic not in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"):
            continue
        relative = str(path.relative_to(args.app))
        checked.append(relative)
        links = subprocess.check_output(["otool", "-L", str(path)], text=True)
        for line in links.splitlines()[1:]:
            library = line.strip().split(" (", 1)[0]
            if library.startswith("/") and not library.startswith(("/usr/lib/", "/System/Library/")):
                # A dylib's own install name is metadata, not a linked dependency.
                if line == links.splitlines()[1] and path.suffix in (".dylib", ".so") and library.endswith(path.name):
                    continue
                dependencies.append({"file": relative, "link": library})
        load = subprocess.check_output(["otool", "-l", str(path)], text=True)
        versions = re.findall(r"\bminos (\d+\.\d+(?:\.\d+)?)", load)
        versions += re.findall(r"cmd LC_VERSION_MIN_MACOSX\s+cmdsize \d+\s+version (\d+\.\d+(?:\.\d+)?)", load)
        if versions:
            minimums[relative] = max(versions, key=lambda value: tuple(map(int, value.split("."))))
    too_new = {file: version for file, version in minimums.items() if tuple(map(int, version.split("."))) > (15, 0, 0)}
    # Pad tuples when comparing 15.0 with 15.0.0.
    too_new = {file: version for file, version in too_new.items() if tuple((list(map(int, version.split("."))) + [0, 0])[:3]) > (15, 0, 0)}
    report = {"native_binaries_checked": len(checked), "external_non_system_links": dependencies,
              "minimum_macos": max(minimums.values(), key=lambda value: tuple(map(int, value.split(".")))) if minimums else None,
              "libraries_requiring_newer_than_macos_15": too_new}
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if dependencies or too_new:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
