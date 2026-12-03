"""Require every bundled symlink to survive relocation with the app."""
from pathlib import Path
import sys


def check_bundle_links(root):
    root = Path(root).resolve()
    count = 0
    errors = []
    for path in root.rglob("*"):
        if not path.is_symlink():
            continue
        count += 1
        target = path.readlink()
        if target.is_absolute():
            errors.append(str(path.relative_to(root)) + ": absolute target")
            continue
        try:
            path.resolve(strict=True).relative_to(root)
        except (OSError, RuntimeError, ValueError):
            errors.append(str(path.relative_to(root)) + ": broken or outside bundle")
    if errors:
        raise ValueError("Non-portable bundle links: " + "; ".join(errors[:8]))
    return count


if __name__ == "__main__":
    print(f"PASS: {check_bundle_links(sys.argv[1])} relative bundle links remain inside the app")
