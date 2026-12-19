IZC STUDIO iOS WRAPPER
- Open IZCStudio.xcodeproj in Xcode on macOS.
- Select a valid Apple development team and signing identity to install on a device.
- GitHub Actions workflow creates an UNSIGNED IPA artifact for inspection/testing only.
- An unsigned IPA cannot be installed normally. For a device-installable IPA, configure Apple signing certificate and provisioning profile in Xcode/CI.
- HTML is bundled locally in the Web folder and runs offline in WKWebView.
