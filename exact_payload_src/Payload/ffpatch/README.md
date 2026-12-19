# ffpatch — Bypass anti-cheat Free Fire (iOS) KHÔNG dùng dylib

Công cụ **vá thẳng vào binary Mach-O** của Free Fire. Không tweak, không inject dylib,
không cần jailbreak, không cần Mac. Chạy được trên Windows / macOS / Linux, và cả trên
iPhone (a-Shell / Pythonista) nếu bạn muốn vá ngay trên máy.

Cài xong chỉ cần **ký lại bằng ESign / Sideloadly / TrollStore** là vào được.

---

## 1. Vì sao lần trước lỗi "Không tìm thấy tệp .app"

File `ff_ios_bypass.ipa` (11.56 KB) lần trước thật ra là **source của tweak bị đổi đuôi
thành .ipa** — bên trong chỉ có `Tweak.x`, `Makefile`, `control`, không có thư mục
`Payload/xxx.app` nên ESign không thể cài. Không phải lỗi máy bạn.

Bản này khác hẳn: đầu vào là **IPA gốc của Free Fire**, đầu ra là **IPA đã vá, đúng cấu
trúc `Payload/*.app`**, ký lại là cài được.

---

## 2. Yêu cầu bắt buộc

| Mục | Yêu cầu |
|---|---|
| Python | 3.7 trở lên (chỉ dùng thư viện chuẩn, không cần pip install gì) |
| IPA đầu vào | **IPA đã giải mã** (cryptid = 0) |
| Ký | ESign / Sideloadly / TrollStore / chứng chỉ dev của bạn |

**IPA tải từ App Store KHÔNG vá được** — nó bị mã hoá (FairPlay), phần `__text` toàn
byte rác, vá vào là app chết ngay. Tool sẽ tự kiểm tra và báo `cryptid=1` rồi dừng, không
bao giờ ghi ra file hỏng.

Lấy IPA giải mã bằng 1 trong các cách:
- Máy jailbreak: `bagbak com.dts.freefireth` hoặc `frida-ios-dump`
- Nguồn IPA decrypted sẵn (tên thường có chữ `decrypted`, `dec`, `cracked`) — nhớ chọn
  đúng bản Free Fire **VN** đang chơi

---

## 3. Dùng trong 3 bước

### Bước 1 — Xem binary có vá được không

```bash
python3 ffpatch.py info FreeFire.ipa
```

Ra kiểu này là ổn:

```
App bundle   : FreeFire.app
Executable   : FreeFire
Kien truc    : arm64 (cputype=0x100000c)
Ma hoa       : khong (cryptid=0) -> patch duoc
```

Nếu ra `cryptid=1` → tìm bản IPA giải mã khác, đừng cố.

### Bước 2 — Vá

```bash
# vá bộ mặc định (ẩn jailbreak + ẩn hook/frida + ẩn debugger)
python3 ffpatch.py patch FreeFire.ipa -o FreeFire_bypass.ipa

# kèm luôn phần check file log / db trong Documents (nhạy hơn, xem mục 6)
python3 ffpatch.py patch FreeFire.ipa -o FreeFire_bypass.ipa --include-opt-in

# chỉ vá đúng 1 cái cho dễ test
python3 ffpatch.py patch FreeFire.ipa -o FreeFire_bypass.ipa --only jb_cydia

# xem trước, không ghi file
python3 ffpatch.py patch FreeFire.ipa -o x.ipa --dry-run
```

Kết quả mẫu:

```
== Ap dung 14 patch ==
  [OK ] jb_cydia           Chan phat hien may jailbreak (duong dan Cydia)    1 ham
  [OK ] dbg_frida          Chan phat hien Frida (chu thuong)                  2 ham
  [-- ] jb_sileo           Chan phat hien Sileo                    khong thay tham chieu
...
== 6/14 patch ap dung duoc ==
Da tao: FreeFire_bypass.ipa
```

