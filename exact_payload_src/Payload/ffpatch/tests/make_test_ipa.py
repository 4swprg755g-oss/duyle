#!/usr/bin/env python3
"""Tao IPA gia (Mach-O arm64 that) de test ffpatch. Dung de kiem tra tool, khong phai san pham."""
import os
import struct
import sys
import zipfile

VM = 0x100000000
TEXT_OFF = 0x1000
TEXT_SIZE = 0x1000
CSTR_OFF = 0x2000
CSTR = b"/Applications/Cydia.app\x00frida\x00reportnew.db\x00"


def build_binary(cryptid=0):
    total = CSTR_OFF + 0x1000
    data = bytearray(total)

    # --- load commands
    cmds = bytearray()

    # LC_SEGMENT_64 __TEXT
    nsects = 2
    seg = struct.pack("<II", 0x19, 8 + 64 + nsects * 80) + struct.pack(
        "<16sQQQQIIII", b"__TEXT", VM, total, 0, total, 7, 5, nsects, 0)
    sect_text = struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT",
                            VM + TEXT_OFF, TEXT_SIZE, TEXT_OFF, 4, 0, 0, 0x80000400, 0, 0, 0)
    sect_cstr = struct.pack("<16s16sQQIIIIIIII", b"__cstring", b"__TEXT",
                            VM + CSTR_OFF, 0x100, CSTR_OFF, 0, 0, 0, 2, 0, 0, 0)
    cmds += seg + sect_text + sect_cstr

    # LC_ENCRYPTION_INFO_64
    cmds += struct.pack("<IIIIII", 0x2C, 24, TEXT_OFF, TEXT_SIZE, cryptid, 0)

    hdr = struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 2, 2, len(cmds), 0, 0)
    data[0:len(hdr)] = hdr
    data[len(hdr):len(hdr) + len(cmds)] = cmds

    # --- code tai TEXT_OFF
    words = [
        0xA9BF7BFD,  # stp x29, x30, [sp, #-0x10]!
        0x910003FD,  # mov x29, sp
        0xB0000000,  # adrp x0, page(cstring)
        0x91000000,  # add x0, x0, #0
        0xD503201F,  # nop
        0xD65F03C0,  # ret
    ]
    off = TEXT_OFF
    for w in words:
        struct.pack_into("<I", data, off, w)
        off += 4

    data[CSTR_OFF:CSTR_OFF + len(CSTR)] = CSTR
    return bytes(data)


def build_ipa(path, cryptid=0):
    binary = build_binary(cryptid)
    app = "Payload/FreeFire.app"
    plist = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
             '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">'
             '<plist version="1.0"><dict>'
             '<key>CFBundleExecutable</key><string>FreeFire</string>'
             '<key>CFBundleIdentifier</key><string>com.dts.freefireth</string>'
             '</dict></plist>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(app + "/Info.plist", plist)
        z.writestr(app + "/FreeFire", binary)
    return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "test.ipa"
    build_ipa(out)
    print("ok", out, os.path.getsize(out))
