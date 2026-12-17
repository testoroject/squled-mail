import SwiftUI
import WebKit
import QuickLook

struct MessageView: View {
    let folder: Folder
    let uid: String
    @Binding var compose: ComposeRequest?
    var onAction: (String) -> Void
    @EnvironmentObject var app: AppModel
    @Environment(\.dismiss) private var dismiss

    @State private var msg: Message?
    @State private var error: String?
    @State private var htmlHeight: CGFloat = 200
    @State private var previewURL: URL?
    @State private var loadingAtt: Int?
    @State private var translated: (subject: String, body: String)?
    @State private var translating = false
    @State private var showOriginal = false

    var body: some View {
        ScrollView {
            if let m = msg {
                VStack(alignment: .leading, spacing: 16) {
                    Text(translated != nil && !showOriginal ? translated!.subject : m.subject)
                        .font(.system(size: 24, weight: .bold)).foregroundStyle(Theme.text)
                        .textSelection(.enabled)

                    HStack(spacing: 12) {
                        Avatar(name: m.fromName, email: m.fromAddr, size: 44)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(m.fromName).font(.system(size: 16, weight: .semibold)).foregroundStyle(Theme.text)
                            Button {
                                UIPasteboard.general.string = m.fromAddr
                                Haptic.success()
                            } label: {
                                HStack(spacing: 4) {
                                    Text(m.fromAddr).font(.system(size: 13, design: .monospaced))
                                    Image(systemName: "doc.on.doc").font(.system(size: 11))
                                }.foregroundStyle(Theme.muted)
                            }
                            if !m.to.isEmpty {
                                Text("кому: " + m.to.joined(separator: ", ")).font(.system(size: 12)).foregroundStyle(Theme.muted).lineLimit(1)
                            }
                        }
                        Spacer()
                        Text(m.date).font(.system(size: 12, design: .monospaced)).foregroundStyle(Theme.muted)
                    }

                    translateBar(m)

                    if translated != nil && !showOriginal {
                        Text(translated!.body)
                            .font(.system(size: 16)).foregroundStyle(Theme.text).lineSpacing(4)
                            .textSelection(.enabled)
                    } else if let html = m.html, !html.isEmpty {
                        HTMLView(html: html, height: $htmlHeight)
                            .frame(height: htmlHeight)
                            .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                    } else {
                        Text(markdownText(m.text ?? ""))
                            .font(.system(size: 16)).foregroundStyle(Theme.text).lineSpacing(4)
                            .textSelection(.enabled)
                    }

                    if !m.attachments.isEmpty {
                        VStack(spacing: 8) {
                            ForEach(m.attachments) { a in
                                Button { open(a) } label: {
                                    HStack(spacing: 12) {
                                        Text(ext(a.name))
                                            .font(.system(size: 11, weight: .bold, design: .monospaced))
                                            .foregroundStyle(Theme.blue2)
                                            .frame(width: 42, height: 42)
                                            .background(RoundedRectangle(cornerRadius: 10).fill(Theme.blue.opacity(0.18)))
                                        VStack(alignment: .leading, spacing: 2) {
                                            Text(a.name).font(.system(size: 14, weight: .medium)).foregroundStyle(Theme.text).lineLimit(1)
                                            Text(a.size.fileSize).font(.system(size: 12)).foregroundStyle(Theme.muted)
                                        }
                                        Spacer()
                                        if loadingAtt == a.idx { ProgressView() } else {
                                            Image(systemName: "arrow.down.circle").foregroundStyle(Theme.muted)
                                        }
                                    }
                                    .padding(10)
                                    .background(RoundedRectangle(cornerRadius: 14).fill(Theme.card))
                                    .overlay(RoundedRectangle(cornerRadius: 14).stroke(Theme.line))
                                }
                                .buttonStyle(.plain)
                            }
                        }
                    }

                    if folder != .sent && folder != .drafts {
                        Button { reply(m) } label: {
                            Label("Ответить", systemImage: "arrowshape.turn.up.left")
                        }
                        .buttonStyle(PrimaryButtonStyle())
                        .padding(.top, 8)
                    }
                }
                .padding(18)
            } else if let error {
                ContentUnavailableView("Не открылось", systemImage: "exclamationmark.triangle", description: Text(error))
                    .padding(.top, 80)
            } else {
                ProgressView().padding(.top, 120)
            }
        }
        .background(Theme.bg)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if let m = msg {
                ToolbarItemGroup(placement: .topBarTrailing) {
                    Button { toggleStar(m) } label: { Image(systemName: m.flagged ? "star.fill" : "star") }
                        .tint(m.flagged ? Theme.yellow : Theme.blue2)
                    Menu {
                        Button { reply(m) } label: { Label("Ответить", systemImage: "arrowshape.turn.up.left") }
                        Button { forward(m) } label: { Label("Переслать", systemImage: "arrowshape.turn.up.right") }
                        Button { onAction("unread"); dismiss() } label: { Label("Непрочитанное", systemImage: "envelope.badge") }
                        if folder == .trash {
                            Button { onAction("restore"); dismiss() } label: { Label("Вернуть во входящие", systemImage: "tray.and.arrow.down") }
                        } else if folder != .archive {
                            Button { onAction("archive"); dismiss() } label: { Label("В архив", systemImage: "archivebox") }
                        }
                        Button(role: .destructive) { onAction("delete"); dismiss() } label: { Label("Удалить", systemImage: "trash") }
                    } label: { Image(systemName: "ellipsis.circle") }
                }
            }
        }
        .quickLookPreview($previewURL)
        .task { await load() }
    }

    @ViewBuilder
    private func translateBar(_ m: Message) -> some View {
        HStack(spacing: 10) {
            Image(systemName: "globe").foregroundStyle(Theme.blue2)
            Text(translated == nil ? "Нужен перевод?" : (showOriginal ? "Оригинал" : "Переведено на русский"))
                .font(.system(size: 14)).foregroundStyle(Theme.text2)
            Spacer()
            if translating {
                ProgressView()
            } else if translated == nil {
                Button("Перевести") { Task { await translate(m) } }
                    .font(.system(size: 14, weight: .semibold))
            } else {
                Button(showOriginal ? "Перевод" : "Оригинал") { showOriginal.toggle() }
                    .font(.system(size: 14, weight: .semibold))
            }
        }
        .padding(.horizontal, 14).padding(.vertical, 10)
        .background(RoundedRectangle(cornerRadius: 14).fill(Theme.card))
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Theme.line))
    }

    private func load() async {
        do {
            msg = try await API.shared.message(folder, uid)
            await app.refreshCounts()
        } catch { self.error = error.localizedDescription }
    }

    private func translate(_ m: Message) async {
        translating = true
        defer { translating = false }
        let body = (m.text?.isEmpty == false ? m.text! : stripHTML(m.html ?? ""))
        do {
            let r = try await API.shared.translate([m.subject, body], to: "ru")
            withAnimation { translated = (r[0], r[1]); showOriginal = false }
        } catch { self.error = error.localizedDescription }
    }

    private func toggleStar(_ m: Message) {
        let act = m.flagged ? "unstar" : "star"
        msg?.flagged.toggle()
        onAction(act)
    }

    private func open(_ a: Attachment) {
        loadingAtt = a.idx
        Task {
            defer { loadingAtt = nil }
            if let url = try? await API.shared.attachment(folder, uid, a) { previewURL = url }
        }
    }

    private func reply(_ m: Message) {
        let subj = m.subject.lowercased().hasPrefix("re:") ? m.subject : "Re: " + m.subject
        let first = m.fromName.split(separator: " ").first.map(String.init) ?? ""
        compose = ComposeRequest(to: m.fromAddr, subject: subj, greeting: first.isEmpty ? "Здравствуйте!" : "Здравствуйте, \(first)!",
                                 inReplyTo: m.messageId ?? "", references: ((m.references ?? "") + " " + (m.messageId ?? "")).trimmingCharacters(in: .whitespaces))
    }

    private func forward(_ m: Message) {
        let subj = m.subject.lowercased().hasPrefix("fwd:") ? m.subject : "Fwd: " + m.subject
        let text = m.text?.isEmpty == false ? m.text! : stripHTML(m.html ?? "")
        compose = ComposeRequest(subject: subj, body: "\n\n---------- Пересланное письмо ----------\nОт: \(m.fromName) <\(m.fromAddr)>\nДата: \(m.date)\nТема: \(m.subject)\n\n\(text)")
    }

    private func markdownText(_ s: String) -> AttributedString {
        let md = linkified(s)
        if let a = try? AttributedString(markdown: md, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace)) { return a }
        return AttributedString(s)
    }

    private func ext(_ name: String) -> String {
        let e = (name as NSString).pathExtension.uppercased()
        return e.isEmpty ? "FILE" : String(e.prefix(4))
    }

    private func linkified(_ s: String) -> String {
        // Markdown-ссылки для LocalizedStringKey: экранируем спецсимволы, URL делаем ссылками.
        var out = s.replacingOccurrences(of: "\\", with: "\\\\")
        for ch in ["*", "_", "`", "[", "]", "~"] { out = out.replacingOccurrences(of: ch, with: "\\" + ch) }
        guard let det = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue) else { return out }
        let ns = out as NSString
        var result = ""
        var last = 0
        for match in det.matches(in: out, range: NSRange(location: 0, length: ns.length)) {
            result += ns.substring(with: NSRange(location: last, length: match.range.location - last))
            let raw = ns.substring(with: match.range)
            let clean = raw.replacingOccurrences(of: "\\", with: "")
            if let url = match.url?.absoluteString ?? URL(string: clean)?.absoluteString {
                result += "[\(raw)](\(url))"
            } else { result += raw }
            last = match.range.location + match.range.length
        }
        result += ns.substring(from: last)
        return result
    }
}

