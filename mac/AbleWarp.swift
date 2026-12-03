import SwiftUI
import AppKit
import UniformTypeIdentifiers

// Breakbeat's current Midnight palette and principal highlight.
private let accent = Color(.sRGB, red: 43 / 255, green: 60 / 255, blue: 240 / 255)
private let accentText = Color(.sRGB, red: 151 / 255, green: 160 / 255, blue: 247 / 255)
private let canvas = Color.black
private let panel = Color(.sRGB, red: 15 / 255, green: 15 / 255, blue: 15 / 255)
private let raised = Color(.sRGB, red: 10 / 255, green: 10 / 255, blue: 10 / 255)
private let line = Color(.sRGB, red: 28 / 255, green: 28 / 255, blue: 28 / 255)
private let muted = Color(.sRGB, red: 153 / 255, green: 153 / 255, blue: 153 / 255)

struct TrackItem: Identifiable {
    let id = UUID()
    let url: URL
    var status = "Queued"
    var bpm: Double?
    var flags: [String] = []
    var setURL: URL?
    var sidecar = ""
}

@MainActor final class WarpModel: ObservableObject {
    static weak var active: WarpModel?
    @Published var tracks: [TrackItem] = []
    @Published var destination: URL?
    @Published var output: URL?
    @Published var busy = false
    @Published var status = "Ready when you are."
    @Published var error: String?
    @Published var progress = 0.0
    @Published var verified = 0
    @Published var page = "prepare"
    @Published var finished = false
    private var process: Process?
    private var cancelled = false
    private var diagnosticURL: URL?
    private var inputScopes: [URL] = []
    private var destinationScope: URL?
    private var outputScope: URL?
    private var destinationAuthorized = false
    private var stagingTask: Task<SandboxJob, Error>?
    private var exportTask: Task<URL, Error>?
    private var sandboxed: Bool { Bundle.main.object(forInfoDictionaryKey: "AbleWarpSandboxedEngine") as? Bool == true }
    private let formats: Set<String> = ["wav", "aif", "aiff", "flac", "mp3", "m4a"]
    init() { Self.active = self }
    var resource: URL { Bundle.main.resourceURL! }
    var canPrepare: Bool { !tracks.isEmpty && !busy && !finished }

