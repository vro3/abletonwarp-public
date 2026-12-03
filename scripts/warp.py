"""Prepare full-track warp maps and check sidecars written by Ableton Live."""
import argparse
import csv
from itertools import groupby
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from batch_warp import AUDIO_TYPES, WARP_RECORD
from projects import build, mp3_live_delay_samples, read, sha
from timing import plan

CACHE = Path.home() / "Library/Caches/abletonwarp"
MANIFEST = "Warp manifest.json"

def prepare(source, output, checkpoint):
    if not source.is_dir():
        raise ValueError(f"Input folder does not exist: {source}")
    tracks = sorted(path for path in source.iterdir()
                    if path.is_file() and path.suffix.lower() in AUDIO_TYPES)
    return prepare_tracks(tracks, output, checkpoint)

def prepare_tracks(tracks, output, checkpoint, progress=None):
    import torch
    from beat_this.inference import Audio2Beats

    if output.exists():
        raise ValueError(f"Choose a new output folder: {output}")
    if not tracks:
        raise ValueError("No supported audio files were selected.")
    if not checkpoint.is_file():
        raise ValueError("The beat-detection model is missing. Reinstall the complete app download.")
    torch.set_num_threads(6)
    model = Audio2Beats(str(checkpoint))
    plans, failures, used = [], [], set()
    for index, track in enumerate(tracks):
        if progress:
            progress({"type": "analyzing", "name": track.name, "index": index, "total": len(tracks)})
        try:
            pcm = subprocess.check_output([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(track),
                "-map", "0:a:0", "-ac", "1", "-ar", "22050", "-f", "f32le", "-",
            ])
            beats, downbeats = model(np.frombuffer(pcm, dtype="<f4"), 22050)
            result = plan({"source": str(track), "beats": beats, "downbeats": downbeats})
        except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as err:
            if isinstance(err, subprocess.CalledProcessError):
                message = "This audio could not be decoded. Try exporting it as a WAV file."
            elif isinstance(err, OSError):
                message = "Could not read this audio. Check file access and that it is downloaded to your Mac."
            elif isinstance(err, RuntimeError):
                message = "The beat detector could not analyze this recording. Try a WAV copy or prepare it in Live."
                print(str(err), file=sys.stderr, flush=True)
            else:
                message = str(err)
            failures.append({"track": track.name, "error": message})
            if progress:
                progress({"type": "track_failed", "name": track.name, "message": message})
            else:
                print(f"Review required: {track.name} — {err}", flush=True)
            continue
        folder = track.stem if track.stem not in (".", "..", "") else "Track"
        base, suffix = folder, 2
        while folder.casefold() in used:
            folder = f"{base} ({suffix})"
            suffix += 1
        used.add(folder.casefold())
        result["folder_name"] = folder
        plans.append(result)
        if progress:
            progress({"type": "track_ready", "name": track.name, "bpm": result["bpm"], "flags": result["flags"]})
        else:
            print(f"{track.stem}: {result['bpm']:.2f} BPM, {len(result['anchors'])} markers", flush=True)
    if not plans:
        raise ValueError("No usable warp maps were produced.")
    build(output, plans)
    stored = [{**p, "audio": Path(p["audio"]).name} for p in plans]
    (output / MANIFEST).write_text(json.dumps({"version": 2, "plans": stored, "failures": failures}, indent=2))
    if not progress:
        print(f"{len(plans)} ready for Live; {len(failures)} could not be staged. {output}", flush=True)
    return {"plans": stored, "failures": failures}

def sidecar_matches(data, expected):
    if not data.startswith(b"\x06I"):
        return False
    matches = WARP_RECORD.finditer(data)
    groups = groupby(enumerate(matches), key=lambda item: item[1].start() - 32 * item[0])
    for _, group in groups:
        actual = [struct.unpack("<dd", match[1]) for _, match in group]
        if len(actual) == len(expected) and np.allclose(actual, expected, atol=1e-7, rtol=0):
            return True
    return False

def inspect_output(output):
    manifest = json.loads((output / MANIFEST).read_text())
    rows = []
    verified = 0
    for entry in manifest["plans"]:
        source = Path(entry["audio"])
        audio = output / entry.get("audio_relative", str(Path(source.stem) / source.name))
        if not audio.resolve().is_relative_to(output.resolve()):
            raise ValueError("The manifest references audio outside this output folder.")
        project = audio.with_suffix(".als")
        sidecar = audio.with_name(audio.name + ".asd")
        clip = next(read(project).iter("AudioClip"))
        markers = [(float(m.get("SecTime")), float(m.get("BeatTime")))
                   for m in clip.findall("WarpMarkers/WarpMarker")]
        tempo = float(read(project).find("LiveSet/MainTrack/DeviceChain/Mixer/Tempo/Manual").get("Value"))
        expected_hash = entry.get("source_sha256") or sha(source)
        # Live rewrites decimal BPM values through single-precision storage
        # (104.99 becomes 104.989998) when the user saves the review Set.
        if sha(audio) != expected_hash or not np.isclose(tempo, entry["bpm"], atol=1e-5, rtol=0) or float(clip.get("Time")) < 4:
            raise ValueError(f"Unexpected Set or copied audio data: {audio}")
        sr = int(clip.find("SampleRef/DefaultSampleRate").get("Value"))
        delay_s = mp3_live_delay_samples(audio) / float(sr)
        expected_anchors = [(round(s + delay_s, 6), b) for s, b in entry["anchors"]]
        if len(markers) != len(expected_anchors) or not np.allclose(markers, expected_anchors, atol=1e-5):
            raise ValueError(f"Set timing differs from the manifest: {project}")
        status = "Analysis pending"
        if sidecar.exists():
            status = "Verified" if sidecar_matches(sidecar.read_bytes(), markers) else "Warp markers missing or different"
        verified += status == "Verified"
        rows.append([source.stem, tempo, status, "; ".join(entry["flags"]),
                     entry["beat_p90_ms"], entry["attack_median_ms"], entry["stretch_pct"],
                     str(project.relative_to(output))])
    for failure in manifest["failures"]:
        rows.append([failure["track"], "", "Unable to stage", failure["error"], "", "", "", ""])
    rows.sort(key=lambda row: (row[2] == "Verified" and not row[3], row[0].casefold()))
    with (output / "Warp timing review.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Track", "Set BPM", "ASD check", "Timing review", "Model beat error p90 (ms)",
                         "Nearby attack offset median (ms)", "Largest local timing change (%)", "Review Set"])
        writer.writerows(rows)
    return {"verified": verified, "total": len(manifest["plans"]),
            "flagged": sum(bool(row[3]) for row in rows), "rows": rows,
            "failures": manifest["failures"]}

def verify(output):
    result = inspect_output(output)
    print(f"{result['verified']}/{result['total']} sidecars verified. {result['flagged']} tracks flagged.")
    return result["verified"] != result["total"] or bool(result["failures"])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    build_parser = actions.add_parser("prepare")
    build_parser.add_argument("source", type=Path)
    build_parser.add_argument("output", type=Path)
    build_parser.add_argument("--checkpoint", type=Path, default=CACHE / "final0.ckpt")
    actions.add_parser("verify").add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    if args.action == "prepare":
        prepare(args.source.expanduser().resolve(), output, args.checkpoint.expanduser())
        return 0
    return verify(output)

if __name__ == "__main__":
    raise SystemExit(main())
