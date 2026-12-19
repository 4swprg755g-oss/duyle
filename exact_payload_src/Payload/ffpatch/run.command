#!/bin/bash
# macOS: keo file .ipa tha vao file nay, hoac double-click roi chon file
cd "$(dirname "$0")" || exit 1
IPA="$1"
if [ -z "$IPA" ]; then
  echo "Keo file .ipa vao cua so nay roi Enter, hoac bam Cancel de thoat:"
  read -r IPA
fi
[ -f "$IPA" ] || { echo "Khong thay file: $IPA"; read -r; exit 1; }
python3 ffpatch.py info "$IPA" || { read -r; exit 1; }
echo ""
echo "1 = vá mặc định   2 = vá kèm check log/db   3 = thôi"
read -r CH
case "$CH" in
  1) python3 ffpatch.py patch "$IPA" -o FreeFire_bypass.ipa ;;
  2) python3 ffpatch.py patch "$IPA" -o FreeFire_bypass.ipa --include-opt-in ;;
  *) echo "Thoat."; exit 0 ;;
esac
echo ""
echo "Xong. File ra: FreeFire_bypass.ipa (ky lai bang ESign / Sideloadly)"
read -r
