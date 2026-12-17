import SwiftUI

struct ComposeRequest: Identifiable {
    let id = UUID()
    var to = ""
    var cc = ""
    var subject = ""
    var body = ""
    var greeting = "Здравствуйте!"
    var inReplyTo = ""
    var references = ""
    var draftId = ""
}

struct RootView: View {
    @EnvironmentObject var app: AppModel
    @State private var tab = 0
    @State private var compose: ComposeRequest?

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack { MailboxView(folder: .inbox, compose: $compose) }
                .tabItem { Label("Входящие", systemImage: "tray") }
                .badge(app.counts["inbox"] ?? 0)
                .tag(0)
            NavigationStack { MailboxView(folder: .sent, compose: $compose) }
                .tabItem { Label("Отправленные", systemImage: "paperplane") }
                .tag(1)
            NavigationStack { FoldersView(compose: $compose) }
                .tabItem { Label("Папки", systemImage: "folder") }
                .tag(2)
            NavigationStack { SettingsView() }
                .tabItem { Label("Профиль", systemImage: "person.crop.circle") }
                .tag(3)
        }
        .sheet(item: $compose) { req in
            ComposeView(request: req)
        }
        .task { await app.refreshCounts() }
    }
}

struct FoldersView: View {
    @EnvironmentObject var app: AppModel
    @Binding var compose: ComposeRequest?

    var body: some View {
        List {
            Section {
                ForEach(Folder.allCases) { f in
                    NavigationLink(value: f) {
                        HStack(spacing: 14) {
                            Image(systemName: f.icon).frame(width: 26).foregroundStyle(Theme.blue2)
                            Text(f.title).foregroundStyle(Theme.text)
                            Spacer()
                            if let n = app.counts[f.rawValue], n > 0 {
                                Text("\(n)").font(.system(size: 14, weight: .medium)).foregroundStyle(Theme.muted)
                            }
                        }
                        .padding(.vertical, 4)
                    }
                    .listRowBackground(Theme.card)
                }
            }
        }
        .scrollContentBackground(.hidden)
        .background(Theme.bg)
        .navigationTitle("Папки")
        .navigationDestination(for: Folder.self) { f in MailboxView(folder: f, compose: $compose) }
        .refreshable { await app.refreshCounts() }
    }
}

@MainActor
final class MailboxModel: ObservableObject {
    let folder: Folder
    @Published var items: [MailItem] = []
    @Published var total = 0
    @Published var loading = false
    @Published var error: String?
    @Published var query = ""
    private var page = 1

    init(folder: Folder) { self.folder = folder }

    var hasMore: Bool { items.count < total }

