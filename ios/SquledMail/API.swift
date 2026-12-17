import Foundation

// MARK: - Models

struct MailItem: Codable, Identifiable, Hashable {
    let uid: String
    let fromName: String
    let fromAddr: String
    let toName: String?
    let subject: String
    let snippet: String
    let date: String
    let group: String
    var seen: Bool
    var flagged: Bool
    let attach: Bool
    var id: String { uid }
}

struct MessagesResponse: Codable {
    let items: [MailItem]
    let total: Int
    let page: Int
    let perPage: Int
    let counts: [String: Int]?
}

struct Attachment: Codable, Identifiable, Hashable {
    let idx: Int
    let name: String
    let size: Int
    let type: String
    var id: Int { idx }
}

struct Message: Codable, Identifiable {
    let uid: String
    let subject: String
    let fromName: String
    let fromAddr: String
    let to: [String]
    let cc: [String]
    let date: String
    let text: String?
    let html: String?
    let attachments: [Attachment]
    let messageId: String?
    let references: String?
    var flagged: Bool
    let folder: String
    var id: String { uid }
}

struct Me: Codable {
    let email: String
    let name: String
    let isAdmin: Bool
    let domain: String
    let counts: [String: Int]?
}

struct LoginResponse: Codable {
    let token: String
    let email: String
    let name: String
    let isAdmin: Bool
    let domain: String
}

struct Draft: Codable {
    let id: Int
    let to: String
    let cc: String
    let subject: String
    let body: String
    let greeting: String
    let design: Bool
}

struct OkResponse: Codable { let ok: Bool? }
struct ErrorResponse: Codable { let error: String }

enum Folder: String, CaseIterable, Identifiable, Hashable {
    case inbox, sent, drafts, archive, spam, trash
    var id: String { rawValue }
    var title: String {
        switch self {
        case .inbox: return "Входящие"
        case .sent: return "Отправленные"
        case .drafts: return "Черновики"
        case .archive: return "Архив"
        case .spam: return "Спам"
        case .trash: return "Корзина"
        }
    }
    var icon: String {
        switch self {
        case .inbox: return "tray"
        case .sent: return "paperplane"
        case .drafts: return "doc"
        case .archive: return "archivebox"
        case .spam: return "exclamationmark.octagon"
        case .trash: return "trash"
        }
    }
}

struct OutgoingFile: Identifiable, Hashable {
    let id = UUID()
    let name: String
    let mime: String
    let data: Data
}

// MARK: - Client

enum APIError: LocalizedError {
    case server(String)
    case unauthorized
    case network
    var errorDescription: String? {
        switch self {
        case .server(let m): return m
        case .unauthorized: return "Нужно войти заново"
        case .network: return "Нет связи с сервером. Проверь интернет."
        }
    }
}

final class API {
    static let shared = API()
    static let base = URL(string: "https://squled.ru/api/v1/")!

    var token: String? = Keychain.get("token")
    var onUnauthorized: (@MainActor () -> Void)?

    private let session: URLSession = {
        let c = URLSessionConfiguration.default
        c.timeoutIntervalForRequest = 30
        c.httpCookieStorage = nil
        c.httpShouldSetCookies = false
        return URLSession(configuration: c)
    }()

