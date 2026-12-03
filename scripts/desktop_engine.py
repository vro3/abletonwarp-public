"""JSON-lines bridge between the native Mac app and the local warp engine."""
import argparse
import json
import os
from pathlib import Path
import sys

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if (HERE / "bin").is_dir():
    os.environ["PATH"] = str(HERE / "bin") + os.pathsep + "/usr/bin:/bin"
sys.path.insert(0, str(HERE))

from batch_warp import AUDIO_TYPES
from warp import inspect_output, prepare_tracks, MANIFEST

def emit(event):
    print(json.dumps(event, allow_nan=False), flush=True)

def collect(paths):
    result, seen = [], set()
    for path in paths:
        path = Path(path).expanduser().resolve()
        candidates = sorted(path.iterdir()) if path.is_dir() else [path]
        for item in candidates:
            if item.is_file() and item.suffix.lower() in AUDIO_TYPES and item.resolve() not in seen:
                result.append(item.resolve())
                seen.add(item.resolve())
    return result

def unique_output(parent, base):
    candidate = parent / f"{base} - Warped"
    number = 2
    while candidate.exists():
        candidate = parent / f"{base} - Warped ({number})"
        number += 1
    return candidate

def report(output, event_type):
    checked = inspect_output(output)
    manifest = json.loads((output / MANIFEST).read_text())
    by_project = {row[7]: row[2] for row in checked["rows"] if row[7]}
    tracks = []
    for entry in manifest["plans"]:
        audio = output / entry.get("audio_relative", str(Path(Path(entry["audio"]).stem) / Path(entry["audio"]).name))
        project = audio.with_suffix(".als")
        tracks.append({"name": audio.name, "bpm": entry["bpm"], "flags": entry["flags"],
                       "set_path": str(project), "audio_path": str(audio),
                       "sidecar_status": by_project[str(project.relative_to(output))]})
    return {"type": event_type, "output": str(output), "tracks": tracks,
            "failures": checked["failures"], "verified": checked["verified"], "total": checked["total"]}

def write_guide(output):
    guide = HERE / "START-HERE.html"
    if guide.is_file():
        (output / "START HERE.html").write_bytes(guide.read_bytes())

def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    prepare = actions.add_parser("prepare")
    prepare.add_argument("paths", nargs="+", type=Path)
    prepare.add_argument("--destination", type=Path, required=True)
    prepare.add_argument("--checkpoint", type=Path, default=HERE / "final0.ckpt")
    check = actions.add_parser("verify")
    check.add_argument("output", type=Path)
    actions.add_parser("self-check")
    args = parser.parse_args()
    try:
        if args.action == "self-check":
            import subprocess
            import torch
            from beat_this.inference import Audio2Beats
            if not (HERE / "final0.ckpt").is_file():
                raise ValueError("The bundled beat-detection model is missing.")
            Audio2Beats(str(HERE / "final0.ckpt"))
            for tool in ("ffmpeg", "ffprobe"):
                subprocess.run([tool, "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            emit({"type": "self_check", "ok": True, "torch": torch.__version__})
        elif args.action == "verify":
            emit(report(args.output.expanduser().resolve(), "verified"))
        else:
            files = collect(args.paths)
            if not files:
                raise ValueError("Choose WAV, AIFF, FLAC, MP3 or M4A audio. Folder imports include files directly inside the folder.")
            parent = args.destination.expanduser().resolve()
            if not parent.is_dir():
                raise ValueError("Choose an existing folder for the prepared projects.")
            if len(files) == 1:
                base = files[0].stem
            elif len(args.paths) == 1 and args.paths[0].is_dir():
                base = args.paths[0].name
            else:
                base = "Able Warp Tracks"
            output = unique_output(parent, base)
            emit({"type": "starting", "total": len(files), "output": str(output)})
            prepare_tracks(files, output, args.checkpoint, progress=emit)
            write_guide(output)
            emit(report(output, "complete"))
        return 0
    except Exception as error:
        emit({"type": "error", "message": str(error) or error.__class__.__name__})
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
