import AppKit
import SwiftUI

@main struct MakeIcon {
static func main() throws {
let output = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
for size in [16, 32, 64, 128, 256, 512, 1024] {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let s = CGFloat(size)
    NSColor(srgbRed: 10 / 255, green: 10 / 255, blue: 10 / 255, alpha: 1).setFill()
    NSBezierPath(roundedRect: NSRect(x: s * 0.098, y: s * 0.098, width: s * 0.804, height: s * 0.804), xRadius: s * 0.18, yRadius: s * 0.18).fill()
    let inset = s * 0.06
    let rect = CGRect(x: inset, y: inset, width: s - 2 * inset, height: s - 2 * inset)
    let context = NSGraphicsContext.current!.cgContext
    context.translateBy(x: 0, y: s)
    context.scaleBy(x: 1, y: -1)
    context.setLineWidth(s * 0.062)
    context.setLineCap(.round)
    context.setLineJoin(.round)
    for second in [false, true] {
        context.setStrokeColor((second ? NSColor(srgbRed: 43 / 255, green: 60 / 255, blue: 240 / 255, alpha: 1) : NSColor(white: 0.96, alpha: 1)).cgColor)
        context.addPath(WarpStroke(second: second).path(in: rect).cgPath)
        context.strokePath()
    }
    NSGraphicsContext.restoreGraphicsState()
    let data = rep.representation(using: .png, properties: [:])!
    if size <= 512 { try data.write(to: output.appendingPathComponent("icon_\(size)x\(size).png")) }
    if size >= 32 { try data.write(to: output.appendingPathComponent("icon_\(size/2)x\(size/2)@2x.png")) }
}

}
}
