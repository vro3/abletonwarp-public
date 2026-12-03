import Foundation

/// Only the native app touches PowerBox-selected URLs. Helpers work entirely
/// inside this app's container, so no dynamic file grant has to cross a process.
struct SandboxJob {
    let root: URL
    let inputs: [URL]
    let work: URL
    let original: URL?

    static func stage(inputs: [URL] = [], verifying original: URL? = nil) throws -> SandboxJob {
        let fm = FileManager.default
        let root = fm.temporaryDirectory.appendingPathComponent("AbleWarp-\(UUID().uuidString)", isDirectory: true)
        try fm.createDirectory(at: root, withIntermediateDirectories: true)
        do {
            var staged: [URL] = []
            for (index, input) in inputs.enumerated() {
                try Task.checkCancellation()
                let folder = root.appendingPathComponent("input-\(index)", isDirectory: true)
                try fm.createDirectory(at: folder, withIntermediateDirectories: true)
                let copy = folder.appendingPathComponent(input.lastPathComponent)
                try fm.copyItem(at: input, to: copy)
                staged.append(copy)
            }
            let work = root.appendingPathComponent("output", isDirectory: true)
            if let original {
                try fm.copyItem(at: original, to: work)
            } else {
                try fm.createDirectory(at: work, withIntermediateDirectories: true)
            }
            try Task.checkCancellation()
            return SandboxJob(root: root, inputs: staged, work: work, original: original)
        } catch {
            try? fm.removeItem(at: root)
            throw error
        }
    }

    /// Publish a whole folder only after copying succeeds. moveItem refuses to
    /// replace an existing folder, including one created during this operation.
    func export(_ prepared: URL, to parent: URL) throws -> URL {
        let fm = FileManager.default
        let partial = parent.appendingPathComponent(".AbleWarp-\(UUID().uuidString)")
        do {
            try fm.copyItem(at: prepared, to: partial)
            try Task.checkCancellation()
            let base = prepared.lastPathComponent
            var destination = parent.appendingPathComponent(base)
            var index = 2
            while fm.fileExists(atPath: destination.path) {
                destination = parent.appendingPathComponent("\(base) (\(index))")
                index += 1
            }
            try fm.moveItem(at: partial, to: destination)
            return destination
        } catch {
            try? fm.removeItem(at: partial)
            throw error
        }
    }

    func exportVerificationCSV(from work: URL, to original: URL) throws {
        let sourceCSV = work.appendingPathComponent("Warp timing review.csv")
        guard FileManager.default.fileExists(atPath: sourceCSV.path) else { return }
        let destinationCSV = original.appendingPathComponent("Warp timing review.csv")
        let fm = FileManager.default
        let staging = original.appendingPathComponent(".Warp timing review-\(UUID().uuidString).csv.tmp")
        do {
            try fm.copyItem(at: sourceCSV, to: staging)
            if fm.fileExists(atPath: destinationCSV.path) {
                _ = try fm.replaceItemAt(destinationCSV, withItemAt: staging)
            } else {
                try fm.moveItem(at: staging, to: destinationCSV)
            }
        } catch {
            try? fm.removeItem(at: staging)
            throw error
        }
    }

    func clean() { try? FileManager.default.removeItem(at: root) }

    static func remap(_ event: [String: Any], from: URL, to: URL) -> [String: Any] {
        // Python exceptions often quote a path in the middle of a message.
        // Match complete path roots, preserving similarly named neighbours.
        let pattern = "(?<![\\p{L}\\p{N}_/.-])" + NSRegularExpression.escapedPattern(for: from.path)
            + "(?=/|$|[\\s'\"\\)\\]\\}:,;])"
        let paths = try! NSRegularExpression(pattern: pattern)
        let replacement = NSRegularExpression.escapedTemplate(for: to.path)
        func map(_ value: Any) -> Any {
            if let text = value as? String {
                return paths.stringByReplacingMatches(in: text, range: NSRange(text.startIndex..., in: text), withTemplate: replacement)
            }
            if let rows = value as? [Any] { return rows.map(map) }
            if let dictionary = value as? [String: Any] { return dictionary.mapValues(map) }
            return value
        }
        return map(event) as! [String: Any]
    }
}
