#!/bin/bash
# chay tren may iOS da jailbreak (NewTerm / Filza script) - can quyen root
# muc dich: backup + lam sach cac file FF ghi lai dau vet trong Documents
# khong dung pkill/killall, chi dung lenh file

set -u
UID_NOW=$(date +%Y%m%d_%H%M%S)
OUT="/var/mobile/ff_backup_$UID_NOW"

# tim thu muc Documents cua FF
CANDIDATES=(
  "/var/mobile/Containers/Data/Application"
)

DOCS=""
for base in "${CANDIDATES[@]}"; do
  for d in "$base"/*/Documents; do
    [ -d "$d" ] || continue
    if [ -f "$d/reportnew.db" ] || [ -f "$d/ffrtc_log.txt" ] || [ -d "$d/Workshop" ]; then
      DOCS="$d"
      break 2
    fi
  done
done

if [ -z "$DOCS" ]; then
  echo "[!] khong tim thay Documents cua FF. Chay lai bang root, hoac tu tim bang Filza."
  exit 1
fi

echo "[+] Documents: $DOCS"
mkdir -p "$OUT"
echo "[+] backup -> $OUT"

for f in reportnew.db beeltalk_session.db ffrttc_log.txt ff_magicvoice_engine_log.txt game_sound_config ShaderStripSettings; do
  if [ -f "$DOCS/$f" ]; then
    cp -p "$DOCS/$f" "$OUT/$f" 2>/dev/null && echo "    backup $f"
  fi
done

# lam sach: truncate giu file ton tai, game khong crash vi thieu file
for f in reportnew.db ffrttc_log.txt ff_magicvoice_engine_log.txt beeltalk_session.db; do
  if [ -f "$DOCS/$f" ]; then
    : > "$DOCS/$f" && echo "    clean  $f"
  fi
done

# xoa folder record (log phien) neu co
if [ -d "$DOCS/record" ]; then
  cp -R "$DOCS/record" "$OUT/record" 2>/dev/null
  rm -rf "$DOCS/record"
  echo "    clean  record/"
fi

# quyen ghi lai cho app
APP_UID=$(stat -c %u "$DOCS" 2>/dev/null)
[ -n "$APP_UID" ] && chown -R "$APP_UID" "$DOCS" 2>/dev/null

echo "[+] xong. Backup nam o $OUT (muon khoi phuc thi copy nguoc lai)"
