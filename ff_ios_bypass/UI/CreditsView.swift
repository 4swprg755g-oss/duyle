import SwiftUI

struct CreditsView: View {
    @State private var statusText: String = "ff_ios_bypass Ready"

    var body: some View {
        NavigationView {
            VStack(spacing: 16) {
                Text("ff_ios_bypass")
                    .font(.title2.bold())
                Text(statusText)
                    .font(.footnote)
                    .foregroundColor(.secondary)
                Button("Execute") {
                    Logger.shared.log("[CreditsView] triggered")
                }
                .buttonStyle(.borderedProminent)
            }
            .padding()
            .navigationTitle("Credits")
        }
    }
}