#!/usr/bin/env python3
# ffpatch - Free Fire iOS anti-cheat bypass patcher (binary patch, NO dylib)
# Chi dung thu vien chuan cua Python 3 (chay duoc ca tren Windows / macOS / Linux / a-Shell tren iPhone)
#
# Cach dung co ban:
#   python3 ffpatch.py info     FreeFire.ipa
#   python3 ffpatch.py scan     FreeFire.ipa --string Cydia --string frida
#   python3 ffpatch.py patch    FreeFire.ipa -o FreeFire_bypass.ipa
#   python3 ffpatch.py patch    FreeFire.ipa -o out.ipa --only jb_cydia --only dbg_ptrace
#
# Nguyen ly: khong chen dylib, khong hook runtime. Tim tham so (string) -> tim ma lenh
# ADRP/ADD tham chieu toi no -> lui ve dau ham -> ghi de 8 byte dau ham bang
# "mov w0, #0 ; ret" (tra ve 0 = khong phat hien gi). Kich thuoc file khong doi.

import argparse
import json
import os
import shutil
import struct
import sys
import tempfile
import zipfile

# ----------------------------------------------------------------------------
# Mach-O constants
# ----------------------------------------------------------------------------
MH_MAGIC = 0xFEEDFACE
MH_MAGIC_64 = 0xFEEDFACF
FAT_MAGIC = 0xCAFEBABE
FAT_MAGIC_64 = 0xCAFEBABF
MH_CIGAM = 0xCEFAEDFE
MH_CIGAM_64 = 0xCFFAEDFE
FAT_CIGAM = 0xBEBAFECA
FAT_CIGAM_64 = 0xBFBAFECA

LC_SEGMENT = 0x01
LC_SEGMENT_64 = 0x19
LC_CODE_SIGNATURE = 0x1D
LC_ENCRYPTION_INFO = 0x21
LC_ENCRYPTION_INFO_64 = 0x2C

CPU_ARCH_ABI64 = 0x01000000
CPU_TYPE_ARM = 12
CPU_TYPE_ARM64 = 12 | CPU_ARCH_ABI64

# arm64 bytes
MOV_W0_0 = b"\x00\x00\x80\x52"   # mov w0, #0
RET = b"\xc0\x03\x5f\xd6"        # ret

# prologue / function start markers (dung de lui ve dau ham)
PROLOGUES = [
    b"\xfd\x7b\xbf\xa9",  # stp x29, x30, [sp, #-0x10]!
    b"\xfd\x7b\xbc\xa9",  # stp x29, x30, [sp, #-0x40]!
    b"\x3f\x23\x03\xd5",  # pacibsp
    b"\x7f\x23\x03\xd5",  # pacibsp (bien the)
    b"\x5f\x24\x03\xd5",  # bti
]


class PatchError(Exception):
    pass


# ----------------------------------------------------------------------------
# Mach-O parsing
# ----------------------------------------------------------------------------
class Section(object):
    def __init__(self, name, segname, addr, size, offset):
        self.name = name
        self.segname = segname
        self.addr = addr
        self.size = size
        self.offset = offset

    def __repr__(self):
        return "<%s,%s addr=0x%x size=0x%x off=0x%x>" % (
            self.segname, self.name, self.addr, self.size, self.offset)


class Segment(object):
    def __init__(self, name, vmaddr, vmsize, fileoff, filesize, sections):
        self.name = name
        self.vmaddr = vmaddr
        self.vmsize = vmsize
        self.fileoff = fileoff
        self.filesize = filesize
        self.sections = sections

    def __repr__(self):
        return "<seg %s vm=0x%x+0x%x file=0x%x+0x%x>" % (
            self.name, self.vmaddr, self.vmsize, self.fileoff, self.filesize)