    func add(_ urls: [URL]) {
        guard !busy else { return }
        if finished { clear() }
        var added: [URL] = []
        for url in urls {
            if url.startAccessingSecurityScopedResource() { inputScopes.append(url) }
            var directory: ObjCBool = false
            guard FileManager.default.fileExists(atPath: url.path, isDirectory: &directory) else { continue }
            if directory.boolValue {
                added += ((try? FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: [.isRegularFileKey], options: [.skipsHiddenFiles])) ?? [])
                    .filter { formats.contains($0.pathExtension.lowercased()) && ((try? $0.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) ?? false) }
            } else if formats.contains(url.pathExtension.lowercased()) {
                added.append(url)
            }
        }
        if added.isEmpty {
            error = "Choose WAV, AIFF, FLAC, MP3 or M4A files. Folders include audio directly inside them."
            return
        }
        if destination == nil, let first = urls.first {
            destination = first.deletingLastPathComponent()
        }
        for url in added.sorted(by: { $0.lastPathComponent.localizedStandardCompare($1.lastPathComponent) == .orderedAscending }) {
            let resolved = url.resolvingSymlinksInPath()
            if !tracks.contains(where: { $0.url.resolvingSymlinksInPath() == resolved }) {
                tracks.append(TrackItem(url: url))
            }
        }
        page = "prepare"
        error = nil
        status = "\(tracks.count) \(tracks.count == 1 ? "track" : "tracks") ready to prepare."
    }

    func chooseAudio() {
        let dialog = NSOpenPanel()
        dialog.title = "Choose audio or a folder"
        dialog.canChooseFiles = true
        dialog.canChooseDirectories = true
        dialog.allowsMultipleSelection = true
        if dialog.runModal() == .OK { add(dialog.urls) }
    }

    @discardableResult func chooseDestination() -> Bool {
        let dialog = NSOpenPanel()
        dialog.title = "Choose save location"
        dialog.canChooseFiles = false
        dialog.canChooseDirectories = true
        dialog.canCreateDirectories = true
        dialog.prompt = "Choose location"
        dialog.directoryURL = destination
        guard dialog.runModal() == .OK, let url = dialog.url else { return false }
        destinationScope?.stopAccessingSecurityScopedResource()
        destinationScope = url.startAccessingSecurityScopedResource() ? url : nil
        destination = url
        destinationAuthorized = true
        return true
    }

    func clear() {
        guard !busy else { return }
        inputScopes.forEach { $0.stopAccessingSecurityScopedResource() }
        inputScopes = []
        outputScope?.stopAccessingSecurityScopedResource(); outputScope = nil
        tracks = []; output = nil; finished = false; error = nil
        verified = 0; progress = 0; status = "Ready when you are."
    }

    func prepare() {
        guard canPrepare else { return }
        if sandboxed && !destinationAuthorized && !chooseDestination() { return }
        guard let destination else { return }
        error = nil; progress = 0; output = nil; cancelled = false
        for index in tracks.indices { tracks[index].status = "Queued" }
        if sandboxed {
            stage(inputs: tracks.map(\.url)) { job in
                self.start(["prepare"] + job.inputs.map(\.path) + ["--destination", job.work.path], job: job, destination: destination)
            }
        } else {
            start(["prepare"] + tracks.map(\.url.path) + ["--destination", destination.path])
        }
    }

    func checkOutput(choose: Bool = false) {
        guard !busy else { return }
        if choose || output == nil {
            let dialog = NSOpenPanel()
            dialog.title = "Choose an Able Warp output folder"
            dialog.canChooseFiles = false
            dialog.canChooseDirectories = true
            dialog.prompt = "Check folder"
            guard dialog.runModal() == .OK else { return }
            outputScope?.stopAccessingSecurityScopedResource()
            output = dialog.url
            outputScope = output.flatMap { $0.startAccessingSecurityScopedResource() ? $0 : nil }
        }
        guard let output else { return }
        error = nil; cancelled = false
        if sandboxed {
            stage(verifying: output) { job in self.start(["verify", job.work.path], job: job) }
        } else {
            start(["verify", output.path])
        }
    }

    func cancel() {
        cancelled = true
        stagingTask?.cancel()
        exportTask?.cancel()
        if process?.isRunning == true { process?.terminate() }
        status = "Stopping…"
    }

    private func stage(inputs: [URL] = [], verifying: URL? = nil, ready: @escaping (SandboxJob) -> Void) {
        busy = true
        status = verifying == nil ? "Copying audio for preparation…" : "Checking your saved project…"
        let worker = Task.detached(priority: .userInitiated) { try SandboxJob.stage(inputs: inputs, verifying: verifying) }
        stagingTask = worker
        Task {
            do {
                let job = try await worker.value
                stagingTask = nil
                if cancelled { job.clean(); busy = false; status = "Stopped. Your original audio is safe."; return }
                ready(job)
            } catch {
                busy = false; stagingTask = nil
                if cancelled { status = "Stopped. Your original audio is safe." }
                else { self.error = "Could not copy the selected audio. Choose the files again and check free disk space. \(error.localizedDescription)" }
            }
        }
    }

    private func start(_ arguments: [String], job: SandboxJob? = nil, destination: URL? = nil) {
        let engineRoot = sandboxed ? Bundle.main.bundleURL.appendingPathComponent("Contents/Helpers/AudioEngine.app/Contents/MacOS") : resource.appendingPathComponent("Engine")
        let engine = engineRoot.appendingPathComponent("ablewarp-engine")
        guard FileManager.default.isExecutableFile(atPath: engine.path) else {
            error = "The audio engine is missing. Reinstall Able Warp."
            busy = false; job?.clean()
            return
        }
        let task = Process()
        task.executableURL = engine
        task.arguments = arguments
        var environment = ProcessInfo.processInfo.environment
        environment["PATH"] = engineRoot.appendingPathComponent("_internal/bin").path + ":/usr/bin:/bin"
        environment["PYTHONPATH"] = nil
        environment["PYTHONHOME"] = nil
        environment["OMP_NUM_THREADS"] = "6"
        task.environment = environment
        let pipe = Pipe()
        task.standardOutput = pipe
        let logDir = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("com.vrcg.ablewarp")
        try? FileManager.default.createDirectory(at: logDir, withIntermediateDirectories: true)
        let log = logDir.appendingPathComponent("engine.log")
        FileManager.default.createFile(atPath: log.path, contents: nil)
        guard let logHandle = try? FileHandle(forWritingTo: log) else {
            error = "Could not create a local diagnostic log. Check available disk space."
            busy = false; job?.clean()
            return
        }
        task.standardError = logHandle
        diagnosticURL = log
        do { try task.run() } catch {
            self.error = "Could not start the audio engine: \(error.localizedDescription)"
            try? logHandle.close()
            busy = false; job?.clean()
            return
        }
        busy = true; process = task; status = "Starting the local beat detector…"
        Task {
            var retainForRecovery = false
            do {
                for try await line in pipe.fileHandleForReading.bytes.lines {
                    guard let data = line.data(using: .utf8),
                          let event = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { continue }
                    if cancelled { continue }
                    if let job, event["type"] as? String == "complete",
                       let path = event["output"] as? String, let destination {
                        status = "Saving prepared projects…"
                        do {
                            let source = URL(fileURLWithPath: path)
                            let worker = Task.detached(priority: .userInitiated) { try job.export(source, to: destination) }
                            exportTask = worker
                            let saved = try await worker.value
                            exportTask = nil
                            if !cancelled {
                                receive(SandboxJob.remap(event, from: source, to: saved))
                            }
                        } catch is CancellationError {
                            exportTask = nil
                        } catch {
                            exportTask = nil
                            if !cancelled {
                                // Keep the complete private copy available for recovery.
                                retainForRecovery = true
                                receive(event)
                                self.error = "Could not save to the chosen location. Your prepared projects are safe in the folder shown by Show prepared folder. \(error.localizedDescription)"
                            }
                        }
                    } else if let job, let original = job.original, event["type"] as? String == "verified" {
                        do {
                            try job.exportVerificationCSV(from: job.work, to: original)
                        } catch {
                            self.error = "Verified warp settings, but could not update Warp timing review.csv: \(error.localizedDescription)"
                        }
                        receive(SandboxJob.remap(event, from: job.work, to: original))
                    } else if let job {
                        let visibleTarget = job.original ?? destination ?? job.work
                        receive(SandboxJob.remap(event, from: job.work, to: visibleTarget))
                    } else {
                        receive(event)
                    }
                }
            } catch { if !cancelled { self.error = error.localizedDescription } }
            if !retainForRecovery { job?.clean() }
            task.waitUntilExit()
            try? logHandle.close()
            busy = false; process = nil
            if cancelled {
                status = "Stopped. Your original audio is safe."
                for index in tracks.indices where tracks[index].status == "Analyzing" { tracks[index].status = "Queued" }
            } else if task.terminationStatus != 0 && self.error == nil {
                self.error = "The engine stopped before finishing. You can open the diagnostic log from About & credits."
                status = "Preparation needs attention."
            }
        }
    }

    private func receive(_ event: [String: Any]) {
        switch event["type"] as? String {
        case "starting":
            status = "Preparing \(event["total"] as? Int ?? tracks.count) tracks on your Mac…"
        case "analyzing":
            let name = event["name"] as? String ?? ""
            status = "Finding the beat in \(name)…"
            progress = Double(event["index"] as? Int ?? 0) / Double(max(1, event["total"] as? Int ?? tracks.count))
            if let index = tracks.firstIndex(where: { $0.url.lastPathComponent == name && $0.status == "Queued" }) {
                tracks[index].status = "Analyzing"
            }
        case "track_ready", "track_failed":
            let name = event["name"] as? String ?? ""
            if let index = tracks.firstIndex(where: { $0.url.lastPathComponent == name && $0.status == "Analyzing" }) {
                tracks[index].status = event["type"] as? String == "track_failed" ? "Needs attention" : "Mapped"
                tracks[index].bpm = event["bpm"] as? Double
                tracks[index].flags = event["flags"] as? [String] ?? [event["message"] as? String ?? ""]
            }
        case "complete", "verified":
            guard let path = event["output"] as? String else { return }
            output = URL(fileURLWithPath: path)
            let results = event["tracks"] as? [[String: Any]] ?? []
            tracks = results.map { row in
                var track = TrackItem(url: URL(fileURLWithPath: row["audio_path"] as? String ?? ""))
                track.status = "Ready"
                track.bpm = row["bpm"] as? Double
                track.flags = row["flags"] as? [String] ?? []
                track.setURL = URL(fileURLWithPath: row["set_path"] as? String ?? "")
                track.sidecar = row["sidecar_status"] as? String ?? "Analysis pending"
                return track
            }
            let failures = event["failures"] as? [[String: Any]] ?? []
            for row in failures {
                var track = TrackItem(url: URL(fileURLWithPath: row["track"] as? String ?? "Unknown track"))
                track.status = "Needs attention"
                track.flags = [row["error"] as? String ?? "Could not prepare this track."]
                tracks.append(track)
            }
            verified = event["verified"] as? Int ?? 0
            finished = true; progress = 1
            let count = results.count
            status = "\(count) \(count == 1 ? "track is" : "tracks are") ready for Ableton\(failures.isEmpty ? "." : "; \(failures.count) need attention.")"
        case "error":
            error = event["message"] as? String ?? "Preparation could not finish."
            status = "Preparation needs attention."
        default: break
        }
    }

    func openSet(_ url: URL) {
        NSWorkspace.shared.open(url)
    }
    func openBatch() {
        if let output { openSet(output.appendingPathComponent("Warped Tracks - Batch ASD.als")) }
    }
    func revealOutput() {
        if let output { NSWorkspace.shared.selectFile(nil, inFileViewerRootedAtPath: output.path) }
    }
    func openLog() {
        let fallback = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("com.vrcg.ablewarp/engine.log")
        let target = diagnosticURL ?? (FileManager.default.fileExists(atPath: fallback.path) ? fallback : nil)
        if let target { NSWorkspace.shared.open(target) }
    }
    func displayPath(_ url: URL?) -> String {
        guard let path = url?.path else { return "Choose audio to set the destination" }
        let userHome = "/Users/\(NSUserName())"
        if path == userHome { return "~" }
        if path.hasPrefix(userHome + "/") { return "~" + path.dropFirst(userHome.count) }
        return path
    }
}