`[--]` = build này không có chuỗi đó (bình thường, FF hay đổi tên hàm/chuỗi).
`[OK]` mới là đã vá.

### Bước 3 — Ký lại rồi cài

Binary đã bị sửa → chữ ký cũ mất hiệu lực, **bắt buộc ký lại**:

- **ESign / Feather / Scarlet**: Import `FreeFire_bypass.ipa` → Sign → chọn cert → Install
- **Sideloadly (PC)**: kéo file vào → nhập Apple ID → Start
- **TrollStore** (máy có TrollStore): mở file bằng TrollStore → Install

---

## 4. Danh sách patch có sẵn

Xem đầy đủ: `python3 ffpatch.py list`

**Nhóm mặc định (an toàn, ít gây lỗi game):**

| ID | Tác dụng |
|---|---|
| `jb_cydia` | Ẩn `/Applications/Cydia.app` |
| `jb_dpkg` | Ẩn `/var/lib/dpkg/status` |
| `jb_sshd` | Ẩn `/usr/sbin/sshd` |
| `jb_bash` | Ẩn `/bin/bash` |
| `jb_sileo` | Ẩn Sileo |
| `jb_trollstore` | Ẩn TrollStore |
| `hk_substrate` | Ẩn Substrate (Cydia Substrate / Substitute) |
| `hk_substitute` | Ẩn Substitute |
| `hk_ellekit` | Ẩn ElleKit |
| `hk_libhooker` | Ẩn libhooker |
| `dbg_frida` | Ẩn `frida` |
| `dbg_frida_cap` | Ẩn `Frida` |
| `dbg_cycript` | Ẩn Cycript |
| `dbg_gdb` | Ẩn gdb |

**Nhóm opt-in (`--include-opt-in`) — chỉ bật khi thật sự cần:**

| ID | Tác dụng | Lưu ý |
|---|---|---|
| `ff_log_rtc` | Bỏ qua check `ffrtc_log.txt` | Có thể ảnh hưởng phần voice/chat |
| `ff_log_voice` | Bỏ qua check `ff_magicvoice_engine_log.txt` | |
| `ff_db_report` | Bỏ qua check `reportnew.db` | Đây là file report/ban — vá cái này chỉ để game không đọc, **không xoá được lịch sử đã bị gắn cờ** |
| `ff_db_beel` | Bỏ qua check `beeltalk_session.db` | |

> Cách vá: tìm chuỗi trong binary → tìm lệnh `ADRP+ADD` trỏ tới chuỗi đó → lùi về đầu
> hàm → ghi đè 8 byte đầu bằng `mov w0, #0 ; ret`. Tức là hàm check "trả về 0 = không
> phát hiện gì". Kích thước file không đổi, không dịch offset, không hỏng code chữ ký.

---

## 5. FF update thì làm sao (tự thêm patch)

FF đổi build là offset đổi, nhưng **cách tìm thì không đổi**. Tool có sẵn lệnh `scan`:

```bash
python3 ffpatch.py scan FreeFire.ipa --string Cydia --string frida --string reportnew.db
```

Ra:

```
== "frida" ==
   so lan xuat hien trong file : 4
   so tham chieu (ADRP+ADD)   : 2
     xref @ vm 0x104a2b1c0  -> func 0x104a2b180 (file off 0x4a2b180)
```

Muốn vá đúng chỗ đó thì tạo file `my_patch.json`:

```json
{
  "patches": [
    {
      "id": "my_patch_1",
      "kind": "bytes",
      "desc": "Vá tay sau khi update",
      "pattern": "1F 20 03 D5 ?? ?? ?? ??",
      "replace": "00 00 80 52 C0 03 5F D6"
    }
  ]
}
```

rồi:

```bash
python3 ffpatch.py patch FreeFire.ipa -o out.ipa --only my_patch_1 --patches my_patch.json
```

- `??` = byte bất kỳ (wildcard)
- `pattern` lấy từ 8–16 byte quanh địa chỉ vừa `scan` ra (dùng Hex Fiend / HxD mở binary
  tại `file off` đó)
