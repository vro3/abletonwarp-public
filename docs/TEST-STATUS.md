# Version 1.0 test handoff

Version 1.0 build 7 is submitted and **Waiting for Review**, free with automatic release after Apple approves it. Its signed installer passed Apple's validator with no errors, and Apple marked it VALID before selection. [The release evidence](../app-store/verification-build-7.json) identifies the exact source and package checksum; [submission readback](../app-store/submission-build-7.json) records the accepted review submission. The Mac App Store version is not yet publicly available. The direct download is available free from [Performance Percussion](https://performancepercussion.com/store/able-warp/).

## Checks completed

- `python -m unittest discover -s tests -v` with the pinned runtime: nine targeted checks passed. These cover MP3 header/encoder-delay cases, preserving an existing output, nonrecursive/deduplicated input selection, rejecting analysis-only or different ASD markers, Live's saved-tempo precision, irregular beats that previously produced NaN tempo, and rejection of a stale frozen engine. Source: `tests/test_engine.py`, `tests/test_release_inputs.py`.
- `tools/smoke_test.py` against the frozen engine, using an empty HOME and only `/usr/bin:/bin` in PATH: seven audio inputs prepared successfully at 104.99 BPM. Inputs covered WAV, 24-bit AIFF, FLAC, AAC M4A, Xing MP3, headerless MP3 and a duplicate title. Source audio stayed unchanged. A too-short input was reported separately without dropping successful tracks. Source: `tools/smoke_test.py` and the original generator `tools/make_demo.py`.
- The same smoke check moved the prepared folder and moved the originals away, then verified the output using its portable manifest hashes. No ASD defaults were expected before Live saved them.
- `tools/audit_bundle.py` against the exported build 7 installer: 108 native binaries checked; no absolute non-system dylib dependencies found; maximum declared deployment minimum was macOS 15.0. This is a dependency audit, not a test on older hardware or operating systems.
- Native Swift compilation completed; `codesign --verify --deep --strict` passed for the ad-hoc signature.
- The sandboxed Store app used its native audio and destination pickers, prepared six tracks and reported the too-short file separately, exported outside its container, displayed its active-job quit guard, and verified 7/7 Live-written defaults. Verification CSV copyback completed.
- Ableton Live 12.4.16 loaded and played the synthetic per-song project with its metronome. **Save Default Clip** wrote seven sidecars, all verified against the intended markers by both the final frozen engine and signed app. A fresh Set imported the copied WAV with Warp enabled, Complex mode and all five markers restored; the saved Set XML matches the intended coordinates.
- Saving a review Set in Live exposed BPM rounding (`104.99` → `104.989998`); the verifier now allows that small precision difference while retaining audio hashes and marker validation. The regression test rejects a meaningful BPM change and changed audio.

## Remaining hands-on acceptance

1. Prepare a familiar real song, including MP3. Listen against the click at the beginning, middle and end, including any pickup.
2. Change the project tempo slightly and listen for artifacts.
3. Save its native defaults, verify them in Able Warp, and reimport that real song into a fresh Set. The completed synthetic check does not establish musical quality for every recording.
4. Repeat the installation and preparation flow on a fresh physical Mac before claiming that environment was tested.

The synthetic playback, native sidecar export and fresh WAV import above are verified. Subjective listening to familiar real songs, fresh physical Mac acceptance and broader Live version/edition compatibility remain untested.

## Distribution

The local installed build 7 is the sandboxed Apple Development build from the successful Xcode archive. Its exported App Store installer has a valid strict deep Apple distribution signature and passed `altool --validate-app`. The direct-download installer is Developer ID signed, notarized and stapled. Both its disk image and mounted application pass Gatekeeper and strict signature verification. Native audio/save pickers and preparation passed at 104.99 BPM with original/copy hashes preserved. See [the release record](../direct-release/release-1.0-build7.json). Normal Xcode automatic signing worked; no signing identities were enumerated.

The source is MIT, the synthesized practice audio is CC0, and bundled dependency notices accompany the app. Matching FFmpeg source and build options are included with the app package. No social posts have been sent; `docs/LAUNCH-KIT.md` contains draft copy for Vince.
