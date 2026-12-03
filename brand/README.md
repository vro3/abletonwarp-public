# Able Warp mark

A continuous W-shaped wave changes from white to Performance Percussion blue
(`#2B3CF0`); the last stroke extends upward. The app icon uses the same geometry
on a charcoal macOS tile. It matches the suite's simple white/blue marks while
remaining recognizable at small sizes.

`able-warp-glyph.svg` is the portable vector. `mac/BrandMark.swift` supplies the
same paths to the SwiftUI sidebar and native icon renderer. `mac/Icon.swift`
generates every icon size from those paths; do not hand-edit the rasters.