    func reload() async {
        loading = true
        defer { loading = false }
        do {
            let r = try await API.shared.messages(folder, page: 1, q: query)
            items = r.items
            total = r.total
            page = 1
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    func loadMore() async {
        guard hasMore, !loading else { return }
        loading = true
        defer { loading = false }
        if let r = try? await API.shared.messages(folder, page: page + 1, q: query) {
            page += 1
            let known = Set(items.map(\.uid))
            items += r.items.filter { !known.contains($0.uid) }
            total = r.total
        }
    }

    func act(_ item: MailItem, _ act: String) async {
        do {
            try await API.shared.action(folder, item.uid, act)
            switch act {
            case "delete", "archive", "restore":
                withAnimation { items.removeAll { $0.uid == item.uid } }
                total = max(0, total - 1)
            case "star", "unstar":
                if let i = items.firstIndex(where: { $0.uid == item.uid }) { items[i].flagged = act == "star" }
            case "read", "unread":
                if let i = items.firstIndex(where: { $0.uid == item.uid }) { items[i].seen = act == "read" }
            default: break
            }
            Haptic.tap()
        } catch {
            self.error = error.localizedDescription
            Haptic.error()
        }
    }

    func markSeen(_ uid: String) {
        if let i = items.firstIndex(where: { $0.uid == uid }) { items[i].seen = true }
    }
}

struct MailboxView: View {
    let folder: Folder
    @Binding var compose: ComposeRequest?
    @EnvironmentObject var app: AppModel
    @StateObject private var model: MailboxModel
    @State private var openDraft: String?

    init(folder: Folder, compose: Binding<ComposeRequest?>) {
        self.folder = folder
        self._compose = compose
        self._model = StateObject(wrappedValue: MailboxModel(folder: folder))
    }

    private var groups: [(String, [MailItem])] {
        var order: [String] = []
        var map: [String: [MailItem]] = [:]
        for it in model.items {
            if map[it.group] == nil { order.append(it.group) }
            map[it.group, default: []].append(it)
        }
        return order.map { ($0, map[$0] ?? []) }
    }

    var body: some View {
        List {
            if let err = model.error {
                Label(err, systemImage: "exclamationmark.triangle")
                    .font(.system(size: 14)).foregroundStyle(Theme.red)
                    .listRowBackground(Theme.red.opacity(0.08))
            }
            ForEach(groups, id: \.0) { group in
                Section {
                    ForEach(group.1) { item in
                        row(item)
                    }
                } header: {
                    Text(group.0.uppercased())
                        .font(.system(size: 11, weight: .semibold, design: .monospaced))
                        .foregroundStyle(Theme.muted)
                }
            }
            if model.hasMore {
                HStack { Spacer(); ProgressView(); Spacer() }
                    .listRowBackground(Color.clear)
                    .task { await model.loadMore() }
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .background(Theme.bg)
        .overlay {
            if model.items.isEmpty && !model.loading && model.error == nil {
                ContentUnavailableView {
                    Label(model.query.isEmpty ? "Здесь пусто" : "Ничего не нашлось", systemImage: model.query.isEmpty ? folder.icon : "magnifyingglass")
                } description: {
                    Text(model.query.isEmpty ? "Новые письма появятся здесь" : "Попробуй другой запрос")
                }
            } else if model.items.isEmpty && model.loading {
                ProgressView()
            }
        }
        .navigationTitle(folder.title)
        .searchable(text: $model.query, prompt: "Поиск по письмам")
        .onSubmit(of: .search) { Task { await model.reload() } }
        .onChange(of: model.query) { _, q in if q.isEmpty { Task { await model.reload() } } }
        .refreshable {
            await model.reload()
            await app.refreshCounts()
        }
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button { compose = ComposeRequest(); Haptic.tap() } label: {
                    Image(systemName: "square.and.pencil").font(.system(size: 17, weight: .semibold))
                }
            }
        }
        .navigationDestination(for: MailItem.self) { item in
            MessageView(folder: folder, uid: item.uid, compose: $compose) { act in
                Task { await model.act(item, act) }
            }
            .onAppear { model.markSeen(item.uid) }
        }
        .task { if model.items.isEmpty { await model.reload() } }
    }

    @ViewBuilder
    private func row(_ item: MailItem) -> some View {
        let content = MailRow(item: item, folder: folder)
        Group {
            if folder == .drafts {
                Button { openDraftCompose(item) } label: { content }.buttonStyle(.plain)
            } else {
                NavigationLink(value: item) { content }
            }
        }
        .listRowBackground(Theme.bg)
        .listRowSeparatorTint(Theme.line)
        .swipeActions(edge: .trailing, allowsFullSwipe: true) {
            if folder == .trash {
                Button { Task { await model.act(item, "restore") } } label: { Label("Вернуть", systemImage: "tray.and.arrow.down") }.tint(Theme.blue)
            } else {
                Button(role: .destructive) { Task { await model.act(item, "delete") } } label: { Label("Удалить", systemImage: "trash") }
                if folder != .archive {
                    Button { Task { await model.act(item, "archive") } } label: { Label("Архив", systemImage: "archivebox") }.tint(Color(white: 0.35))
                }
            }
        }
        .swipeActions(edge: .leading) {
            Button { Task { await model.act(item, item.seen ? "unread" : "read") } } label: {
                Label(item.seen ? "Непрочит." : "Прочитано", systemImage: item.seen ? "envelope.badge" : "envelope.open")
            }.tint(Theme.blue)
            Button { Task { await model.act(item, item.flagged ? "unstar" : "star") } } label: {
                Label("Звезда", systemImage: item.flagged ? "star.slash" : "star")
            }.tint(Theme.yellow)
        }
    }

    private func openDraftCompose(_ item: MailItem) {
        Task {
            if let d = try? await API.shared.draft(item.uid) {
                compose = ComposeRequest(to: d.to, cc: d.cc, subject: d.subject, body: d.body,
                                         greeting: d.greeting.isEmpty ? "Здравствуйте!" : d.greeting, draftId: String(d.id))
            }
        }
    }
}

struct MailRow: View {
    let item: MailItem
    let folder: Folder

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            ZStack(alignment: .topLeading) {
                Avatar(name: folder == .sent ? (item.toName ?? "") : item.fromName,
                       email: folder == .sent ? (item.toName ?? "") : item.fromAddr, size: 42)
                if !item.seen {
                    Circle().fill(Theme.blue2).frame(width: 10, height: 10)
                        .overlay(Circle().stroke(Theme.bg, lineWidth: 2))
                        .offset(x: -3, y: -2)
                }
            }
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 6) {
                    Text(folder == .sent ? "Кому: \(item.toName ?? "")" : item.fromName)
                        .font(.system(size: 16, weight: item.seen ? .medium : .bold))
                        .foregroundStyle(Theme.text).lineLimit(1)
                    Spacer(minLength: 4)
                    if item.attach { Image(systemName: "paperclip").font(.system(size: 12)).foregroundStyle(Theme.muted) }
                    if item.flagged { Image(systemName: "star.fill").font(.system(size: 11)).foregroundStyle(Theme.yellow) }
                    Text(item.date).font(.system(size: 13, design: .monospaced)).foregroundStyle(Theme.muted)
                }
                Text(item.subject)
                    .font(.system(size: 15, weight: item.seen ? .regular : .semibold))
                    .foregroundStyle(item.seen ? Theme.text2 : Theme.text).lineLimit(1)
                Text(item.snippet)
                    .font(.system(size: 14)).foregroundStyle(Theme.muted).lineLimit(2)
            }
        }
        .padding(.vertical, 6)
        .contentShape(Rectangle())
    }
}
