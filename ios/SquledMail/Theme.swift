import SwiftUI

enum Theme {
    static let bg = Color(red: 8/255, green: 8/255, blue: 10/255)
    static let card = Color(red: 18/255, green: 18/255, blue: 23/255)
    static let card2 = Color(red: 24/255, green: 24/255, blue: 31/255)
    static let line = Color.white.opacity(0.08)
    static let blue = Color(red: 18/255, green: 66/255, blue: 210/255)
    static let blue2 = Color(red: 124/255, green: 156/255, blue: 255/255)
    static let yellow = Color(red: 1, green: 204/255, blue: 77/255)
    static let text = Color(red: 238/255, green: 239/255, blue: 244/255)
    static let text2 = Color(red: 176/255, green: 179/255, blue: 194/255)
    static let muted = Color(red: 120/255, green: 124/255, blue: 140/255)
    static let red = Color(red: 1, green: 107/255, blue: 107/255)
}

/// Логотип Squled: синий скруглённый квадрат с белой «S».
struct LogoMark: View {
    var size: CGFloat = 40
    var body: some View {
        Image("LaunchLogo")
            .resizable()
            .interpolation(.high)
            .frame(width: size, height: size)
            .clipShape(RoundedRectangle(cornerRadius: size * 0.3, style: .continuous))
    }
}

struct Avatar: View {
    let name: String
    let email: String
    var size: CGFloat = 40

    private var initials: String {
        let parts = (name.isEmpty ? email : name).split(whereSeparator: { $0 == " " || $0 == "." || $0 == "@" })
        let letters = parts.prefix(2).compactMap { $0.first }.map { String($0).uppercased() }
        return letters.joined().isEmpty ? "?" : letters.joined()
    }
    private var tint: Color {
        let palette: [Color] = [Color(red: 0.78, green: 0.72, blue: 1), Color(red: 0.72, green: 0.84, blue: 1),
                                Color(red: 1, green: 0.84, blue: 0.62), Color(red: 0.98, green: 0.73, blue: 0.82),
                                Color(red: 0.75, green: 0.78, blue: 0.86)]
        let h = email.unicodeScalars.reduce(0) { ($0 &* 31 &+ Int($1.value)) & 0x7fffffff }
        return palette[h % palette.count]
    }
    var body: some View {
        Text(initials)
            .font(.system(size: size * 0.36, weight: .semibold))
            .foregroundStyle(Color(red: 0.1, green: 0.1, blue: 0.14))
            .frame(width: size, height: size)
            .background(Circle().fill(tint))
    }
}

struct PrimaryButtonStyle: ButtonStyle {
    var enabled = true
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 16, weight: .semibold))
            .foregroundStyle(.white)
            .frame(maxWidth: .infinity, minHeight: 52)
            .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Theme.blue.opacity(enabled ? 1 : 0.45)))
            .scaleEffect(configuration.isPressed ? 0.98 : 1)
            .animation(.spring(response: 0.25, dampingFraction: 0.7), value: configuration.isPressed)
    }
}

struct FieldStyle: ViewModifier {
    func body(content: Content) -> some View {
        content
            .padding(.horizontal, 16)
            .frame(minHeight: 52)
            .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Theme.card2))
            .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Theme.line, lineWidth: 1))
            .foregroundStyle(Theme.text)
    }
}

extension View {
    func sqField() -> some View { modifier(FieldStyle()) }
}

enum Haptic {
    static func success() { UINotificationFeedbackGenerator().notificationOccurred(.success) }
    static func error() { UINotificationFeedbackGenerator().notificationOccurred(.error) }
    static func tap() { UIImpactFeedbackGenerator(style: .light).impactOccurred() }
}

extension Int {
    var fileSize: String {
        let f = ByteCountFormatter()
        f.countStyle = .file
        return f.string(fromByteCount: Int64(self))
    }
}
