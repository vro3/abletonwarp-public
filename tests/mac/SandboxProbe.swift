import AppKit
import Foundation

@main struct SandboxProbe {
    static func main() throws {
        let fm = FileManager.default
        let cache = fm.urls(for: .cachesDirectory, in: .userDomainMask)[0]
        try fm.createDirectory(at: cache, withIntermediateDirectories: true)
        let result = cache.appendingPathComponent("sandbox-probe.json")
        var report: [String: Any] = ["home":NSHomeDirectory()]
        guard let deniedPath = Bundle.main.object(forInfoDictionaryKey:"AbleWarpProbeDeniedPath") as? String else { fatalError("Configure the denied-access fixture path in the probe Info.plist") }
        let sentinel = URL(fileURLWithPath:deniedPath)
        report["outsideReadDenied"] = (try? Data(contentsOf:sentinel)) == nil
        let fixture = Bundle.main.resourceURL!.appendingPathComponent("Practice Groove.wav")
        let job = try SandboxJob.stage(inputs:[fixture])
        defer { job.clean() }
        let engine = Bundle.main.bundleURL.appendingPathComponent("Contents/Helpers/AudioEngine.app/Contents/MacOS/ablewarp-engine")
        let task = Process()
        task.executableURL = engine
        task.arguments = ["prepare",job.inputs[0].path,"--destination",job.work.path]
        task.environment = ["PATH":"/usr/bin:/bin", "OMP_NUM_THREADS":"6", "HOME":NSHomeDirectory()]
        let pipe = Pipe(); task.standardOutput = pipe
        let log = cache.appendingPathComponent("sandbox-engine.log")
        fm.createFile(atPath:log.path,contents:nil)
        let handle = try FileHandle(forWritingTo:log); task.standardError = handle
        do {
            try task.run()
            DispatchQueue.global().asyncAfter(deadline:.now()+150) { if task.isRunning { task.terminate() } }
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            task.waitUntilExit()
            report["exitCode"] = task.terminationStatus
            let events = String(data:data,encoding:.utf8)!.split(separator:"\n").compactMap { try? JSONSerialization.jsonObject(with:Data($0.utf8)) as? [String:Any] }
            report["events"] = events
            if let complete = events.last, complete["type"] as? String == "complete", let path = complete["output"] as? String {
                let exportFolder = cache.appendingPathComponent("Exported")
                try fm.createDirectory(at:exportFolder,withIntermediateDirectories:true)
                let saved = try job.export(URL(fileURLWithPath:path),to:exportFolder)
                report["saved"] = saved.path
                report["remapped"] = SandboxJob.remap(complete,from:URL(fileURLWithPath:path),to:saved)
            }
        } catch { report["error"] = error.localizedDescription }
        try? handle.close()
        try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]).write(to:result)
    }
}
