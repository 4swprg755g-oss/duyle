#!/usr/bin/env python3
# doc reportnew.db / beeltalk_session.db tren PC
# usage: python3 read_reportnew.py <file.db>
import sqlite3, sys, os

def dump(path):
    if not os.path.exists(path):
        print("[!] khong co file:", path); return
    print("=" * 60)
    print("FILE:", path, os.path.getsize(path), "bytes")
    try:
        con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        cur = con.cursor()
        cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")
        tables = cur.fetchall()
        if not tables:
            print("[!] khong co table (co the file rong hoac da bi truncate)")
            return
        for name, sql in tables:
            print("\n--- TABLE:", name)
            print("   ", (sql or "").replace("\n", " "))
            try:
                cur.execute('SELECT * FROM "%s" LIMIT 200' % name)
                rows = cur.fetchall()
                cols = [d[0] for d in cur.description]
                print("   ", " | ".join(cols))
                for r in rows:
                    print("   ", " | ".join("" if v is None else str(v) for v in r))
                print("    rows:", len(rows))
            except Exception as e:
                print("   [!] loi doc table:", e)
        con.close()
    except Exception as e:
        print("[!] khong mo duoc db:", e)
        with open(path, "rb") as f:
            head = f.read(64)
        print("    header:", head[:32])

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python3 read_reportnew.py <file.db> [...]")
        sys.exit(1)
    for p in sys.argv[1:]:
        dump(p)
