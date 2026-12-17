import SwiftUI
import PhotosUI
import UniformTypeIdentifiers

struct ComposeView: View {
    @EnvironmentObject var app: AppModel
    @Environment(\.dismiss) private var dismiss
    @State var request: ComposeRequest

    @State private var to = ""
    @State private var cc = ""
    @State private var subject = ""
    @State private var greeting = ""
    @State private var text = ""
    @State private var design = true
    @State private var files: [OutgoingFile] = []
    @State private var busy = false
    @State private var error: String?
    @State private var showFiles = false
    @State private var photoItems: [PhotosPickerItem] = []
    @State private var original: (String, String, String)?
    @State private var lang = "en"
    @State private var showCc = false

    private let langs: [(String, String)] = [("en", "Английский"), ("de", "Немецкий"), ("fr", "Французский"), ("es", "Испанский"),
                                             ("it", "Итальянский"), ("zh-CN", "Китайский"), ("ja", "Японский"), ("ko", "Корейский"),
                                             ("tr", "Турецкий"), ("ar", "Арабский"), ("uk", "Украинский"), ("ru", "Русский")]

    init(request: ComposeRequest) {
        _request = State(initialValue: request)
        _to = State(initialValue: request.to)
        _cc = State(initialValue: request.cc)
        _subject = State(initialValue: request.subject)
        _greeting = State(initialValue: request.greeting)
        _text = State(initialValue: request.body)
        _showCc = State(initialValue: !request.cc.isEmpty)
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 0) {
                    row("Кому") {
                        TextField("", text: $to, prompt: Text("name@example.com").foregroundColor(Theme.muted))
                            .keyboardType(.emailAddress).textInputAutocapitalization(.never).autocorrectionDisabled()
                        Button { withAnimation { showCc.toggle() } } label: {
                            Text("Копия").font(.system(size: 13, weight: .medium))
                        }
                    }
                    if showCc {
                        row("Копия") {
                            TextField("", text: $cc, prompt: Text("необязательно").foregroundColor(Theme.muted))
                                .keyboardType(.emailAddress).textInputAutocapitalization(.never).autocorrectionDisabled()
                        }
                    }
                    row("Тема") { TextField("", text: $subject, prompt: Text("О чём письмо").foregroundColor(Theme.muted)) }
                    if design {
                        row("Привет") { TextField("", text: $greeting, prompt: Text("Здравствуйте!").foregroundColor(Theme.muted)) }
                    }
                    ZStack(alignment: .topLeading) {
                        if text.isEmpty {
                            Text("Текст письма…").foregroundStyle(Theme.muted).padding(.top, 8).padding(.leading, 5)
                        }
                        TextEditor(text: $text)
                            .scrollContentBackground(.hidden)
                            .frame(minHeight: 260)
                            .foregroundStyle(Theme.text)
                    }
                    .font(.system(size: 16))
                    .padding(.horizontal, 14).padding(.vertical, 10)

                    if !files.isEmpty {
                        VStack(spacing: 8) {
                            ForEach(files) { f in
                                HStack(spacing: 10) {
                                    Image(systemName: "doc").foregroundStyle(Theme.blue2)
                                    Text(f.name).font(.system(size: 14)).foregroundStyle(Theme.text).lineLimit(1)
                                    Spacer()
                                    Text(f.data.count.fileSize).font(.system(size: 12)).foregroundStyle(Theme.muted)
                                    Button { files.removeAll { $0.id == f.id } } label: {
                                        Image(systemName: "xmark.circle.fill").foregroundStyle(Theme.muted)
                                    }
                                }
                                .padding(10)
                                .background(RoundedRectangle(cornerRadius: 12).fill(Theme.card))
                            }
                        }
                        .padding(.horizontal, 14)
                    }

                    if let error {
                        Text(error).font(.system(size: 14, weight: .medium)).foregroundStyle(Theme.red)
                            .frame(maxWidth: .infinity, alignment: .leading).padding(14)
                            .background(RoundedRectangle(cornerRadius: 12).fill(Theme.red.opacity(0.1)))
                            .padding(14)
                    }

                    tools.padding(14)
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .background(Theme.bg)
            .navigationTitle(request.draftId.isEmpty ? "Новое письмо" : "Черновик")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Menu {
                        Button { Task { await send(draft: true) } } label: { Label("Сохранить черновик", systemImage: "doc") }
                        Button(role: .destructive) { dismiss() } label: { Label("Удалить", systemImage: "trash") }
                    } label: { Text("Отмена") }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button { Task { await send(draft: false) } } label: {
                        if busy { ProgressView() } else {
                            Image(systemName: "arrow.up.circle.fill").font(.system(size: 26)).foregroundStyle(canSend ? Theme.blue2 : Theme.muted)
                        }
                    }
                    .disabled(!canSend || busy)
                }
            }
            .fileImporter(isPresented: $showFiles, allowedContentTypes: [.item], allowsMultipleSelection: true) { result in
                if case .success(let urls) = result { for u in urls { addFile(u) } }
            }
            .onChange(of: photoItems) { _, items in
                Task {
                    for it in items {
                        if let d = try? await it.loadTransferable(type: Data.self) {
                            let ext = it.supportedContentTypes.first?.preferredFilenameExtension ?? "jpg"
                            let mime = it.supportedContentTypes.first?.preferredMIMEType ?? "image/jpeg"
                            files.append(OutgoingFile(name: "photo-\(files.count + 1).\(ext)", mime: mime, data: d))
                        }
                    }
                    photoItems = []
                }
            }
        }
        .interactiveDismissDisabled(!text.isEmpty || !subject.isEmpty)
    }

    private var canSend: Bool { to.contains("@") && !busy }

    private var tools: some View {
        VStack(spacing: 12) {
            HStack(spacing: 10) {
                PhotosPicker(selection: $photoItems, maxSelectionCount: 10, matching: .images) {
                    Label("Фото", systemImage: "photo").toolChip()
                }
                Button { showFiles = true } label: { Label("Файлы", systemImage: "paperclip").toolChip() }
                Spacer()
                Toggle(isOn: $design) { Text("Дизайн").font(.system(size: 14)).foregroundStyle(Theme.text2) }
                    .toggleStyle(.switch).tint(Theme.blue).fixedSize()
            }
            HStack(spacing: 10) {
                Menu {
                    ForEach(langs, id: \.0) { l in
                        Button(l.1) { lang = l.0 }
                    }
                } label: {
                    HStack(spacing: 6) {
                        Image(systemName: "globe")
                        Text(langs.first { $0.0 == lang }?.1 ?? "Английский")
                        Image(systemName: "chevron.down").font(.system(size: 11))
                    }.toolChip()
                }
                Button { Task { await translate() } } label: { Label("Перевести", systemImage: "character.bubble").toolChip(accent: true) }
                if original != nil {
                    Button {
                        if let o = original { greeting = o.0; subject = o.1; text = o.2; original = nil }
                    } label: { Image(systemName: "arrow.uturn.backward").toolChip() }
                }
                Spacer()
            }
        }
    }

    @ViewBuilder
    private func row<C: View>(_ label: String, @ViewBuilder _ content: () -> C) -> some View {
        HStack(spacing: 12) {
            Text(label).font(.system(size: 14)).foregroundStyle(Theme.muted).frame(width: 62, alignment: .leading)
            content()
        }
        .font(.system(size: 16))
        .foregroundStyle(Theme.text)
        .padding(.horizontal, 16).frame(minHeight: 50)
        .overlay(alignment: .bottom) { Rectangle().fill(Theme.line).frame(height: 1) }
    }

    private func addFile(_ url: URL) {
        let ok = url.startAccessingSecurityScopedResource()
        defer { if ok { url.stopAccessingSecurityScopedResource() } }
        guard let d = try? Data(contentsOf: url) else { return }
        let mime = UTType(filenameExtension: url.pathExtension)?.preferredMIMEType ?? "application/octet-stream"
        files.append(OutgoingFile(name: url.lastPathComponent, mime: mime, data: d))
    }

    private func translate() async {
        busy = true
        defer { busy = false }
        do {
            let r = try await API.shared.translate([greeting, subject, text], to: lang)
            if original == nil { original = (greeting, subject, text) }
            withAnimation { greeting = r[0]; subject = r[1]; text = r[2] }
            Haptic.success()
        } catch { self.error = error.localizedDescription; Haptic.error() }
    }

    private func send(draft: Bool) async {
        busy = true
        error = nil
        defer { busy = false }
        var f: [String: String] = ["to": to, "cc": cc, "subject": subject, "body": text, "greeting": greeting,
                                   "design": design ? "on" : "off", "action": draft ? "draft" : "send"]
        if !request.inReplyTo.isEmpty { f["in_reply_to"] = request.inReplyTo }
        if !request.references.isEmpty { f["references"] = request.references }
        if !request.draftId.isEmpty { f["draft_id"] = request.draftId }
        do {
            try await API.shared.send(f, files: files)
            Haptic.success()
            await app.refreshCounts()
            dismiss()
        } catch {
            Haptic.error()
            withAnimation { self.error = error.localizedDescription }
        }
    }
}

private extension View {
    func toolChip(accent: Bool = false) -> some View {
        self.font(.system(size: 14, weight: .medium))
            .foregroundStyle(accent ? Color.white : Theme.text)
            .padding(.horizontal, 12).frame(height: 36)
            .background(Capsule().fill(accent ? Theme.blue : Theme.card2))
            .overlay(Capsule().stroke(Theme.line))
    }
}
