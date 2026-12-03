"""Render real SwiftUI screens without using personal recordings or paths."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
build = ROOT / ".build"
source = (ROOT / "mac/AbleWarp.swift").read_text()
source = source.replace("@main struct AbleWarpApp: App", "struct AbleWarpApp: App")
source = source.replace("@StateObject private var model = WarpModel()", "@StateObject private var model = screenshotModel()")
source += r'''
@MainActor func screenshotModel() -> WarpModel {
    let model = WarpModel()
    model.page = CommandLine.arguments[2]
    return model
}
@main struct RenderStoreScreens {
    @MainActor static func main() throws {
        NSApplication.shared.setActivationPolicy(.prohibited)
        let view = NSHostingView(rootView:ContentView().preferredColorScheme(.dark))
        view.frame = NSRect(x:0,y:0,width:1440,height:900)
        let window = NSWindow(contentRect:view.frame,styleMask:[.borderless],backing:.buffered,defer:false)
        window.contentView = view
        window.setFrameOrigin(NSPoint(x:-10000,y:-10000))
        window.orderFront(nil)
        view.layoutSubtreeIfNeeded()
        RunLoop.current.run(until:Date().addingTimeInterval(0.8))
        let rep = view.bitmapImageRepForCachingDisplay(in:view.bounds)!
        view.cacheDisplay(in:view.bounds,to:rep)
        try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[1]))
    }
}
'''
(build / "StoreScreens.swift").write_text(source)
subprocess.run(["xcrun","swiftc","-parse-as-library","-swift-version","5","-O",str(build/"StoreScreens.swift"),str(ROOT/"mac/BrandMark.swift"),str(ROOT/"mac/SandboxJobs.swift"),"-module-cache-path",str(build/"swift-cache"),"-o",str(build/"store-screens"),"-framework","SwiftUI","-framework","AppKit"],check=True)
output = ROOT / "app-store/screenshots"
output.mkdir(parents=True,exist_ok=True)
for name, page in [("01-prepare","prepare"),("02-how-it-works","guide"),("03-reuse","reuse")]:
    subprocess.run([str(build/"store-screens"),str(output/(name+".png")),page],check=True)