struct ContentView: View {
    @StateObject private var model = WarpModel()
    @State private var targeted = false
    @State private var showSwitchSet = false
    @State private var pendingSet: URL?
    var body: some View {
        HStack(spacing: 0) {
            sidebar.frame(width: 220)
            Rectangle().fill(line).frame(width: 1)
            VStack(alignment: .leading, spacing: 0) {
                HStack {
                    Spacer()
                    Text("Version 1.0").font(.system(size: 10, weight: .medium, design: .monospaced)).foregroundStyle(muted)
                }.padding(.bottom, 26)
                ScrollView {
                    VStack(alignment: .leading, spacing: 24) {
                        if model.page == "prepare" { workspace }
                        else if model.page == "guide" { guide }
                        else if model.page == "reuse" { reuse }
                        else { credits }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(.bottom, 24)
                }
                .scrollIndicators(.hidden)
                if let error = model.error {
                    HStack(alignment: .top, spacing: 10) {
                        Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange)
                        Text(error).font(.system(size: 12)).textSelection(.enabled)
                        Spacer(minLength: 0)
                        Button { model.error = nil } label: { Image(systemName: "xmark") }.buttonStyle(.plain)
                    }.padding(14).background(Color.orange.opacity(0.1), in: RoundedRectangle(cornerRadius: 10)).padding(.vertical, 8)
                }
                if model.page == "prepare" { footer }
            }.padding(30).frame(maxWidth: .infinity, maxHeight: .infinity).background(canvas)
        }
        .frame(minWidth: 900, minHeight: 700)
        .preferredColorScheme(.dark)
        .tint(accent)
        .onOpenURL { model.add([$0]) }
        .confirmationDialog("Open a different Ableton Set?", isPresented: $showSwitchSet, titleVisibility: .visible) {
            Button("Open Live Set") { if let pendingSet { model.openSet(pendingSet) } }
        } message: {
            Text("Save your current work in Ableton first. Live will handle any unsaved-changes prompt.")
        }
    }

