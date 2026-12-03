import Foundation

@main struct SandboxJobsTests {
    static func main() async throws {
        func check(_ value: Bool) { precondition(value) }
        let fm = FileManager.default
        let root = fm.temporaryDirectory.appendingPathComponent("AbleWarp-file-tests-\(UUID())")
        try fm.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: root) }
        var sources: [URL] = []
        for (name, data) in [("first", Data([1,2,3])), ("second", Data([4,5,6]))] {
            let dir = root.appendingPathComponent(name)
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
            let source = dir.appendingPathComponent("Same name.wav")
            try data.write(to: source); sources.append(source)
        }
        let job = try SandboxJob.stage(inputs: sources)
        defer { job.clean() }
        precondition(job.inputs[0] != job.inputs[1])
        check(try Data(contentsOf: job.inputs[0]) == Data([1,2,3]))
        check(try Data(contentsOf: job.inputs[1]) == Data([4,5,6]))
        let prepared = job.work.appendingPathComponent("Song - Warped")
        try fm.createDirectory(at: prepared, withIntermediateDirectories: true)
        try Data([7,8,9]).write(to: prepared.appendingPathComponent("audio.wav"))
        let first = try job.export(prepared, to: root)
        let second = try job.export(prepared, to: root)
        precondition(first != second)
        check(try Data(contentsOf: first.appendingPathComponent("audio.wav")) == Data([7,8,9]))
        let mapped = SandboxJob.remap(["output":prepared.path,"tracks":[["audio_path":prepared.appendingPathComponent("audio.wav").path]],"other":prepared.path+"-not-a-child"], from:prepared,to:first)
        precondition(mapped["output"] as? String == first.path)
        precondition(mapped["other"] as? String == prepared.path+"-not-a-child")
        let visible = root.appendingPathComponent("Exported $1 café")
        let message = "[Errno 2] No such file: '\(prepared.path)/song.wav'; retry '\(prepared.path)'"
        let errors = SandboxJob.remap(["error":message, "nested":[["error":message]], "similar":prepared.path+"-not-a-child", "unrelated":"/prefix"+prepared.path], from:prepared, to:visible)
        let expected = "[Errno 2] No such file: '\(visible.path)/song.wav'; retry '\(visible.path)'"
        precondition(errors["error"] as? String == expected)
        precondition((errors["nested"] as? [[String:String]])?.first?["error"] == expected)
        precondition(errors["similar"] as? String == prepared.path+"-not-a-child")
        precondition(errors["unrelated"] as? String == "/prefix"+prepared.path)
        let verify = try SandboxJob.stage(verifying:first)
        defer { verify.clean() }
        check(try Data(contentsOf: verify.work.appendingPathComponent("audio.wav")) == Data([7,8,9]))
        try Data("Original\n".utf8).write(to: first.appendingPathComponent("Warp timing review.csv"))
        try Data("Updated\n".utf8).write(to: verify.work.appendingPathComponent("Warp timing review.csv"))
        try verify.exportVerificationCSV(from: verify.work, to: first)
        check(try Data(contentsOf: first.appendingPathComponent("Warp timing review.csv")) == Data("Updated\n".utf8))
        check(try Data(contentsOf: sources[0]) == Data([1,2,3]))
        let cancel = Task { try Task.checkCancellation(); return try SandboxJob.stage(inputs:sources) }
        cancel.cancel()
        do { let unexpected = try await cancel.value; unexpected.clean(); fatalError("Cancelled staging succeeded") }
        catch is CancellationError {}
        print("PASS: duplicate names, byte preservation, non-overwrite export, path remapping, verification staging and CSV refresh, cancellation")
    }
}
