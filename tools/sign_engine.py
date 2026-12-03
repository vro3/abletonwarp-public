"""Sign nested Python code inside-out; only executable helpers inherit sandbox."""
from pathlib import Path
import hashlib
import struct
import subprocess

ENTITLEMENTS = Path(__file__).resolve().parents[1] / "mac/Engine.entitlements"

def sign_engine(root, identity="-"):
    root = Path(root)
    files = []
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as stream:
            header = stream.read(16)
        if header[:4] != b"\xcf\xfa\xed\xfe":
            continue
        executable = struct.unpack("<I", header[12:16])[0] == 2
        files.append((path, executable))
    for path, executable in sorted(files, key=lambda row: len(row[0].parts), reverse=True):
        command = ["codesign", "--force", "--sign", identity, "--options", "runtime"]
        if executable:
            identifier = "com.vrcg.ablewarp.engine." + hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:16]
            command += ["--identifier", identifier, "--entitlements", str(ENTITLEMENTS)]
        subprocess.run(command + [str(path)], check=True, stdout=subprocess.DEVNULL, stderr=None)
    for framework in sorted(root.rglob("*.framework"), key=lambda p: len(p.parts), reverse=True):
        if framework.is_symlink(): continue
        subprocess.run(["codesign", "--force", "--sign", identity, "--options", "runtime", str(framework)], check=True, stderr=None)
    print(f"Signed {len(files)} bundled native binaries", flush=True)
