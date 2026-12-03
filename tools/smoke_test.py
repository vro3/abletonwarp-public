"""Check the frozen engine, formats, source preservation and relocated output."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--encoder", type=Path, help="Reference FFmpeg with encoders for making original test fixtures")
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    audio = work / "input"
    audio.mkdir()
    base = ROOT / "demo/Practice Groove.wav"
    shutil.copy2(base, audio / "Groove.wav")
    duplicate = audio / "nested"
    duplicate.mkdir()
    shutil.copy2(base, duplicate / "Groove.wav")
    if args.encoder:
        for name, options in [
            ("Groove 24bit.aiff", ["-c:a", "pcm_s24be"]),
            ("Groove.flac", ["-c:a", "flac"]),
            ("Groove.m4a", ["-c:a", "aac", "-b:a", "192k"]),
            ("Groove.mp3", ["-c:a", "libmp3lame", "-b:a", "192k"]),
            ("Groove headerless.mp3", ["-c:a", "libmp3lame", "-b:a", "192k", "-write_xing", "0"]),
        ]:
            subprocess.run([str(args.encoder), "-nostdin", "-v", "error", "-i", str(base), *options, str(audio / name)], check=True)
    with wave.open(str(audio / "Too short.wav"), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(44100); out.writeframes(b"\x00" * 88200)
    hash_file = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    sources = {str(p): hash_file(p) for p in audio.rglob("*") if p.is_file()}
    home = work / "empty-home"
    home.mkdir()
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "TMPDIR": str(work), "OMP_NUM_THREADS": "6"}
    engine = args.engine.resolve()
    def run(arguments):
        result = subprocess.run([str(engine), *map(str, arguments)], env=env, text=True, capture_output=True, timeout=300)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    self_check = run(["self-check"])[-1]
    events = run(["prepare", audio, duplicate / "Groove.wav", "--destination", work])
    completed = next(e for e in events if e["type"] == "complete")
    expected = 7 if args.encoder else 2
    assert len(completed["tracks"]) == expected, completed
    assert len(completed["failures"]) == 1, completed
    assert "Too short.wav" == completed["failures"][0]["track"]
    assert all(abs(t["bpm"] - 105) < .15 for t in completed["tracks"]), completed
    assert len({str(Path(t["set_path"]).parent) for t in completed["tracks"]}) == expected
    assert all(hash_file(Path(p)) == digest for p, digest in sources.items())
    output = Path(completed["output"])
    relocated = work / "Moved prepared folder"
    output.rename(relocated)
    audio.rename(work / "Source files moved away")
    checked = run(["verify", relocated])[-1]
    assert checked["total"] == expected and checked["verified"] == 0, checked
    assert all(Path(t["set_path"]).is_file() and Path(t["audio_path"]).is_file() for t in checked["tracks"])
    evidence = {
        "self_check": self_check, "format_count": expected, "source_audio_preserved": True,
        "duplicate_titles_preserved": True, "short_audio_reported_separately": True,
        "relocated_output_verified_without_original_paths": True,
        "saved_asd_defaults_expected_before_live": 0,
        "tracks": [{"name": t["name"], "bpm": t["bpm"], "flags": t["flags"]} for t in checked["tracks"]],
        "not_tested": ["Live audition", "native Save Default Clip", "fresh import inside Live", "fresh physical Mac", "older macOS and Live editions"],
    }
    (work / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))

if __name__ == "__main__":
    main()
