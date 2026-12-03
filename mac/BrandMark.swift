import SwiftUI

// Master geometry also used by Icon.swift and brand/able-warp-glyph.svg.
// A white wave folds into an extended blue stroke: audio becoming a warp map.
struct WarpStroke: Shape {
    var second = false
    func path(in rect: CGRect) -> Path {
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
            CGPoint(x: rect.minX + x / 1024 * rect.width, y: rect.minY + y / 1024 * rect.height)
        }
        var path = Path()
        if second {
            path.move(to: p(504, 356))
            path.addLine(to: p(636, 680))
            path.addQuadCurve(to: p(670, 680), control: p(653, 722))
            path.addLine(to: p(808, 276))
        } else {
            path.move(to: p(216, 340))
            path.addLine(to: p(340, 680))
            path.addQuadCurve(to: p(374, 680), control: p(357, 722))
            path.addLine(to: p(504, 356))
        }
        return path
    }
}

struct WaveMark: View {
    var large = false
    var body: some View {
        ZStack {
            WarpStroke().stroke(Color(white: 0.96), style: StrokeStyle(lineWidth: large ? 4.3 : 3.1, lineCap: .round, lineJoin: .round))
            WarpStroke(second: true).stroke(Color(.sRGB, red: 43 / 255, green: 60 / 255, blue: 240 / 255), style: StrokeStyle(lineWidth: large ? 4.3 : 3.1, lineCap: .round, lineJoin: .round))
        }.frame(width: large ? 56 : 40, height: large ? 56 : 40)
            .accessibilityLabel("Able Warp")
    }
}
