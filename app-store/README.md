# Mac App Store delivery

Able Warp is a free macOS app, bundle ID `com.vrcg.ablewarp`, Apple ID `6842286394`.
The App Store Connect record is [here](https://appstoreconnect.apple.com/apps/6842286394/distribution).
Version 1.0 uses build 7, defined once in `mac/Version.xcconfig` for Xcode,
the direct app, and the nested engine. The source listing is `listing.json`; the screenshot
renderer reads the actual SwiftUI views and includes no personal recordings.

Submitted December 3, 2026 at 11:25 AM CST: **Waiting for Review**, free, with
automatic release after approval. Build 7 is VALID and selected; builds 3–6 are
superseded. [Submission readback](submission-build-7.json) records the exact
submission, build and installer checksum. The Mac App Store version is not yet publicly available. A separate [free direct download](https://performancepercussion.com/store/able-warp/) is Developer ID signed and notarized; see [the direct-release record](../DIRECT-RELEASE.md).

## Build

Build the pinned direct-distribution engine with `tools/build_mac.py` first, as
described in the main README. Then stage that verified app for Xcode:

```sh
python3 tools/prepare_store.py --app '/path/to/Able Warp.app' --ffmpeg-source '/path/to/ffmpeg-9.0.2.tar.xz'
xcodebuild -project mac/AbleWarp.xcodeproj -scheme AbleWarp -configuration Release -destination 'generic/platform=macOS' -archivePath .build/AbleWarp.xcarchive archive -allowProvisioningUpdates
xcodebuild -exportArchive -archivePath .build/AbleWarp.xcarchive -exportOptionsPlist mac/ExportOptions.plist -exportPath .build/AppStoreExport -allowProvisioningUpdates
```

An authorized Apple Developer account must be configured in Xcode, or supply
Xcode's authentication-key arguments. Never commit signing keys or profiles.
XcodeGen regenerates the project from `mac/project.yml`.
Increment the build number in `mac/Version.xcconfig` before a new upload.
The frozen engine contains a source-hash manifest; direct-build reuse, Store
staging, and the Xcode embed phase reject an engine from different source.

`tools/embed_store_engine.py` separates native code and data in a conventional
nested helper app. Cross-links preserve PyInstaller's import paths. It signs
native libraries and frameworks inside-out with Xcode's selected identity.
Executable helpers have exactly sandbox + inherit entitlements, following
[Apple's helper guidance](https://developer.apple.com/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app).
The main app has sandbox + user-selected read/write. It requests no network,
microphone, automation, or broad filesystem access.

The native parent holds selected URL scopes, stages private input copies, runs
the engine inside the container, and atomically exports a new uniquely named
folder. Python and FFmpeg never need the native parent's dynamic file grants.
Matching FFmpeg source and third-party notices are included inside the app.
The full native ICNS is copied after asset compilation; a build-time guard
requires its 512pt @2x image before the archive can succeed. A second guard
rejects absolute, broken, or outside-bundle symlinks. Build paths are canonicalized
before cross-links are created so `/tmp` and `/private/tmp` aliases cannot leak
into package references.

## Verification

Build 7's reconciled source and exported-package checks are recorded in
[`verification-build-7.json`](verification-build-7.json). Builds 3–6 are superseded;
do not select them for submission. The build 7 installer passed
`xcrun altool --validate-app` with no errors. Apple processing/review is separate.

- Nine Python tests pass, including Live's saved-tempo precision, the irregular-beat NaN regression and
  rejection of a frozen engine from older source.
- Native file tests cover same-name inputs, source bytes, non-overwrite export,
  embedded error-path remapping, verification staging, CSV refresh, and cancellation.
- An Apple Development signed sandbox probe processed the original synthetic
  105 BPM recording, generated projects, and exported them inside its container.
  A read of the separately created outside-container fixture was denied.
- Xcode archive and App Store export succeeded.
- 108 native binaries audited: no external non-system dependencies; macOS 15.0
  is the highest minimum deployment version. Apple signature verification passes
  with access to system trust services.
- Live 12.4.16 opened and played the synthetic 105 BPM project. Save Default
  Clip wrote all seven native sidecars; the final frozen engine and signed app
  both verified 7/7. A new Set imported the WAV with Warp on, Complex mode,
  and all five intended markers restored. Its saved XML was checked as well.
- The signed Store app's native input/destination pickers, external export,
  short-input reporting, active-job quit confirmation and verification CSV
  copyback were exercised. The previous local app was preserved and the
  verified sandboxed development build 7 was installed for further testing.
- Subjective real-song listening and a fresh physical Mac remain untested.

Validate the exported package with Apple's current upload tool before upload.
App Store processing and review determine acceptance; a successful local archive
or export does not mean the app is approved or available for download.

The privacy declaration is published as Data Not Collected, after Vince's
action-time confirmation of Apple's certification. The private App Review contact
is configured with his authorization; no contact details are stored in this repo.
`listing.json` also records the selected-file access explanation saved for review.
