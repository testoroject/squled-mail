import SwiftUI

struct LoginView: View {
    @EnvironmentObject var app: AppModel
    @State private var login = ""
    @State private var password = ""
    @State private var consent = false
    @State private var busy = false
    @State private var error: String?
    @FocusState private var focus: Field?
    enum Field { case login, password }

    private var canSubmit: Bool { !login.isEmpty && !password.isEmpty && consent && !busy }

    var body: some View {
        ScrollView {
            VStack(spacing: 0) {
                LogoMark(size: 76).padding(.top, 70)
                Text("Вход в почту")
                    .font(.system(size: 32, weight: .bold))
                    .foregroundStyle(Theme.text)
                    .padding(.top, 26)
                Text("Логин или адрес на squled.ru")
                    .font(.system(size: 15)).foregroundStyle(Theme.muted).padding(.top, 8)

                VStack(alignment: .leading, spacing: 14) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Почта").font(.system(size: 13, weight: .medium)).foregroundStyle(Theme.text2)
                        TextField("", text: $login, prompt: Text("wenry или wenry@squled.ru").foregroundColor(Theme.muted))
                            .textContentType(.username).keyboardType(.emailAddress)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                            .focused($focus, equals: .login).submitLabel(.next)
                            .onSubmit { focus = .password }
                            .sqField()
                    }
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Пароль").font(.system(size: 13, weight: .medium)).foregroundStyle(Theme.text2)
                        SecureField("", text: $password, prompt: Text("••••••••").foregroundColor(Theme.muted))
                            .textContentType(.password)
                            .focused($focus, equals: .password).submitLabel(.go)
                            .onSubmit { submit() }
                            .sqField()
                    }
                    Button { consent.toggle(); Haptic.tap() } label: {
                        HStack(alignment: .top, spacing: 12) {
                            Image(systemName: consent ? "checkmark.square.fill" : "square")
                                .font(.system(size: 20)).foregroundStyle(consent ? Theme.blue2 : Theme.muted)
                            (Text("Даю согласие на обработку моих персональных данных в соответствии с ")
                             + Text("Политикой конфиденциальности").foregroundColor(Theme.blue2))
                                .font(.system(size: 13)).foregroundStyle(Theme.text2)
                                .multilineTextAlignment(.leading)
                        }
                    }
                    .buttonStyle(.plain)
                    .padding(.top, 4)
                    Link("Открыть политику", destination: URL(string: "https://squled.ru/privacy")!)
                        .font(.system(size: 12)).foregroundStyle(Theme.muted).padding(.leading, 32)

                    if let error {
                        Text(error)
                            .font(.system(size: 14, weight: .medium)).foregroundStyle(Theme.red)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(14)
                            .background(RoundedRectangle(cornerRadius: 12).fill(Theme.red.opacity(0.1)))
                            .transition(.opacity)
                    }

                    Button(action: submit) {
                        HStack(spacing: 8) {
                            if busy { ProgressView().tint(.white) } else { Text("Войти"); Image(systemName: "chevron.right") }
                        }
                    }
                    .buttonStyle(PrimaryButtonStyle(enabled: canSubmit))
                    .disabled(!canSubmit)
                    .padding(.top, 6)
                }
                .padding(20)
                .background(RoundedRectangle(cornerRadius: 26, style: .continuous).fill(Theme.card))
                .overlay(RoundedRectangle(cornerRadius: 26, style: .continuous).stroke(Theme.line))
                .padding(.horizontal, 18)
                .padding(.top, 34)

                Text("Нет доступа? Напиши администратору.")
                    .font(.system(size: 13)).foregroundStyle(Theme.muted).padding(.top, 22).padding(.bottom, 40)
            }
            .frame(maxWidth: 520)
            .frame(maxWidth: .infinity)
        }
        .scrollDismissesKeyboard(.interactively)
        .background(Theme.bg.ignoresSafeArea())
    }

    private func submit() {
        guard canSubmit else { return }
        busy = true
        error = nil
        Task {
            do {
                let r = try await API.shared.login(login.trimmingCharacters(in: .whitespaces), password)
                Haptic.success()
                app.didLogin(r)
            } catch {
                Haptic.error()
                withAnimation { self.error = error.localizedDescription }
            }
            busy = false
        }
    }
}