class MachOSlice(object):
    """Mot slice arm64 (thin) trong file. data la bytes cua ca file chua slice."""

    def __init__(self, data, base=0, size=None, label=""):
        self.data = data
        self.base = base                     # offset cua slice trong file goc
        self.size = size if size is not None else len(data) - base
        self.label = label
        self.segments = []
        self.cryptid = 0
        self.cputype = 0
        self.cpusubtype = 0
        self.filetype = 0
        self.ncmds = 0
        self._parse()

    # -- helpers
    def u32(self, off):
        return struct.unpack_from("<I", self.data, self.base + off)[0]

    def _parse(self):
        b = self.base
        magic = struct.unpack_from("<I", self.data, b)[0]
        if magic not in (MH_MAGIC_64, MH_MAGIC):
            raise PatchError("Khong phai Mach-O (magic=0x%08x)" % magic)
        if magic == MH_MAGIC:
            raise PatchError("Day la Mach-O 32-bit, tool nay chi ho tro arm64")
        (_, self.cputype, self.cpusubtype, self.filetype,
         self.ncmds, sizeofcmds, flags, _res) = struct.unpack_from("<IIIIIIII", self.data, b)
        if self.cputype != CPU_TYPE_ARM64:
            raise PatchError("Slice khong phai arm64 (cputype=0x%x)" % self.cputype)

        off = 32
        for _ in range(self.ncmds):
            cmd, cmdsize = struct.unpack_from("<II", self.data, b + off)
            if cmdsize < 8:
                raise PatchError("load command hong (cmdsize=%d)" % cmdsize)
            if cmd == LC_SEGMENT_64:
                (segname, vmaddr, vmsize, fileoff, filesize,
                 maxprot, initprot, nsects, segflags) = struct.unpack_from(
                    "<16sQQQQIIII", self.data, b + off + 8)
                segname = _cstr(segname)
                sects = []
                soff = off + 8 + 64
                for _s in range(nsects):
                    (sectname, ssegname, saddr, ssize,
                     sfileoff, salign, sreloff, snreloc,
                     sflags, sr1, sr2, sr3) = struct.unpack_from(
                        "<16s16sQQIIIIIIII", self.data, b + soff)
                    sects.append(Section(_cstr(sectname), _cstr(ssegname),
                                         saddr, ssize, sfileoff))
                    soff += 80
                self.segments.append(Segment(segname, vmaddr, vmsize,
                                             fileoff, filesize, sects))
            elif cmd in (LC_ENCRYPTION_INFO, LC_ENCRYPTION_INFO_64):
                _cryptoff, _cryptsize, cryptid = struct.unpack_from(
                    "<III", self.data, b + off + 8)
                self.cryptid = cryptid
            elif cmd == LC_CODE_SIGNATURE:
                pass
            off += cmdsize

    # -- address translation
    def vm_to_off(self, addr):
        for seg in self.segments:
            if seg.vmaddr <= addr < seg.vmaddr + seg.vmsize:
                delta = addr - seg.vmaddr
                if delta >= seg.filesize:
                    return None       # vung zero-fill, khong co trong file
                return seg.fileoff + delta
        return None

    def seg_of(self, addr):
        for seg in self.segments:
            if seg.vmaddr <= addr < seg.vmaddr + seg.vmsize:
                return seg
        return None

    def section(self, segname, sectname):
        for seg in self.segments:
            for s in seg.sections:
                if s.segname == segname and s.name == sectname:
                    return s
        return None

    # -- read / write bytes in file coords
    def read(self, off, n):
        return self.data[self.base + off:self.base + off + n]

    def write(self, off, buf):
        self.data[self.base + off:self.base + off + len(buf)] = buf

    def find_bytes(self, needle, start=0, end=None):
        """Tim trong phan __TEXT (file coords), tra ve list offset file."""
        text = self.section("__TEXT", "__text")
        seg_text = None
        for seg in self.segments:
            if seg.name == "__TEXT":
                seg_text = seg
                break
        if seg_text is None:
            raise PatchError("Khong tim thay segment __TEXT")
        s = seg_text.fileoff if start == 0 else start
        e = seg_text.fileoff + seg_text.filesize if end is None else end
        out = []
        hay = self.data[self.base + s:self.base + e]
        i = hay.find(needle)
        while i != -1:
            out.append(s + i)
            i = hay.find(needle, i + 1)
        return out


def _cstr(b):
    b = b.split(b"\x00", 1)[0]
    try:
        return b.decode("utf-8", "replace")
    except Exception:
        return repr(b)


