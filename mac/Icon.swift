import AppKit
import Foundation

let output = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
for size in [16, 32, 64, 128, 256, 512, 1024] {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let s = CGFloat(size)
    NSColor.black.setFill()
    NSBezierPath(roundedRect: NSRect(x: s * 0.04, y: s * 0.04, width: s * 0.92, height: s * 0.92), xRadius: s * 0.21, yRadius: s * 0.21).fill()
    NSColor(srgbRed: 43 / 255, green: 60 / 255, blue: 240 / 255, alpha: 1).setFill()
    for (i, height) in [0.30, 0.60, 1.0, 0.45, 0.80, 0.35].enumerated() {
        let h = s * 0.48 * height
        NSBezierPath(roundedRect: NSRect(x: s * (0.235 + Double(i) * 0.09), y: (s - h) / 2, width: s * 0.055, height: h), xRadius: s * 0.0275, yRadius: s * 0.0275).fill()
    }
    NSGraphicsContext.restoreGraphicsState()
    let data = rep.representation(using: .png, properties: [:])!
    if size <= 512 { try data.write(to: output.appendingPathComponent("icon_\(size)x\(size).png")) }
    if size >= 32 { try data.write(to: output.appendingPathComponent("icon_\(size/2)x\(size/2)@2x.png")) }
}
