# Direct Mac download

Version 1.0 build 7 is distributed free through the
[Performance Percussion store](https://performancepercussion.com/store/able-warp/).
The form emails a 24-hour installer link. Newsletter enrollment is optional and
unchecked. This website delivery flow is separate from the offline app and the
Mac App Store submission.

The pinned file, byte count, SHA-256 and Apple notarization ID are recorded in
[`direct-release/release-1.0-build7.json`](direct-release/release-1.0-build7.json).
The binary is stored under an immutable, content-addressed key in the existing
private store download bucket. Never overwrite a released key.

## Packaging

Use the verified build 7 Xcode archive recorded in
[`app-store/verification-build-7.json`](app-store/verification-build-7.json).
Export that archive with `mac/ExportOptions-DeveloperID.plist`, using Xcode's
configured authorized account or authentication-key arguments:

```sh
xcodebuild -exportArchive \
  -archivePath .build/AbleWarp-7.xcarchive \
  -exportOptionsPlist mac/ExportOptions-DeveloperID.plist \
  -exportPath .build/DeveloperID-7 \
  -allowProvisioningUpdates
```

This re-signs the same sandboxed application and helper engine for Developer ID.
It does not alter the app's source, version or App Store submission. Preserve
relative bundle links when copying the exported app into a clean staging folder.
Include an Applications symlink, the offline guide, license and installation
instructions. Third-party notices and matching FFmpeg source are inside the app.

Create an **APFS** disk image with **ULMO (LZMA)** compression. The first HFS+
packaging attempt introduced Finder metadata on the mounted helper executable;
strict signature validation caught it. APFS preserves the verified bundle.
ULMO reduces the image below the existing upload tool's 300 MiB limit.

```sh
hdiutil create -volname 'Able Warp' -srcfolder .build/direct-7/stage \
  -format ULMO -fs APFS .build/direct-7/Able-Warp-1.0-build7-arm64.dmg
```

Verify the mounted app with `codesign --verify --deep --strict`, plus
`tools/check_bundle_links.py`, `tools/check_store_icon.py` and the frozen-engine
source-manifest check. Sign the DMG with the same Developer ID certificate as
the exported app, submit with `notarytool`, wait for **Accepted**, and staple and
validate its ticket. Reassess both the disk image and its mounted app with
Gatekeeper. Do not remove quarantine or bypass Gatekeeper.

Compute SHA-256 **after** stapling. Upload that exact file, read the whole object
back and compare its bytes and checksum before enabling the website's free
release catalog. Verify the deployed email link downloads the same artifact.

## Acceptance and limits

The packaged app launched through the native UI, used the audio/save-location
pickers, and prepared the original 40-second synthetic groove at 104.99 BPM.
Its output manifest has no failures and preserves the source hash. The direct
bundle audit covers 108 native binaries with no external non-system library
dependencies. The final installer passes strict signatures and Gatekeeper.
The seven-format, Live playback, saved-default and fresh-import checks for this
same source are recorded in [`docs/TEST-STATUS.md`](docs/TEST-STATUS.md).

Apple silicon and macOS 15 or later are required. Live 12.4.16 was tested;
Live is sold separately. Familiar real-song listening, a fresh physical Mac,
Intel/Windows and other Live versions/editions remain outside verified coverage.
