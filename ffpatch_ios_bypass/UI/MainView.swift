import SwiftUI

struct MainView: View {
    @State private var statusText: String = "ffpatch_ios_bypass Ready"

    var body: some View {
        NavigationView {
            VStack(spacing: 16) {
                Text("ffpatch_ios_bypass")
                    .font(.title2.bold())
                Text(statusText)
                    .font(.footnote)
                    .foregroundColor(.secondary)
                Button("Execute") {
                    Logger.shared.log("[MainView] triggered")
                }
                .buttonStyle(.borderedProminent)
            }
            .padding()
            .navigationTitle("Main")
        }
    }
}