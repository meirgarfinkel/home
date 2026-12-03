// SPDX-License-Identifier: AGPL-3.0-or-later
// Sending (the phone app design): whenever the app is open, and in the background when iOS allows (often charging,
// on Wi-Fi). Wi-Fi only unless mobile data is turned on. The core does the sending; this decides when.
import BackgroundTasks
import Foundation
import Network
import Photos

/// Wi-Fi, or another network that isn't paid by the amount used, unless mobile data is on.
func networkAllowed(satisfied: Bool, expensive: Bool, constrained: Bool, mobileData: Bool) -> Bool {
    satisfied && (mobileData || (!expensive && !constrained))
}

enum Sending {
    static let processing = "app.homepix.send"
    static let refresh = "app.homepix.refresh"
    private static let path = NWPathMonitor()
    private static var running = false
    private static var expired = false // (iOS took the background time back: don't start, stop)
    private static let lock = NSLock()

    static var on: Bool { UserDefaults.standard.bool(forKey: "sending") }
    static var mobileData: Bool { UserDefaults.standard.bool(forKey: "mobileData") }

    /// At launch, before the app finishes starting.
    static func register() {
        path.pathUpdateHandler = { p in // (Wi-Fi lost mid-run, with mobile data off: stop at once)
            if !allowed(p) { stop() }
        }
        path.start(queue: DispatchQueue(label: "homepix.network"))
        BGTaskScheduler.shared.register(forTaskWithIdentifier: processing, using: nil) { task in handle(task) }
        BGTaskScheduler.shared.register(forTaskWithIdentifier: refresh, using: nil) { task in handle(task) }
    }

    static func schedule() {
        guard on else { return BGTaskScheduler.shared.cancelAllTaskRequests() }
        let work = BGProcessingTaskRequest(identifier: processing)
        work.requiresNetworkConnectivity = true
        try? BGTaskScheduler.shared.submit(work)
        let soon = BGAppRefreshTaskRequest(identifier: refresh)
        soon.earliestBeginDate = Date(timeIntervalSinceNow: 60 * 60)
        try? BGTaskScheduler.shared.submit(soon)
    }

    private static func handle(_ task: BGTask) {
        schedule() // (the next one)
        lock.lock(); expired = false; lock.unlock()
        task.expirationHandler = { // (iOS wants its time back: a run going stops, one not started yet won't start)
            lock.lock(); expired = true; lock.unlock()
            stop()
        }
        DispatchQueue.global(qos: .utility).async { task.setTaskCompleted(success: run()) }
    }

    /// Send now (the app opened, or Send now was pressed), off the main thread.
    static func now() {
        DispatchQueue.global(qos: .utility).async { _ = run() }
    }

    static func stop() { try? CoreHolder.get().stopSending() }

    static var networkAllowed: Bool { allowed(path.currentPath) }

    private static func allowed(_ p: NWPath) -> Bool {
        HomePix.networkAllowed(satisfied: p.status == .satisfied, expensive: p.isExpensive, constrained: p.isConstrained, mobileData: mobileData)
    }

    private static var isExpired: Bool { lock.lock(); defer { lock.unlock() }; return expired }

    /// One run; true when it ended without a problem.
    @discardableResult
    static func run() -> Bool {
        lock.lock()
        if running { lock.unlock(); return true }
        running = true
        lock.unlock()
        defer { lock.lock(); running = false; lock.unlock() }

        let access = PHPhotoLibrary.authorizationStatus(for: .readWrite)
        guard on, access == .authorized || access == .limited, networkAllowed, let core = try? CoreHolder.get() else { return true }
        for i in 0..<30 { // (Tailscale coming up: up to a minute)
            if core.signIn() == "in" { break }
            if i == 29 || isExpired { return false }
            Thread.sleep(forTimeInterval: 2)
        }
        guard core.paired(), !isExpired else { return true }
        let list = libraryFiles()
        guard !isExpired, networkAllowed else { return true }
        let files = LibraryFiles(list)
        var problem = ""
        do { try core.send(listJson(list), files: files) } catch { problem = error.localizedDescription }
        let d = UserDefaults.standard
        d.set(core.status(), forKey: "lastStatus")
        d.set(problem, forKey: "problem")
        d.set(files.inICloud.count, forKey: "inICloud")
        return problem.isEmpty
    }
}
