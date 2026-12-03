# Able Warp

**Your audio. On the grid.** A free Mac tool by Vince Romanelli that prepares songs and recordings for Ableton Live.

Drop in audio, get an estimated tempo and a warped Live Set, then listen and play. Audio processing happens on your Mac. No account, upload, AI subscription, Python installation, extra plug-ins, or AbleSet is needed when using the packaged app.

![Able Warp Mac app](docs/Able-Warp.png)

## Start here

The first Mac beta is being prepared for hands-on testing. Use the downloadable app when it is attached to a release; GitHub's “Source code” zip is developer source, not the app.

1. Unzip the complete download. Move **Able Warp.app** to Applications or another writable location.
2. Open the app and choose **Try a practice groove**, or drop in your own audio.
3. Click **Prepare tracks**. A new `… - Warped` folder is created next to your source by default. Change the destination in the app if needed.
4. Save your current Ableton work, then open a prepared song's `.als`. The project contains its estimated tempo and warp map.
5. Turn on the metronome. Listen to the beginning, middle, and end; review any warnings and adjust markers when needed.

See the [complete walkthrough](docs/WALKTHROUGH.md), or open **How it works** inside the app. Each output folder also includes an offline `START HERE.html` guide.

## Requirements and scope

- **Apple Silicon Mac, macOS 15 or later.** Intel and Windows builds are not included in this beta.
- **Compatible Ableton Live.** The bundled template identifies itself as Live 12.4.16 and uses Complex warping. Version and edition compatibility must be checked before claiming broader support. See [Ableton's compatibility guidance](https://help.ableton.com/hc/en-us/articles/360000841004-Backward-Compatibility).
- WAV, AIFF, FLAC, MP3 and M4A inputs. Folders include audio directly inside the folder, without recursive scanning.
- Designed for sufficiently long, rhythmic recordings in **4/4**. Short loops, one shots, unusual meters and rubato passages may need manual preparation.

The app estimates timing. It does not promise a perfect warp for every recording. A file check does not replace listening before a performance.

## What gets created?

```text
My Songs - Warped/
  Song/
    Song.wav                  # unchanged copy of the source
    Song.als                  # warp map + detected Set tempo
  Warped Tracks - Batch ASD.als
  Warp manifest.json
  Warp timing review.csv
  START HERE.html
```

Existing output folders get numbered siblings; source audio and existing sidecars are not overwritten. Duplicate titles get distinct numbered project folders. A partial folder may remain if preparation is interrupted; start a new batch to create another output folder.

## Reuse the warp in another Set

The generated `.als` already stores the warp map. To import the audio into other Sets with the same settings:

1. Save your current work and open `Warped Tracks - Batch ASD.als`.
2. Wait for waveform analysis. Focus the Arrangement and select its prepared clips with **⌘A**.
3. In Clip View, click **Save Default Clip** in the header. Saving the Set is a separate action.
4. In Able Warp, choose **Reuse in any Set → Check saved warp settings**.
5. Import the audio from the output folder into a fresh Set. Keep `Song.wav` and `Song.wav.asd` together when moving files.

Live writes the `.asd` file. The app checks its stored markers; it does not manufacture an ASD file or use private Ableton APIs. An ASD containing waveform analysis alone is not sufficient. New imports normally follow the destination Set's tempo, and defaults do not retroactively update existing clips. See [Ableton's manual](https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#analysis-files-asd).

## How AI is used

[Beat This!](https://github.com/CPJKU/beat_this), by Francesco Foscarin, Jan Schlüter and Gerhard Widmer at JKU, estimates beats and downbeats. Able Warp uses those estimates and transient checks to prepare a map. It does not compose songs, generate audio, separate stems, or transcribe MIDI. The demo is an original synthesized drum exercise, with no third-party samples.

No telemetry, account system, or audio upload is implemented. Documentation links open in a browser only when clicked.

## Beta signing

This initial test package is ad-hoc signed, **not Apple-notarized**. macOS may block a downloaded copy. If you choose to run it after verifying its source and checksum, use macOS **System Settings → Privacy & Security → Open Anyway**. Do not disable Gatekeeper. See [Apple's instructions](https://support.apple.com/en-us/102445).

## Build from source

Requires Xcode command-line tools and Python 3.12. Build on Apple Silicon. Quit a running Able Warp app before rebuilding its generated bundle.

```sh
uv venv --python 3.12 .build-venv
uv pip install --python .build-venv/bin/python -r requirements-build.txt
curl -L --fail https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz -o /tmp/ffmpeg-9.0.2.tar.xz
.build-venv/bin/python tools/build_ffmpeg.py /tmp/ffmpeg-9.0.2.tar.xz
curl -L --fail https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt -o /tmp/final0.ckpt
.build-venv/bin/python tools/build_mac.py --runtime-python .build-venv/bin/python --checkpoint /tmp/final0.ckpt
```

The output is `dist/Able Warp.app`. This includes the Python engine, model and an audio-only, static LGPL FFmpeg build with no Homebrew dependencies. See the build scripts for exact options. Matching unmodified FFmpeg source and build instructions accompany the release download. All binaries can be rebuilt; FFmpeg executables can be replaced inside the app for local use.

Developer checks:

```sh
.build-venv/bin/python -m unittest discover -s tests -v
"dist/Able Warp.app/Contents/Resources/Engine/ablewarp-engine" self-check
```

The original folder-oriented CLI remains available through `scripts/warp.py`; [runtime setup](references/runtime.md) covers it. The installed agent skill remains documented in [SKILL.md](SKILL.md). `scripts/live-batch.js` is a legacy agent helper and is not required by the Mac app.

## License and credits

Application source: [MIT](LICENSE). Practice audio: [CC0](demo/LICENSE.txt). Dependencies retain their licenses. The app contains third-party notices, including Beat This! / JKU, PyTorch, NumPy, FFmpeg, Python and PyInstaller.

Independent software, not affiliated with or endorsed by Ableton.
