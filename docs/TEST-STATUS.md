# Version 1.0 test handoff

Version 1.0 is prepared for hands-on testing. The public download should remain a draft until the Live checks below are complete.

## Checks completed

- `python -m unittest discover -s tests -v` with the pinned runtime: nine targeted checks passed. These cover MP3 header/encoder-delay cases, preserving an existing output, nonrecursive/deduplicated input selection, rejecting analysis-only or different ASD markers, Live's saved-tempo precision, irregular beats that previously produced NaN tempo, and rejection of a stale frozen engine. Source: `tests/test_engine.py`, `tests/test_release_inputs.py`.
- `tools/smoke_test.py` against the frozen engine, using an empty HOME and only `/usr/bin:/bin` in PATH: seven audio inputs prepared successfully at 104.99 BPM. Inputs covered WAV, 24-bit AIFF, FLAC, AAC M4A, Xing MP3, headerless MP3 and a duplicate title. Source audio stayed unchanged. A too-short input was reported separately without dropping successful tracks. Source: `tools/smoke_test.py` and the original generator `tools/make_demo.py`.
- The same smoke check moved the prepared folder and moved the originals away, then verified the output using its portable manifest hashes. No ASD defaults were expected before Live saved them.
- `tools/audit_bundle.py`: 110 native binaries checked; no absolute non-system dylib dependencies found; maximum declared deployment minimum was macOS 15.0. This is a dependency audit, not a test on older hardware or operating systems.
- Native Swift compilation completed; `codesign --verify --deep --strict` passed for the ad-hoc signature.
- The app opened, and its initial window was visually inspected. The screenshot is `docs/Able-Warp.png`. Full interactive UI testing remains part of the hands-on test.

## Next test in Live

1. Save any current Ableton work. In Able Warp, drop in a familiar rhythmic track and choose a destination.
2. Prepare it and open its generated Set. Check the empty opening bar, pickup, estimated tempo, and the click at the beginning, middle and end.
3. Change the Set tempo slightly and listen for artifacts.
4. Open the batch ASD Set, wait for analysis, select its clips in the Arrangement and use **Save Default Clip**.
5. Return to Able Warp and check the saved warp settings. Expect one verified default.
6. Create a fresh blank Live Set, import the copied audio, and confirm Warp and the markers restore. Listen against the metronome.
7. Repeat with a familiar real song, including MP3 if MP3 support will be advertised. The MP3 metadata correction is ported from the performance-session builder, but version 1.0 still needs a Live playback check.

Do not describe these listening/import checks, a fresh physical Mac, or broader Live version/edition compatibility as already verified.

## Distribution

The test build is ad-hoc signed and not Apple-notarized. Automatic approval review rejected inspecting local signing identities as credential probing; do not bypass that restriction or assume an identity is unavailable. Normal notarized distribution requires the appropriate approval and signing access.

The source is MIT, the synthesized practice audio is CC0, and bundled dependency notices accompany the app. Matching FFmpeg source and build options are included with the app package. No social posts have been sent; `docs/LAUNCH-KIT.md` contains draft copy for Vince.
