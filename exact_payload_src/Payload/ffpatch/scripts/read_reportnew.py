#!/usr/bin/env python3
# read_reportnew.py - doc reportnew.db / beeltalk_session.db cua Free Fire
#
# Dung:
#   python3 read_reportnew.py reportnew.db
#   python3 read_reportnew.py reportnew.db --limit 1000 --dump-sql
#   python3 read_reportnew.py *.db
#
# Chi doc (mode=ro), khong bao gio ghi vao file goc.

import argparse
import os
import sqlite3
import sys


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return "%.2f %s" % (n, u) if u != "B" else "%d B" % n
        n /= 1024.0


def dump(path, limit=200, show_sql=False):
    print("=" * 70)
    print("FILE : %s" % path)
    if not os.path.exists(path):
        print("[!] khong co file nay")
        return
    size = os.path.getsize(path)
    print("SIZE : %s (%d bytes)" % (human(size), size))
    if size == 0:
        print("[!] file rong (da bi truncate / chua ghi lan nao)")
        return

    with open(path, "rb") as f:
        head = f.read(16)
    print("HEAD : %s" % head.hex(" "))

    if head.startswith(b"SQLite format 3"):
        print("TYPE : SQLite")
    elif head.startswith(b"bplist"):
        print("TYPE : binary plist (khong phai SQLite)")
        _print_plist(path)
        return
    else:
        print("TYPE : khong nhan dang duoc (co the la file ma hoa / JSON / txt)")
        _hex_preview(path)
        return

    uri = "file:%s?mode=ro&immutable=1" % path.replace("?", "%3f").replace("#", "%23")
    try:
        con = sqlite3.connect(uri, uri=True, timeout=5)
    except sqlite3.Error as e:
        print("[!] khong mo duoc: %s" % e)
        return

    try:
        cur = con.cursor()
        cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = cur.fetchall()
        if not tables:
            print("[!] khong co table nao")
            return

        total = 0
        for name, sql in tables:
            print("")
            print("--- TABLE: %s" % name)
            if show_sql and sql:
                print("    SQL: %s" % " ".join(sql.split()))
            try:
                cur.execute('SELECT COUNT(*) FROM "%s"' % name)
                cnt = cur.fetchone()[0]
            except sqlite3.Error as e:
                print("    [!] khong dem duoc: %s" % e)
                continue
            total += cnt
            print("    rows: %d" % cnt)
            try:
                cur.execute('SELECT * FROM "%s" LIMIT %d' % (name, limit))
                cols = [d[0] for d in cur.description]
                print("    " + " | ".join(cols))
                for r in cur.fetchall():
                    print("    " + " | ".join("" if v is None else str(v) for v in r))
                if cnt > limit:
                    print("    ... (con %d dong, dung --limit de xem them)" % (cnt - limit))
            except sqlite3.Error as e:
                print("    [!] loi doc: %s" % e)
        print("")
        print("TONG : %d dong trong %d bang" % (total, len(tables)))
    finally:
        con.close()


def _print_plist(path):
    try:
        import plistlib
        with open(path, "rb") as f:
            d = plistlib.load(f)
        import pprint
        pprint.pprint(d, width=100)
    except Exception as e:
        print("[!] doc plist loi: %s" % e)
        _hex_preview(path)


def _hex_preview(path, n=256):
    with open(path, "rb") as f:
        data = f.read(n)
    print("")
    print("--- hex %d byte dau ---" % len(data))
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        hexs = " ".join("%02x" % b for b in chunk)
        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("  %08x  %-47s  %s" % (i, hexs, txt))
    if os.path.getsize(path) > n:
        print("  ... (con nua)")


def main():
    ap = argparse.ArgumentParser(description="Doc file db/log cua Free Fire (chi doc)")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--limit", type=int, default=200, help="so dong toi da moi bang (mac dinh 200)")
    ap.add_argument("--dump-sql", action="store_true", help="in ca cau lenh CREATE TABLE")
    a = ap.parse_args()
    for p in a.files:
        dump(p, limit=a.limit, show_sql=a.dump_sql)
    return 0


if __name__ == "__main__":
    sys.exit(main())