# ----------------------------------------------------------------------------
# Fat / thin container
# ----------------------------------------------------------------------------
class MachOFile(object):
    """Boc file thanh cac slice arm64. Ghi lai nguyen ven cau truc fat."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = bytearray(f.read())
        self.slices = []
        self.fat = False
        self.fat64 = False
        self._parse()

    def _parse(self):
        magic = struct.unpack_from(">I", self.data, 0)[0]
        if magic in (FAT_MAGIC, FAT_MAGIC_64):
            self.fat = True
            self.fat64 = (magic == FAT_MAGIC_64)
            nfat = struct.unpack_from(">I", self.data, 4)[0]
            off = 8
            for idx in range(nfat):
                if self.fat64:
                    cputype, cpusub, offset, size, align, _r = struct.unpack_from(
                        ">IIQQII", self.data, off)
                    off += 32
                else:
                    cputype, cpusub, offset, size, align = struct.unpack_from(
                        ">IIIII", self.data, off)
                    off += 20
                if cputype == CPU_TYPE_ARM64:
                    self.slices.append(MachOSlice(self.data, offset, size,
                                                  label="fat[%d] arm64" % idx))
        else:
            self.slices.append(MachOSlice(self.data, 0, None, label="thin"))

    @property
    def arm64(self):
        if not self.slices:
            raise PatchError("Khong co slice arm64 trong binary")
        return self.slices[0]

    def save(self, path):
        with open(path, "wb") as f:
            f.write(bytes(self.data))


# ----------------------------------------------------------------------------
# arm64 decode-lite: tim xref toi string
# ----------------------------------------------------------------------------
def _sign_extend(v, bits):
    if v & (1 << (bits - 1)):
        v -= (1 << bits)
    return v


def decode_adrp(w, pc):
    if (w & 0x9F000000) != 0x90000000:
        return None
    immlo = (w >> 29) & 0x3
    immhi = (w >> 5) & 0x7FFFF
    imm = _sign_extend((immhi << 2) | immlo, 21)
    return (pc & ~0xFFF) + (imm << 12)


def decode_add_imm(w):
    # ADD (immediate) 64-bit, shift=0:  1001 0001 sh imm12 Rn Rd
    if (w & 0x7F200000) != 0x11000000:
        return None
    return (w >> 10) & 0xFFF


def decode_ldr_uimm(w):
    # LDR (unsigned offset) 64-bit: 1111 1001 01 imm12 Rn Rt
    if (w & 0xFFC00000) != 0xF9400000:
        return None
    return ((w >> 10) & 0xFFF) * 8


def find_string_xrefs(sl, needle, max_hits=64):
    """Tim cac cap ADRP + (ADD|LDR) tham chieu toi chuoi. Tra ve list (file_off, target_vm)."""
    text = sl.section("__TEXT", "__text")
    if text is None:
        raise PatchError("Khong co __text")
    hits = sl.find_bytes(needle)
    if not hits:
        return [], []
    # vmaddr cua tung hit
    targets = set()
    for h in hits:
        # tim section chua offset nay de doi ve vmaddr
        for seg in sl.segments:
            for s in seg.sections:
                if s.offset <= h < s.offset + s.size and s.size:
                    targets.add(s.addr + (h - s.offset))
                    break
    xrefs = []
    tstart = text.offset
    tend = text.offset + text.size
    tvm = text.addr
    # quet tung 4 byte trong __text
    buf = sl.read(tstart, text.size)
    n = len(buf) // 4
    addrs = {}
    for i in range(n):
        w = struct.unpack_from("<I", buf, i * 4)[0]
        pc = tvm + i * 4
        a = decode_adrp(w, pc)
        if a is not None:
            addrs[pc] = a
            continue
        if not addrs:
            continue
        # 2 lenh truoc do co the la adrp
        prev_pc = pc - 4
        page = addrs.get(prev_pc)
        if page is None:
            continue
        imm = decode_add_imm(w)
        if imm is not None:
            tgt = page + imm
            if tgt in targets:
                xrefs.append((tstart + (i - 1) * 4, tgt))
            continue
        imm = decode_ldr_uimm(w)
        if imm is not None:
            tgt = page + imm
            if tgt in targets:
                xrefs.append((tstart + (i - 1) * 4, tgt))
        if len(xrefs) >= max_hits:
            break
    return xrefs, sorted(targets)


def find_func_start(sl, file_off, back=0x2000, align=4):
    """Lui ve dau ham gan nhat (file coords)."""
    text = sl.section("__TEXT", "__text")
    lo = max(text.offset, file_off - back)
    o = file_off - (file_off % align)
    while o >= lo:
        chunk = sl.read(o, 4)
        if len(chunk) == 4 and chunk in PROLOGUES:
            return o
        o -= align
    return None


# ----------------------------------------------------------------------------
# Patch database
# ----------------------------------------------------------------------------
DEFAULT_PATCHES = [
    # ---- jailbreak / moi truong ----
    {"id": "jb_cydia",       "kind": "string_xref", "string": "/Applications/Cydia.app",
     "desc": "Chan phat hien may jailbreak (duong dan Cydia)"},
    {"id": "jb_dpkg",        "kind": "string_xref", "string": "/var/lib/dpkg/status",
     "desc": "Chan phat hien may jailbreak (dpkg)"},
    {"id": "jb_sshd",        "kind": "string_xref", "string": "/usr/sbin/sshd",
     "desc": "Chan phat hien sshd"},
    {"id": "jb_bash",        "kind": "string_xref", "string": "/bin/bash",
     "desc": "Chan phat hien shell jailbreak"},
    {"id": "jb_sileo",       "kind": "string_xref", "string": "Sileo",
     "desc": "Chan phat hien Sileo"},
    {"id": "jb_trollstore",  "kind": "string_xref", "string": "TrollStore",
     "desc": "Chan phat hien TrollStore"},
    # ---- hook / debug ----
    {"id": "hk_substrate",   "kind": "string_xref", "string": "Substrate",
     "desc": "Chan phat hien Substrate"},
    {"id": "hk_substitute",  "kind": "string_xref", "string": "Substitute",
     "desc": "Chan phat hien Substitute"},
    {"id": "hk_ellekit",     "kind": "string_xref", "string": "ElleKit",
     "desc": "Chan phat hien ElleKit"},
    {"id": "hk_libhooker",   "kind": "string_xref", "string": "libhooker",
     "desc": "Chan phat hien libhooker"},
    {"id": "dbg_frida",      "kind": "string_xref", "string": "frida",
     "desc": "Chan phat hien Frida (chu thuong)"},
    {"id": "dbg_frida_cap",  "kind": "string_xref", "string": "Frida",
     "desc": "Chan phat hien Frida (chu hoa)"},
    {"id": "dbg_cycript",    "kind": "string_xref", "string": "cycript",
     "desc": "Chan phat hien Cycript"},
    {"id": "dbg_gdb",        "kind": "string_xref", "string": "gdb",
     "desc": "Chan phat hien gdb"},
    # ---- file / log cua FF trong Documents (check tinh toan ven) ----
    {"id": "ff_log_rtc",    "kind": "string_xref", "string": "ffrtc_log.txt",
     "desc": "Chan check file log ffrtc_log.txt", "opt_in": True},
    {"id": "ff_log_voice",  "kind": "string_xref", "string": "ff_magicvoice_engine_log.txt",
     "desc": "Chan check file log ff_magicvoice_engine_log.txt", "opt_in": True},
    {"id": "ff_db_report",  "kind": "string_xref", "string": "reportnew.db",
     "desc": "Chan check reportnew.db", "opt_in": True},
    {"id": "ff_db_beel",    "kind": "string_xref", "string": "beeltalk_session.db",
     "desc": "Chan check beeltalk_session.db", "opt_in": True},
]

# patch kieu byte co dinh (dung khi biet offset chinh xac cho tung build FF)
# vi du: {"id": "custom_1", "kind": "bytes", "arch": "arm64",
#         "pattern": "1F 20 03 D5 ?? ?? ?? ??", "replace": "00 00 80 52 C0 03 5F D6",
#         "desc": "..."}


def parse_hex_pattern(s):
    out = []
    for tok in s.replace(",", " ").split():
        if tok in ("??", "?", "**"):
            out.append(None)
        else:
            out.append(int(tok, 16))
    return out


def find_pattern(sl, pat):
    """Tim pattern co wildcard trong __text. Tra ve list offset file."""
    if not pat:
        return []
    first = None
    for i, b in enumerate(pat):
        if b is not None:
            first = i
            break
    if first is None:
        return []
    text = sl.section("__TEXT", "__text")
    buf = sl.read(text.offset, text.size)
    needle = bytes([pat[first]])
    res = []
    i = buf.find(needle)
    while i != -1:
        start = i - first
        if start >= 0 and start + len(pat) <= len(buf):
            ok = True
            for k, b in enumerate(pat):
                if b is not None and buf[start + k] != b:
                    ok = False
                    break
            if ok:
                res.append(text.offset + start)
        i = buf.find(needle, i + 1)
    return res


# ----------------------------------------------------------------------------
# IPA handling
# ----------------------------------------------------------------------------
def find_app_dir(root):
    apps = []
    for dirpath, dirnames, filenames in os.walk(root):
        for d in list(dirnames):
            if d.endswith(".app"):
                apps.append(os.path.join(dirpath, d))
    if not apps:
        return None
    # chon .app lon nhat (tranh Framework/*.app)
    apps.sort(key=lambda p: _dir_size(p), reverse=True)
    for a in apps:
        if "Payload" in a.split(os.sep):
            return a
    return apps[0]


def _dir_size(p):
    total = 0
    for dirpath, _d, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total


def read_plist_executable(app_dir):
    """Doc CFBundleExecutable tu Info.plist (plist co the la binary)."""
    p = os.path.join(app_dir, "Info.plist")
    if not os.path.exists(p):
        raise PatchError("Khong co Info.plist trong %s" % app_dir)
    with open(p, "rb") as f:
        raw = f.read()
    if raw.startswith(b"bplist"):
        try:
            import plistlib
            d = plistlib.loads(raw)
            return d.get("CFBundleExecutable")
        except Exception:
            raise PatchError("Info.plist binary, khong doc duoc CFBundleExecutable")
    try:
        import plistlib
        d = plistlib.loads(raw)
        return d.get("CFBundleExecutable")
    except Exception:
        raise PatchError("Info.plist hong, khong doc duoc CFBundleExecutable")


def open_ipa(ipa_path):
    """Giai nen IPA ra thu muc tam, tra ve (tmpdir, app_dir)."""
    if not os.path.exists(ipa_path):
        raise PatchError("Khong thay file: %s" % ipa_path)
    if os.path.isdir(ipa_path):
        raise PatchError("Day la thu muc, hay tro toi file .ipa")
    tmp = tempfile.mkdtemp(prefix="ffpatch_")
    try:
        with zipfile.ZipFile(ipa_path) as z:
            bad = z.testzip()
            if bad:
                raise PatchError("IPA bi loi CRC o: %s" % bad)
            z.extractall(tmp)
    except zipfile.BadZipFile:
        raise PatchError("File nay khong phai IPA hop le (zip hong / bi doi duoi)")
    app = find_app_dir(tmp)
    if app is None:
        raise PatchError("Khong tim thay tep .app trong IPA "
                         "(IPA nay khong phai app that, chi la source/zip)")
    return tmp, app


def repack_ipa(tmpdir, out_path):
    """Dong goi lai IPA dung chuan: Payload/*.app, file thuc thi co quyen 755."""
    payload = os.path.join(tmpdir, "Payload")
    if not os.path.isdir(payload):
        raise PatchError("Thieu thu muc Payload")
    # dam bao quyen thuc thi
    for dirpath, _d, files in os.walk(payload):
        for f in files:
            fp = os.path.join(dirpath, f)
            try:
                mode = os.stat(fp).st_mode
                if not (mode & 0o111):
                    # chi set +x cho file nam truc tiep trong .app hoac Frameworks
                    os.chmod(fp, 0o755)
            except OSError:
                pass
    if os.path.exists(out_path):
        os.remove(out_path)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _dirnames, filenames in os.walk(payload):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                arc = os.path.relpath(fp, tmpdir).replace(os.sep, "/")
                z.write(fp, arc)
    return out_path


# ----------------------------------------------------------------------------
# Commands
# ----------------------------------------------------------------------------
def cmd_info(args):
    tmp, app = open_ipa(args.ipa)
    try:
        exe_name = read_plist_executable(app)
        exe = os.path.join(app, exe_name)
        if not os.path.exists(exe):
            raise PatchError("Khong thay binary thuc thi: %s" % exe_name)
        m = MachOFile(exe)
        sl = m.arm64
        print("App bundle   : %s" % os.path.basename(app))
        print("Executable   : %s" % exe_name)
        print("Container    : %s" % ("FAT (nhieu kien truc)" if m.fat else "thin"))
        print("Kien truc    : arm64 (cputype=0x%x)" % sl.cputype)
        print("Kich thuoc   : %.2f MB" % (os.path.getsize(exe) / 1048576.0))
        print("So segment   : %d" % len(sl.segments))
        txt = sl.section("__TEXT", "__text")
        if txt:
            print("__text       : vm=0x%x  size=0x%x" % (txt.addr, txt.size))
        if sl.cryptid:
            print("")
            print("!! CANH BAO: binary dang BI MA HOA (cryptid=%d)." % sl.cryptid)
            print("   App Store IPA khong va duoc. Ban phai dung ban da giai ma")
            print("   (bagbak / frida-ios-dump tu may jailbreak), roi moi patch.")
            return 2
        print("Ma hoa       : khong (cryptid=0) -> patch duoc")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _load_patch_list(args):
    patches = list(DEFAULT_PATCHES)
    if args.patches:
        with open(args.patches, "r", encoding="utf-8") as f:
            extra = json.load(f)
        if isinstance(extra, dict):
            extra = extra.get("patches", [])
        patches.extend(extra)
    return patches


def _apply_string_patch(sl, p, dry=False):
    needle = p["string"].encode("utf-8")
    xrefs, _targets = find_string_xrefs(sl, needle)
    if not xrefs:
        return 0, "khong thay tham chieu"
    done = 0
    for fo, _tgt in xrefs:
        fs = find_func_start(sl, fo)
        if fs is None:
            continue
        cur = sl.read(fs, 8)
        if cur == MOV_W0_0 + RET:
            done += 1
            continue
        if not dry:
            sl.write(fs, MOV_W0_0 + RET)
        done += 1
    return done, "%d ham" % done


def _apply_bytes_patch(sl, p, dry=False):
    pat = parse_hex_pattern(p["pattern"])
    rep = parse_hex_pattern(p["replace"])
    if len(rep) != len(pat):
        raise PatchError("patch %s: replace phai cung do dai pattern" % p.get("id"))
    offs = find_pattern(sl, pat)
    if p.get("nth") is not None:
        idx = p["nth"]
        offs = [offs[idx]] if len(offs) > idx else []
    if not offs:
        return 0, "khong khop pattern"
    for o in offs:
        cur = bytearray(sl.read(o, len(rep)))
        for i, b in enumerate(rep):
            if b is not None:
                cur[i] = b
        if not dry:
            sl.write(o, bytes(cur))
    return len(offs), "%d cho" % len(offs)


def cmd_patch(args):
    tmp, app = open_ipa(args.ipa)
    try:
        exe_name = read_plist_executable(app)
        exe = os.path.join(app, exe_name)
        if not os.path.exists(exe):
            raise PatchError("Khong thay binary thuc thi: %s" % exe_name)
        m = MachOFile(exe)
        sl = m.arm64
        if sl.cryptid:
            raise PatchError("Binary bi ma hoa (cryptid=%d). Hay dung ban da giai ma."
                             % sl.cryptid)

        patches = _load_patch_list(args)
        if args.include_opt_in:
            selected = patches
        elif args.only:
            want = set(args.only)
            selected = [p for p in patches if p.get("id") in want]
            missing = want - set(p.get("id") for p in selected)
            if missing:
                raise PatchError("Khong co patch id: %s" % ", ".join(sorted(missing)))
        else:
            selected = [p for p in patches if not p.get("opt_in")]

        applied = 0
        print("== Ap dung %d patch ==" % len(selected))
        for p in selected:
            kind = p.get("kind")
            try:
                if kind == "string_xref":
                    n, note = _apply_string_patch(sl, p, dry=args.dry_run)
                elif kind == "bytes":
                    n, note = _apply_bytes_patch(sl, p, dry=args.dry_run)
                else:
                    n, note = 0, "kind la"
            except PatchError as e:
                n, note = 0, "loi: %s" % e
            status = "OK " if n else "-- "
            if n:
                applied += 1
            print("  [%s] %-18s %-55s %s" % (status, p.get("id", "?"),
                                              p.get("desc", "")[:55], note))

        print("")
        print("== %d/%d patch ap dung duoc ==" % (applied, len(selected)))
        if applied == 0:
            print("Khong patch duoc cai nao: binary nay khac build, hoac da bi strip het chuoi.")
            print("Thu: python3 ffpatch.py scan <ipa> --string <tu khoa> de tim cho dung.")
            return 3

        if args.dry_run:
            print("(dry-run, khong ghi file)")
            return 0

        m.save(exe)
        os.chmod(exe, 0o755)
        out = os.path.abspath(args.output)
        repack_ipa(tmp, out)
        print("")
        print("Da tao: %s" % os.path.basename(out))
        print("Kich thuoc: %.2f MB" % (os.path.getsize(out) / 1048576.0))
        print("")
        print("Buoc tiep: ky lai bang ESign / Sideloadly / TrollStore roi cai.")
        print("(binary da bi sua nen chu ky cu mat hieu luc, bat buoc phai ky lai)")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_scan(args):
    tmp, app = open_ipa(args.ipa)
    try:
        exe_name = read_plist_executable(app)
        exe = os.path.join(app, exe_name)
        m = MachOFile(exe)
        sl = m.arm64
        print("Binary: %s  (%.2f MB)" % (exe_name, os.path.getsize(exe) / 1048576.0))
        for s in args.string:
            needle = s.encode("utf-8")
            xrefs, targets = find_string_xrefs(sl, needle)
            print("")
            print("== \"%s\" ==" % s)
            print("   so lan xuat hien trong file : %d" % len(sl.find_bytes(needle)))
            print("   so tham chieu (ADRP+ADD)   : %d" % len(xrefs))
            for fo, tgt in xrefs[:20]:
                fs = find_func_start(sl, fo)
                vm_x = next((seg.vmaddr + fo - seg.fileoff
                             for seg in sl.segments
                             if seg.fileoff <= fo < seg.fileoff + seg.filesize), 0)
                if fs is None:
                    print("     xref @ vm 0x%x  -> khong tim thay dau ham" % vm_x)
                else:
                    vm_f = next((seg.vmaddr + fs - seg.fileoff
                                 for seg in sl.segments
                                 if seg.fileoff <= fs < seg.fileoff + seg.filesize), 0)
                    print("     xref @ vm 0x%x  -> func 0x%x (file off 0x%x)"
                          % (vm_x, vm_f, fs))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="ffpatch",
        description="Free Fire iOS anti-cheat bypass - binary patch, khong dung dylib")
    sub = ap.add_subparsers(dest="cmd")

    p1 = sub.add_parser("info", help="Xem thong tin binary trong IPA")
    p1.add_argument("ipa")
    p1.set_defaults(func=cmd_info)

    p2 = sub.add_parser("patch", help="Vá binary va dong goi lai IPA")
    p2.add_argument("ipa")
    p2.add_argument("-o", "--output", default="FreeFire_bypass.ipa")
    p2.add_argument("--only", action="append", help="Chi ap dung patch co id nay")
    p2.add_argument("--include-opt-in", action="store_true",
                    help="Ap dung ca cac patch nhay cam (log/db cua FF)")
    p2.add_argument("--patches", help="File JSON patch tu them")
    p2.add_argument("--dry-run", action="store_true")
    p2.set_defaults(func=cmd_patch)

    p3 = sub.add_parser("scan", help="Tim cho co the vá (string -> xref -> dau ham)")
    p3.add_argument("ipa")
    p3.add_argument("--string", action="append", required=True)
    p3.set_defaults(func=cmd_scan)

    p4 = sub.add_parser("list", help="Liet ke patch co san")
    p4.set_defaults(func=lambda a: _cmd_list(a))

    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help()
        return 1
    try:
        return args.func(args)
    except PatchError as e:
        print("LOI: %s" % e)
        return 1


def _cmd_list(_args):
    print("%-20s %-10s %s" % ("ID", "LOAI", "MO TA"))
    for p in DEFAULT_PATCHES:
        print("%-20s %-10s %s%s" % (p["id"], p["kind"], p["desc"],
                                    "  [opt-in]" if p.get("opt_in") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
