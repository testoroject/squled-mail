import SwiftUI

struct SettingsView: View {
    @EnvironmentObject var app: AppModel
    @State private var confirmLogout = false
    @State private var copied = false

    var body: some View {
        List {
            Section {
                HStack(spacing: 14) {
                    Avatar(name: app.name, email: app.email, size: 56)
                    VStack(alignment: .leading, spacing: 4) {
                        Text(app.name.isEmpty ? app.email : app.name).font(.system(size: 18, weight: .semibold)).foregroundStyle(Theme.text)
                        Button {
                            UIPasteboard.general.string = app.email
                            Haptic.success()
                            withAnimation { copied = true }
                            DispatchQueue.main.asyncAfter(deadline: .now() + 1.4) { withAnimation { copied = false } }
                        } label: {
                            HStack(spacing: 5) {
                                Text(copied ? "Скопировано" : app.email).font(.system(size: 13, design: .monospaced))
                                Image(systemName: copied ? "checkmark" : "doc.on.doc").font(.system(size: 11))
                            }.foregroundStyle(copied ? Theme.blue2 : Theme.muted)
                        }.buttonStyle(.plain)
                    }
                }
                .padding(.vertical, 6)
                .listRowBackground(Theme.card)
            }
            Section("Безопасность") {
                Toggle(isOn: Binding(get: { app.faceID }, set: { app.faceID = $0; app.objectWillChange.send() })) {
                    Label("Вход по Face ID", systemImage: "faceid")
                }
                .tint(Theme.blue)
                .listRowBackground(Theme.card)
            }
            Section("Squled Studios") {
                Link(destination: URL(string: "https://squled.ru/portfolio")!) {
                    Label("Портфолио", systemImage: "square.grid.2x2")
                }.listRowBackground(Theme.card)
                Link(destination: URL(string: "https://squled.ru/privacy")!) {
                    Label("Политика конфиденциальности", systemImage: "lock.shield")
                }.listRowBackground(Theme.card)
                if UserDefaults.standard.bool(forKey: "isAdmin") {
                    Link(destination: URL(string: "https://squled.ru/admin")!) {
                        Label("Админка", systemImage: "person.2")
                    }.listRowBackground(Theme.card)
                }
            }
            Section {
                Button(role: .destructive) { confirmLogout = true } label: {
                    Label("Выйти", systemImage: "rectangle.portrait.and.arrow.right")
                }.listRowBackground(Theme.card)
            } footer: {
                Text("Squled Mail \(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0") · © 2026 Squled Studios")
                    .font(.system(size: 12)).foregroundStyle(Theme.muted)
                    .frame(maxWidth: .infinity).padding(.top, 14)
            }
        }
        .scrollContentBackground(.hidden)
        .background(Theme.bg)
        .navigationTitle("Профиль")
        .confirmationDialog("Выйти из почты?", isPresented: $confirmLogout, titleVisibility: .visible) {
            Button("Выйти", role: .destructive) { app.signOut() }
        }
    }
}
