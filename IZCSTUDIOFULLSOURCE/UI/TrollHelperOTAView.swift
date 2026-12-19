import SwiftUI

struct TrollHelperOTAView: View {
    @State private var statusText: String = "IZC Studio Ready"

    var body: some View {
        NavigationView {
            VStack(spacing: 16) {
                Text("IZC Studio")
                    .font(.title2.bold())
                Text(statusText)
                    .font(.footnote)
                    .foregroundColor(.secondary)
                Button("Execute") {
                    Logger.shared.log("[TrollHelperOTAView] triggered")
                }
                .buttonStyle(.borderedProminent)
            }
            .padding()
            .navigationTitle("TrollHelperOTA")
        }
    }
}