    private let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    private func request(_ path: String, query: [String: String] = [:], form: [String: String]? = nil,
                         files: [OutgoingFile] = []) -> URLRequest {
        var comps = URLComponents(url: API.base.appendingPathComponent(path), resolvingAgainstBaseURL: false)!
        if !query.isEmpty { comps.queryItems = query.map { URLQueryItem(name: $0.key, value: $0.value) } }
        var r = URLRequest(url: comps.url!)
        if let t = token { r.setValue("Bearer \(t)", forHTTPHeaderField: "Authorization") }
        r.setValue("application/json", forHTTPHeaderField: "Accept")
        if !files.isEmpty || form != nil { r.httpMethod = "POST" }
        if !files.isEmpty {
            let boundary = "sq-\(UUID().uuidString)"
            r.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
            var body = Data()
            func add(_ s: String) { body.append(s.data(using: .utf8)!) }
            for (k, v) in form ?? [:] {
                add("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(k)\"\r\n\r\n\(v)\r\n")
            }
            for f in files {
                let safe = f.name.replacingOccurrences(of: "\"", with: "")
                add("--\(boundary)\r\nContent-Disposition: form-data; name=\"files\"; filename=\"\(safe)\"\r\nContent-Type: \(f.mime)\r\n\r\n")
                body.append(f.data)
                add("\r\n")
            }
            add("--\(boundary)--\r\n")
            r.httpBody = body
        } else if let form = form {
            r.setValue("application/x-www-form-urlencoded; charset=utf-8", forHTTPHeaderField: "Content-Type")
            var allowed = CharacterSet.alphanumerics
            allowed.insert(charactersIn: "-._~")
            r.httpBody = form.map { k, v in
                "\(k)=\(v.addingPercentEncoding(withAllowedCharacters: allowed) ?? "")"
            }.joined(separator: "&").data(using: .utf8)
        }
        return r
    }

    private func raw(_ r: URLRequest) async throws -> (Data, HTTPURLResponse) {
        let data: Data, resp: URLResponse
        do { (data, resp) = try await session.data(for: r) } catch { throw APIError.network }
        guard let http = resp as? HTTPURLResponse else { throw APIError.network }
        if http.statusCode == 401 {
            if r.url?.lastPathComponent != "login" {
                await MainActor.run { self.onUnauthorized?() }
                throw APIError.unauthorized
            }
        }
        if !(200..<300).contains(http.statusCode) {
            if let e = try? decoder.decode(ErrorResponse.self, from: data) { throw APIError.server(e.error) }
            throw APIError.server("Ошибка сервера (\(http.statusCode))")
        }
        return (data, http)
    }

    private func call<T: Decodable>(_ type: T.Type, _ path: String, query: [String: String] = [:],
                                    form: [String: String]? = nil, files: [OutgoingFile] = []) async throws -> T {
        let (data, _) = try await raw(request(path, query: query, form: form, files: files))
        do { return try decoder.decode(T.self, from: data) } catch { throw APIError.server("Не удалось прочитать ответ сервера") }
    }

    // MARK: endpoints

    func login(_ login: String, _ password: String) async throws -> LoginResponse {
        try await call(LoginResponse.self, "login", form: ["login": login, "password": password, "consent": "1"])
    }
    func logout() async { _ = try? await call(OkResponse.self, "logout", form: [:]) }
    func me() async throws -> Me { try await call(Me.self, "me") }
    func messages(_ folder: Folder, page: Int, q: String) async throws -> MessagesResponse {
        try await call(MessagesResponse.self, "messages", query: ["folder": folder.rawValue, "page": String(page), "q": q])
    }
    func message(_ folder: Folder, _ id: String) async throws -> Message {
        try await call(Message.self, "message", query: ["folder": folder.rawValue, "id": id])
    }
    func draft(_ id: String) async throws -> Draft { try await call(Draft.self, "draft", query: ["id": id]) }
    func action(_ folder: Folder, _ id: String, _ act: String) async throws {
        _ = try await call(OkResponse.self, "action", form: ["folder": folder.rawValue, "id": id, "act": act])
    }
    func send(_ fields: [String: String], files: [OutgoingFile]) async throws {
        _ = try await call(OkResponse.self, "send", form: fields, files: files)
    }
    func translate(_ texts: [String], to lang: String) async throws -> [String] {
        var form = ["to": lang]
        for (i, t) in texts.prefix(4).enumerated() { form["t\(i)"] = t }
        let d = try await call([String: String].self, "translate", form: form)
        return texts.prefix(4).enumerated().map { d["t\($0.offset)"] ?? $0.element }
    }
    func attachment(_ folder: Folder, _ id: String, _ att: Attachment) async throws -> URL {
        let (data, _) = try await raw(request("att", query: ["folder": folder.rawValue, "id": id, "idx": String(att.idx)]))
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("att-\(id)-\(att.idx)", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let safe = att.name.replacingOccurrences(of: "/", with: "_")
        let url = dir.appendingPathComponent(safe.isEmpty ? "file" : safe)
        try data.write(to: url, options: .atomic)
        return url
    }
}
