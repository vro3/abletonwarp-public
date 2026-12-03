"""Build the small, LGPL-only audio tools used by the Mac app."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "9.0.2"
FLAGS = [
    "--disable-autodetect", "--disable-everything", "--disable-network",
    "--disable-doc", "--disable-debug", "--disable-shared", "--enable-static",
    "--enable-small", "--enable-ffmpeg", "--enable-ffprobe",
    "--enable-protocol=file,pipe", "--enable-demuxer=wav,aiff,flac,mp3,mov",
    "--enable-decoder=pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_s32le,pcm_s32be,pcm_f32le,pcm_f32be,pcm_f64le,pcm_f64be,pcm_u8,flac,mp3float,aac,alac",
    "--enable-parser=mpegaudio,aac,flac", "--enable-encoder=pcm_f32le,pcm_s16le",
    "--enable-muxer=pcm_f32le,wav", "--enable-filter=aresample,aformat,anull",
    "--extra-cflags=-mmacosx-version-min=14.0",
    "--extra-ldflags=-mmacosx-version-min=14.0",
]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    work = ROOT / ".build" / "ffmpeg"
    work.mkdir(parents=True, exist_ok=True)
    source = work / f"ffmpeg-{VERSION}"
    if not source.exists():
        with tarfile.open(args.archive) as archive:
            archive.extractall(work, filter="data")
    log = work / "build.log"
    with log.open("w") as out:
        subprocess.run([str(source / "configure"), *FLAGS], cwd=source, stdout=out, stderr=out, check=True)
        subprocess.run(["make", "-j6", "ffmpeg", "ffprobe"], cwd=source, stdout=out, stderr=out, check=True)
    destination = ROOT / ".build" / "audio-tools"
    destination.mkdir(exist_ok=True)
    for name in ("ffmpeg", "ffprobe"):
        shutil.copy2(source / name, destination / name)
    # Exercise the exact PCM conversion used by both beat analysis passes.
    subprocess.run([str(destination / "ffmpeg"), "-nostdin", "-v", "error", "-i",
                    str(ROOT / "demo/Practice Groove.wav"), "-map", "0:a:0", "-ac", "1",
                    "-ar", "22050", "-f", "f32le", "-"], stdout=subprocess.DEVNULL, check=True)
    shutil.copy2(source / "COPYING.LGPLv2.1", destination / "FFmpeg-LICENSE.txt")
    shutil.copy2(args.archive, destination / f"ffmpeg-{VERSION}.tar.xz")
    (destination / "FFmpeg-BUILD.txt").write_text(
        f"Source: https://ffmpeg.org/releases/ffmpeg-{VERSION}.tar.xz\n"
        f"SHA256: {hashlib.sha256(args.archive.read_bytes()).hexdigest()}\n"
        "Unmodified source. Rebuild with tools/build_ffmpeg.py.\n"
        "configure " + " ".join(FLAGS) + "\n"
    )
    print(destination, flush=True)

if __name__ == "__main__":
    main()