- `replace` phải **cùng độ dài** với `pattern`

---

## 6. Chạy ngay trên iPhone (không cần PC)

Cài **a-Shell** (App Store, miễn phí) → mở a-Shell:

```bash
cd ~/Documents
pickFolder          # chọn thư mục có FreeFire.ipa
python3 ffpatch.py info FreeFire.ipa
python3 ffpatch.py patch FreeFire.ipa -o FF_bypass.ipa
```

Sau đó mở ESign → import `FF_bypass.ipa` → Sign.

Trên **Pythonista** cũng chạy được (cùng cú pháp, file nằm trong app Documents).

---

## 7. Dọn log trước khi vào trận

```bash
bash scripts/clean_ff_docs.sh
```

Script này **backup rồi truncate** (giữ file rỗng, không xoá) các file trong
`Documents/` của FF: `ffrtc_log.txt`, `ff_magicvoice_engine_log.txt`, `reportnew.db`,
`beeltalk_session.db`. Giữ file để game không crash vì thiếu file.

Trên iPhone không chạy được shell script thì làm tay: Files → On My iPhone → Free Fire →
sửa từng file thành rỗng, hoặc dùng Filza.

Đọc nội dung `reportnew.db` (xem máy bị gắn cờ vì gì):

```bash
python3 scripts/read_reportnew.py reportnew.db
```

---

## 8. Những chỗ dễ bị kick và cách xử

| Hiện tượng | Nguyên nhân | Xử lý |
|---|---|---|
| Cài báo "Không tìm thấy tệp .app" | File .ipa không có `Payload/*.app` | Dùng đúng file IPA gốc, không đổi đuôi zip thành ipa |
| Mở app văng ngay | IPA chưa giải mã (cryptid=1), hoặc ký sai | `info` kiểm tra cryptid, ký lại bằng cert khác |
| Vào trận bị kick | Check runtime (memory/aim/speed) | Xem mục 9 |
| Báo "môi trường bất thường" | App có integrity check trên binary | Đúng, đã vá binary thì phải chấp nhận; thêm patch `bytes` cho hàm check đó |
| Vá xong app đen màn hình | Ghi đè sai chỗ (pattern lệch) | `--dry-run` trước, `--only` từng cái một để khoanh vùng |

---

## 9. Cảnh báo thật lòng (đọc 1 lần cho biết)

- Công cụ này **chỉ ẩn dấu vết môi trường** (jailbreak / hook / debugger / file log).
  Nó **không** làm bạn bất tử, và **không** chống được check runtime kiểu
  "đạn bay xuyên tường", "tốc độ chạy", "aim tự bám đầu".
- Bật **aura kill + stun move** là loại bị flag nặng nhất, đừng bật cùng lúc aim + speed.
- Mỗi ván bật **1 chức năng** để biết cái nào sinh cờ.
- Acc đã dính cờ thì đổi acc khác test, acc cũ nghỉ một thời gian.
- Tốc độ để ≤ 1.3x, jump đừng x2.

---

## 10. Cấu trúc project

```
ffpatch/
├── ffpatch.py                  # tool chính (info / scan / patch / list)
├── README.md                   # file này
├── scripts/
│   ├── clean_ff_docs.sh        # dọn log Documents của FF
│   └── read_reportnew.py       # đọc reportnew.db
└── tests/
    └── make_test_ipa.py        # tạo IPA giả để test tool (không phải sản phẩm)
```

Test lại tool sau khi sửa:

```bash
python3 tests/make_test_ipa.py /tmp/t.ipa
python3 ffpatch.py info  /tmp/t.ipa
python3 ffpatch.py patch /tmp/t.ipa -o /tmp/out.ipa
```

Kết quả đúng: `[OK] jb_cydia ... 1 ham` và tạo ra `/tmp/out.ipa` cài được về cấu trúc.
