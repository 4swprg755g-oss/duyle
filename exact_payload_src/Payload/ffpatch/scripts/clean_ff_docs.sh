#!/bin/bash
# clean_ff_docs.sh - don log / db dau vet cua Free Fire trong Documents
# Chay tren may DA JAILBREAK (NewTerm / Filza terminal), can root.
# Tren may thuong khong chay duoc - dung Filza/Files sua tay.
#
# Dung:
#   bash clean_ff_docs.sh            # backup + lam sach
#   bash clean_ff_docs.sh --dry     # chi xem, khong dong vao
#   bash clean_ff_docs.sh --restore <thu_muc_backup>
#
# Nguyen tac: BACKUP truoc, chi TRUNCATE (giu file rong) - khong xoa file,
# de game khong crash vi thieu file.

set -u

DRY=0
RESTORE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --dry|--dry-run|-n) DRY=1; shift ;;
    --restore) RESTORE="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "[!] tham so la: $1"; shift ;;
  esac
done

red()  { printf '\033[31m%s\033[0m\n' "$*"; }
grn()  { printf '\033[32m%s\033[0m\n' "$*"; }
ylw()  { printf '\033[33m%s\033[0m\n' "$*"; }

# ---------------------------------------------------------------- restore
if [ -n "$RESTORE" ]; then
  [ -d "$RESTORE" ] || { red "[!] khong thay thu muc backup: $RESTORE"; exit 1; }
  DOCS=$(cat "$RESTORE/.ff_docs_path" 2>/dev/null || true)
  [ -n "$DOCS" ] && [ -d "$DOCS" ] || { red "[!] khong xac dinh duoc thu muc Documents"; exit 1; }
  echo "[+] khoi phuc -> $DOCS"
  for f in "$RESTORE"/*; do
    b=$(basename "$f")
    [ "$b" = ".ff_docs_path" ] && continue
    if [ "$DRY" = "1" ]; then echo "    (dry) copy $b"; else
      cp -Rp "$f" "$DOCS/$b" && echo "    restore $b"
    fi
  done
  grn "[+] xong"
  exit 0
fi

# ---------------------------------------------------------------- tim Documents
find_docs() {
  local meta
  for meta in /var/mobile/Containers/Data/Application/*/.com.apple.mobile_container_manager.metadata.plist; do
    [ -f "$meta" ] || continue
    if grep -qa "com.dts.freefireth" "$meta" 2>/dev/null; then
      local d
      d="$(dirname "$meta")/Documents"
      [ -d "$d" ] && { echo "$d"; return 0; }
    fi
  done
  return 1
}

DOCS="$(find_docs || true)"

if [ -z "$DOCS" ]; then
  # fallback: do tim theo ten file dac trung
  for d in /var/mobile/Containers/Data/Application/*/Documents; do
    [ -d "$d" ] || continue
    if [ -f "$d/reportnew.db" ] || [ -f "$d/ffrtc_log.txt" ] || [ -f "$d/beeltalk_session.db" ]; then
      DOCS="$d"; break
    fi
  done
fi

if [ -z "$DOCS" ]; then
  red "[!] Khong tim thay Documents cua Free Fire."
  echo "    - Chac chan may da jailbreak va ban dang chay bang root"
  echo "    - Hoac mo Filza -> App Manager -> Free Fire -> Documents de tu tim"
  exit 1
fi

grn "[+] Documents: $DOCS"

TS=$(date +%Y%m%d_%H%M%S)
OUT="/var/mobile/ff_docs_backup_$TS"

# ---------------------------------------------------------------- danh sach
# giu nguyen ten that trong Documents cua FF
TARGETS="
reportnew.db
beeltalk_session.db
ffrtc_log.txt
ff_magicvoice_engine_log.txt
game_sound_config
ShaderStripSettings
"

echo ""
echo "== Trang thai =="
FOUND=0
for f in $TARGETS; do
  if [ -f "$DOCS/$f" ]; then
    sz=$(wc -c < "$DOCS/$f" 2>/dev/null | tr -d ' ')
    printf "   %-38s %10s bytes\n" "$f" "$sz"
    FOUND=$((FOUND+1))
  fi
done
[ -d "$DOCS/record" ] && { echo "   record/ (thu muc log phien)"; FOUND=$((FOUND+1)); }

if [ "$FOUND" = "0" ]; then
  ylw "[!] Khong co file nao trong danh sach - app chua chay lan nao, hoac ten file da doi."
  echo "    Xem co gi trong Documents:"
  ls -la "$DOCS" 2>/dev/null | sed 's/^/      /'
  exit 0
fi

if [ "$DRY" = "1" ]; then
  echo ""
  ylw "[dry] Khong thay doi gi. Bo --dry de lam that."
  exit 0
fi

# ---------------------------------------------------------------- backup
mkdir -p "$OUT" || { red "[!] khong tao duoc $OUT"; exit 1; }
echo "$DOCS" > "$OUT/.ff_docs_path"
grn "[+] Backup -> $OUT"

for f in $TARGETS; do
  if [ -f "$DOCS/$f" ]; then
    cp -p "$DOCS/$f" "$OUT/$f" 2>/dev/null && echo "    backup $f"
  fi
done
if [ -d "$DOCS/record" ]; then
  cp -Rp "$DOCS/record" "$OUT/record" 2>/dev/null && echo "    backup record/"
fi

# ---------------------------------------------------------------- lam sach
echo ""
echo "== Lam sach (truncate, giu file) =="
for f in $TARGETS; do
  if [ -f "$DOCS/$f" ]; then
    : > "$DOCS/$f" && echo "    clean  $f"
  fi
done

if [ -d "$DOCS/record" ]; then
  # chi xoa noi dung ben trong, giu thu muc
  rm -rf "$DOCS/record"/* 2>/dev/null
  echo "    clean  record/*"
fi

# tra quyen cho app ghi tiep
APP_UID=$(stat -c %u "$DOCS" 2>/dev/null || echo "")
if [ -n "$APP_UID" ]; then
  chown -R "$APP_UID" "$DOCS" 2>/dev/null || true
fi

echo ""
grn "[+] Xong. Backup: $OUT"
echo "    Khoi phuc: bash $0 --restore $OUT"
echo "    Luu y: xoa log chi chong duoc may cai check doc file."
echo "           Check runtime (aim/speed/damage) thi phai dung ban IPA da vá."