    private var sidebar: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 12) {
                WaveMark()
                Text("able warp").font(.system(size: 23, weight: .semibold)).tracking(-0.9)
            }.padding(.top, 36).padding(.bottom, 32)
            nav("prepare", "Your tracks", "waveform")
            nav("guide", "How it works", "play.rectangle")
            nav("reuse", "Reuse in any Set", "arrow.triangle.2.circlepath")
            nav("credits", "About & credits", "heart")
            Spacer()
            VStack(alignment: .leading, spacing: 5) {
                Text("Made by").font(.system(size: 10)).foregroundStyle(muted)
                Link("Performance Percussion", destination: URL(string: "https://performancepercussion.com/")!)
                    .font(.system(size: 11, weight: .medium)).foregroundStyle(accentText)
                    .help("performancepercussion.com")
            }.padding(.bottom, 28)
        }.padding(.horizontal, 23).frame(maxHeight: .infinity).background(raised)
    }
    private func nav(_ page: String, _ title: String, _ icon: String) -> some View {
        Button { model.page = page } label: {
            HStack(spacing: 11) {
                Image(systemName: icon).frame(width: 18)
                Text(title).font(.system(size: 12, weight: model.page == page ? .semibold : .regular))
                Spacer()
            }.foregroundStyle(model.page == page ? accentText : muted).padding(.horizontal, 12).padding(.vertical, 13)
                .background(model.page == page ? accent.opacity(0.08) : .clear, in: RoundedRectangle(cornerRadius: 8))
        }.buttonStyle(.plain).padding(.horizontal, -12).padding(.bottom, 4)
    }
    private func title(_ heading: String, _ subtitle: String) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(heading).font(.system(size: 36, weight: .semibold)).tracking(-1.4)
            Text(subtitle).font(.system(size: 13)).foregroundStyle(muted).lineSpacing(5).fixedSize(horizontal: false, vertical: true)
        }
    }
    private var workspace: some View {
        Group {
            title(model.finished ? "Prepared tracks" : "Warp",
                  model.finished ? "Open a project in Ableton Live to review its timing." : "Turn audio into warped Ableton Live projects.\nDrop in your audio, then click Prepare tracks.")
            if model.tracks.isEmpty { dropZone }
            else {
                VStack(alignment: .leading, spacing: 0) {
                    HStack {
                        Text("\(model.tracks.count) \(model.tracks.count == 1 ? "TRACK" : "TRACKS")").font(.system(size: 10, weight: .semibold, design: .monospaced)).tracking(1.4).foregroundStyle(muted)
                        Spacer()
                        if !model.busy {
                            if !model.finished { Button("Add audio…") { model.chooseAudio() }.buttonStyle(.plain).foregroundStyle(accentText) }
                            Button(model.finished ? "Start another batch" : "Clear") { model.clear() }.buttonStyle(.plain).foregroundStyle(muted).padding(.leading, 12)
                        }
                    }.padding(.bottom, 12)
                    VStack(spacing: 1) {
                        ForEach(model.tracks) { track in trackRow(track) }
                    }.clipShape(RoundedRectangle(cornerRadius: 12))
                }
            }
            if model.finished {
                HStack(alignment: .top, spacing: 12) {
                    Image(systemName: "arrow.triangle.2.circlepath").foregroundStyle(accentText).padding(.top, 2)
                    VStack(alignment: .leading, spacing: 7) {
                        Text(model.verified == model.tracks.filter { $0.setURL != nil }.count ? "Reusable defaults verified" : "Want to drag these into other Sets?")
                            .font(.system(size: 13, weight: .semibold))
                        Text(model.verified > 0 ? "\(model.verified) files have saved warp markers. Keep each audio file and its .asd together." : "The projects are ready. One save step in Ableton makes their warp settings reusable anywhere.")
                            .font(.system(size: 12)).foregroundStyle(muted).lineSpacing(4)
                        Button("Save for future Sets →") { model.page = "reuse" }.buttonStyle(.plain).foregroundStyle(accentText).font(.system(size: 12, weight: .medium))
                    }
                }.padding(18).frame(maxWidth: .infinity, alignment: .leading).background(accent.opacity(0.055), in: RoundedRectangle(cornerRadius: 12))
            } else {
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: "info.circle").foregroundStyle(muted)
                    Text("Best with rhythmic tracks in 4/4. The app estimates timing; a quick listen in Live is part of the process.")
                        .font(.system(size: 11)).foregroundStyle(muted).lineSpacing(4)
                }
            }
        }
    }
    private var dropZone: some View {
        VStack(spacing: 17) {
            Image(systemName: "arrow.down.doc").font(.system(size: 27, weight: .light)).foregroundStyle(accentText)
            VStack(spacing: 6) {
                Text("Drop audio or a folder here").font(.system(size: 17, weight: .medium))
                Text("WAV, AIFF, FLAC, MP3, M4A").font(.system(size: 10, design: .monospaced)).tracking(1.0).foregroundStyle(muted)
            }
            Button("Choose audio…") { model.chooseAudio() }.buttonStyle(PrimaryButton())
        }.frame(maxWidth: .infinity).padding(.vertical, 37)
            .background(targeted ? accent.opacity(0.09) : panel, in: RoundedRectangle(cornerRadius: 16))
            .overlay(RoundedRectangle(cornerRadius: 16).strokeBorder(accent.opacity(targeted ? 0.8 : 0.24), style: StrokeStyle(lineWidth: 1, dash: [6, 6])))
            .onDrop(of: [.fileURL], isTargeted: $targeted) { providers in
                guard !model.busy else { return false }
                for provider in providers {
                    _ = provider.loadObject(ofClass: URL.self) { url, _ in
                        if let url { Task { @MainActor in model.add([url]) } }
                    }
                }
                return true
            }

    }
    private func trackRow(_ track: TrackItem) -> some View {
        HStack(alignment: .top, spacing: 13) {
            ZStack {
                RoundedRectangle(cornerRadius: 8).fill(accent.opacity(0.08)).frame(width: 38, height: 42)
                if track.status == "Analyzing" { ProgressView().controlSize(.small) }
                else { Image(systemName: track.status == "Needs attention" ? "exclamationmark" : "waveform").foregroundStyle(track.status == "Needs attention" ? .orange : accentText) }
            }
            VStack(alignment: .leading, spacing: 5) {
                Text(track.url.deletingPathExtension().lastPathComponent).font(.system(size: 13, weight: .medium)).lineLimit(2).textSelection(.enabled)
                Text(track.setURL == nil ? track.status : (track.sidecar == "Verified" ? "Project ready · reusable defaults saved" : (track.sidecar == "Analysis pending" ? "Project ready · defaults not saved yet" : "Project ready · saved defaults need attention")))
                    .font(.system(size: 10)).foregroundStyle(muted)
                if !track.flags.isEmpty {
                    Text(track.flags.map(friendlyFlag).joined(separator: " · ")).font(.system(size: 10)).foregroundStyle(.orange).lineSpacing(3).fixedSize(horizontal: false, vertical: true)
                }
            }
            Spacer(minLength: 8)
            if let bpm = track.bpm {
                VStack(alignment: .trailing, spacing: 2) {
                    Text(bpm.formatted(.number.precision(.fractionLength(2)))).font(.system(size: 18, weight: .medium, design: .monospaced))
                    Text("BPM").font(.system(size: 9, design: .monospaced)).foregroundStyle(muted)
                }
            }
            if let url = track.setURL {
                Button { pendingSet = url; showSwitchSet = true } label: { Image(systemName: "arrow.up.right").padding(9) }
                    .buttonStyle(.plain).foregroundStyle(accentText).help("Open this project in Ableton Live")
            }
        }.padding(15).background(panel)
    }
    private func friendlyFlag(_ flag: String) -> String {
        switch flag {
        case "ambiguous bar phase": return "Check the first downbeat"
        case "tempo or phase varies": return "Tempo varies — check transitions"
        case "sections disagree with the steady grid": return "Check timing across sections"
        case "some beats miss grid": return "Some beats need a closer listen"
        case "weak transient confirmation": return "Soft attacks — check against the click"
        case "local timing adjustment exceeds 5%": return "Listen for stretching artifacts"
        default: return flag
        }
    }
    private var footer: some View {
        VStack(alignment: .leading, spacing: 16) {
            Rectangle().fill(line).frame(height: 1)
            if !model.finished {
                HStack {
                    Image(systemName: "folder").foregroundStyle(muted)
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Save to").font(.system(size: 11, weight: .medium)).foregroundStyle(muted)
                        Text(model.displayPath(model.destination))
                            .font(.system(size: 11)).lineLimit(1).truncationMode(.middle).help(model.destination?.path ?? "")
                    }
                    Spacer()
                    Button("Choose location…") { model.chooseDestination() }.disabled(model.busy).buttonStyle(.plain).foregroundStyle(accentText).font(.system(size: 11))
                }
            }
            HStack {
                VStack(alignment: .leading, spacing: 5) {
                    Text(model.status).font(.system(size: 11)).foregroundStyle(muted)
                    if model.busy { ProgressView(value: model.progress).frame(width: 220).tint(accent) }
                }
                Spacer()
                if model.busy { Button("Stop") { model.cancel() }.buttonStyle(.plain).foregroundStyle(muted).padding(.trailing, 8) }
                else if model.finished {
                    Button("Show prepared folder") { model.revealOutput() }.buttonStyle(PrimaryButton())
                } else {
                    Button { model.prepare() } label: { Label("Prepare tracks", systemImage: "arrow.right") }
                        .buttonStyle(PrimaryButton()).disabled(!model.canPrepare)
                }
            }
        }.padding(.top, 6)
    }
    private var guide: some View {
        VStack(alignment: .leading, spacing: 24) {
            title("How it works", "Able Warp prepares your recording for Ableton Live. Your source audio stays intact; Live does the stretching during playback.")
            step("01", "Drop in your audio", "Choose a song, several recordings, or a folder. Choose where to save the prepared projects. Able Warp creates a new folder there and keeps your original audio intact.")
            step("02", "Prepare your projects", "Beat This! estimates beats and downbeats. Able Warp builds a timing map and one Live Set per track, with the detected tempo already set.")
            step("03", "Open it. Listen. Play.", "Save your current Ableton work, then open the song’s Set. Turn on the metronome and listen at the beginning, middle, and end. The empty opening bar gives you a click before the track.")
            step("04", "Make it yours", "Change the Set tempo to practice or perform. Review any warnings and adjust markers in Live when the musical phrasing calls for it.")
            note("WHAT YOU NEED", "An Apple Silicon Mac running macOS 15 or later, and compatible Ableton Live. Projects use a Live 12.4 template and Complex warping. Use a Live version and edition that can open those projects. No plug-ins, AbleSet, AI subscription, or Python install is needed.")
            note("SUPPORTED AUDIO", "This is a full-track, 4/4 preparation tool. It does not compose music, separate stems, make MIDI, or guarantee perfect timing for every recording. Short loops, unusual meters, ambient audio, and rubato performances may need manual preparation.")
        }
    }
    private var reuse: some View {
        VStack(alignment: .leading, spacing: 24) {
            title("Reuse warp settings", "Your generated projects already contain their warp maps. Save the clip defaults in Ableton to restore those maps when importing the audio elsewhere.")
            step("01", "Open the batch Set", "Save your current Ableton work. Open “Warped Tracks - Batch ASD.als” from the prepared folder. This Set is for saving defaults; audition each song in its own project.")
            if model.output != nil {
                Button("Open batch Set…") {
                    pendingSet = model.output?.appendingPathComponent("Warped Tracks - Batch ASD.als")
                    showSwitchSet = true
                }.buttonStyle(PrimaryButton())
            }
            step("02", "Save Default Clip", "Wait until the waveforms finish analyzing. Click in the Arrangement and select the prepared clips with ⌘A. In Clip View, click the Save Default Clip icon in the header. If analysis is still running, wait and try again.")
            step("03", "Check the saved settings", "Return here and check the prepared folder. Able Warp compares the saved .asd markers with the intended map. A waveform-analysis file alone is not enough.")
            HStack {
                Button("Check saved warp settings") { model.checkOutput() }.buttonStyle(PrimaryButton()).disabled(model.busy)
                Button("Choose a prepared folder…") { model.checkOutput(choose: true) }.buttonStyle(.plain).foregroundStyle(accentText).disabled(model.busy)
            }
            if model.finished {
                Text("\(model.verified) of \(model.tracks.filter { $0.setURL != nil }.count) reusable defaults verified.")
                    .font(.system(size: 13, weight: .medium)).foregroundStyle(accentText)
                Button("View track results →") { model.page = "prepare" }.buttonStyle(.plain).foregroundStyle(accentText)
            }
            step("04", "Keep the pair together", "Import the copied audio from the prepared folder. Move each audio file with its matching .asd file. A warped clip normally follows the destination Set’s tempo; it does not automatically change that Set’s BPM. Existing clips in older Sets are not updated.")
            Link("Read Ableton’s guide to analysis files ↗", destination: URL(string: "https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#analysis-files-asd")!)
                .font(.system(size: 12)).foregroundStyle(accentText)
        }
    }
    private var credits: some View {
        VStack(alignment: .leading, spacing: 24) {
            title("About Able Warp", "Made by Performance Percussion. Free, open source, and made to share.")
            note("AI ASSISTED PREPARATION", "Beat This! is a machine-learning model that estimates timing. Able Warp writes a Live project around your audio; it does not generate a song. Your musical decisions and final listening check matter.")
            note("PRIVATE BY DEFAULT", "The audio engine and model are included. Audio analysis runs locally. There is no account, telemetry, upload, or subscription. External documentation links open only when you click them.")
            note("BUILT WITH", "Beat This! by Francesco Foscarin, Jan Schlüter and Gerhard Widmer at JKU; PyTorch; NumPy; FFmpeg; Python; PyInstaller; and Apple SwiftUI. Full third-party notices and the matching FFmpeg source are included in the download.")
            Link("Source code & feedback ↗", destination: URL(string: "https://github.com/vro3/abletonwarp-public")!).foregroundStyle(accentText)
            Button("Open third-party notices") { NSWorkspace.shared.open(model.resource.appendingPathComponent("Notices/THIRD-PARTY-NOTICES.txt")) }.buttonStyle(.plain).foregroundStyle(accentText)
            Button("Open diagnostic log") { model.openLog() }.buttonStyle(.plain).foregroundStyle(muted)
            Text("Independent software. Not affiliated with or endorsed by Ableton.\nAudition prepared audio before performance.")
                .font(.system(size: 11)).foregroundStyle(muted).lineSpacing(5)
        }
    }
    private func step(_ number: String, _ heading: String, _ text: String) -> some View {
        HStack(alignment: .top, spacing: 18) {
            Text(number).font(.system(size: 12, weight: .medium, design: .monospaced)).foregroundStyle(accentText).padding(.top, 3)
            VStack(alignment: .leading, spacing: 7) {
                Text(heading).font(.system(size: 17, weight: .semibold))
                Text(text).font(.system(size: 12)).foregroundStyle(muted).lineSpacing(5).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
    private func note(_ eyebrow: String, _ text: String) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(eyebrow).font(.system(size: 9, weight: .semibold, design: .monospaced)).tracking(1.3).foregroundStyle(accentText)
            Text(text).font(.system(size: 12)).foregroundStyle(muted).lineSpacing(5).fixedSize(horizontal: false, vertical: true)
        }.padding(18).frame(maxWidth: .infinity, alignment: .leading).background(panel, in: RoundedRectangle(cornerRadius: 12))
    }
}

struct PrimaryButton: ButtonStyle {
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.system(size: 12, weight: .semibold))
            .foregroundStyle(Color.white).padding(.horizontal, 18).padding(.vertical, 11)
            .background(accent.opacity(enabled ? (configuration.isPressed ? 0.75 : 1) : 0.28), in: RoundedRectangle(cornerRadius: 8))
            .opacity(enabled ? 1 : 0.6)
    }
}

@MainActor final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let model = WarpModel.active, model.busy else { return .terminateNow }
        let alert = NSAlert()
        alert.messageText = "Preparation is still running"
        alert.informativeText = "Keep preparing, or stop and quit. Your original audio is safe. An incomplete output folder may remain."
        alert.addButton(withTitle: "Keep preparing")
        alert.addButton(withTitle: "Stop and quit")
        if alert.runModal() == .alertFirstButtonReturn { return .terminateCancel }
        model.cancel()
        return .terminateNow
    }
}

@main struct AbleWarpApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    var body: some Scene {
        Window("Able Warp", id: "main") { ContentView() }
            .defaultSize(width: 1040, height: 790)
            .windowStyle(.hiddenTitleBar)
            .commands { CommandGroup(replacing: .newItem) {} }
    }
}