func stripHTML(_ html: String) -> String {
    var s = html.replacingOccurrences(of: "<br[^>]*>", with: "\n", options: .regularExpression)
    s = s.replacingOccurrences(of: "</p>", with: "\n\n")
    s = s.replacingOccurrences(of: "<style[\\s\\S]*?</style>", with: "", options: .regularExpression)
    s = s.replacingOccurrences(of: "<[^>]+>", with: "", options: .regularExpression)
    s = s.replacingOccurrences(of: "&nbsp;", with: " ").replacingOccurrences(of: "&amp;", with: "&")
        .replacingOccurrences(of: "&lt;", with: "<").replacingOccurrences(of: "&gt;", with: ">")
        .replacingOccurrences(of: "&quot;", with: "\"")
    return s.trimmingCharacters(in: .whitespacesAndNewlines)
}

/// HTML-письмо: без JavaScript, ссылки открываются в Safari, высота подстраивается под контент.
struct HTMLView: UIViewRepresentable {
    let html: String
    @Binding var height: CGFloat

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIView(context: Context) -> WKWebView {
        let cfg = WKWebViewConfiguration()
        cfg.defaultWebpagePreferences.allowsContentJavaScript = false
        cfg.dataDetectorTypes = [.link, .phoneNumber]
        let web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = context.coordinator
        web.scrollView.isScrollEnabled = false
        web.scrollView.bounces = false
        web.isOpaque = false
        web.backgroundColor = .white
        let page = """
        <!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
        <meta name="color-scheme" content="light"><style>html,body{margin:0;padding:0;background:#fff;color:#111;
        font:16px -apple-system,system-ui,sans-serif;word-wrap:break-word}img{max-width:100%;height:auto}
        table{max-width:100%!important}body>*:first-child{margin-top:0}</style></head><body>\(html)</body></html>
        """
        web.loadHTMLString(page, baseURL: nil)
        return web
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}

    final class Coordinator: NSObject, WKNavigationDelegate {
        let parent: HTMLView
        init(_ p: HTMLView) { parent = p }

        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            measure(webView)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { self.measure(webView) }
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.6) { self.measure(webView) }
        }

        private func measure(_ webView: WKWebView) {
            webView.evaluateJavaScript("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)") { v, _ in
                if let h = v as? CGFloat, h > 0 {
                    DispatchQueue.main.async { self.parent.height = h }
                } else if let n = v as? NSNumber {
                    DispatchQueue.main.async { self.parent.height = CGFloat(truncating: n) }
                }
            }
        }

        func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction) async -> WKNavigationActionPolicy {
            if navigationAction.navigationType == .linkActivated, let url = navigationAction.request.url {
                await UIApplication.shared.open(url)
                return .cancel
            }
            return .allow
        }
    }
}
