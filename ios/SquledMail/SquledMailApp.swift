import SwiftUI
import LocalAuthentication

@MainActor
final class AppModel: ObservableObject {
    @Published var email: String = UserDefaults.standard.string(forKey: "email") ?? ""
    @Published var name: String = UserDefaults.standard.string(forKey: "name") ?? ""
    @Published var loggedIn: Bool = API.shared.token != nil
    @Published var counts: [String: Int] = [:]
    @Published var locked: Bool = false
    @AppStorage("faceid") var faceID: Bool = false

    init() {
        API.shared.onUnauthorized = { [weak self] in self?.signOut(local: true) }
        locked = loggedIn && faceID
    }

    func didLogin(_ r: LoginResponse) {
        API.shared.token = r.token
        Keychain.set("token", r.token)
        email = r.email
        name = r.name
        UserDefaults.standard.set(r.email, forKey: "email")
        UserDefaults.standard.set(r.name, forKey: "name")
        UserDefaults.standard.set(r.isAdmin, forKey: "isAdmin")
        loggedIn = true
        Task { await refreshCounts() }
    }

    func refreshCounts() async {
        if let me = try? await API.shared.me() {
            counts = me.counts ?? [:]
            name = me.name
        }
    }

    func signOut(local: Bool = false) {
        if !local { Task { await API.shared.logout() } }
        API.shared.token = nil
        Keychain.set("token", nil)
        loggedIn = false
        locked = false
        counts = [:]
    }

    func unlock() {
        let ctx = LAContext()
        var err: NSError?
        guard ctx.canEvaluatePolicy(.deviceOwnerAuthentication, error: &err) else { locked = false; return }
        ctx.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: "Открыть почту Squled") { ok, _ in
            Task { @MainActor in if ok { self.locked = false } }
        }
    }
}

@main
struct SquledMailApp: App {
    @StateObject private var app = AppModel()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            ZStack {
                Theme.bg.ignoresSafeArea()
                if !app.loggedIn {
                    LoginView().transition(.opacity)
                } else {
                    RootView().transition(.opacity)
                }
                if app.locked {
                    LockView().transition(.opacity).zIndex(10)
                }
            }
            .animation(.easeInOut(duration: 0.25), value: app.loggedIn)
            .animation(.easeInOut(duration: 0.2), value: app.locked)
            .environmentObject(app)
            .preferredColorScheme(.dark)
            .tint(Theme.blue2)
            .onChange(of: phase) { _, p in
                if p == .background, app.loggedIn, app.faceID { app.locked = true }
            }
        }
    }
}

struct LockView: View {
    @EnvironmentObject var app: AppModel
    var body: some View {
        ZStack {
            Theme.bg.ignoresSafeArea()
            VStack(spacing: 22) {
                LogoMark(size: 72)
                Text("Squled Mail").font(.system(size: 22, weight: .bold)).foregroundStyle(Theme.text)
                Button { app.unlock() } label: {
                    Label("Разблокировать", systemImage: "faceid")
                }
                .buttonStyle(PrimaryButtonStyle())
                .frame(width: 240)
            }
        }
        .onAppear { app.unlock() }
    }
}
