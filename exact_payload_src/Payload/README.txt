IZC STUDIO BUILD
1) IZC-STUDIO.html is a single-file offline website; all six preview images and CSS/JS are embedded.
2) The HTML includes working local file tools: scanner (metadata/SHA-256/HEX), ZIP packaging, binary concatenation merge, JSON config export.
3) XRay/Outline/AIM are local visual configuration editors; they do not modify a running game.
4) iOS folder contains an Xcode WKWebView wrapper with the HTML bundled offline and a GitHub Actions workflow to produce an unsigned IPA.
5) A normally installable IPA requires Apple signing credentials/provisioning; no signing identity was supplied.
