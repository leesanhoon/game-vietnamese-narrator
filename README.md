# Game Vietnamese Narrator

Đọc phụ đề tiếng Việt trong **bất kỳ game nào** thành giọng nói, chạy **hoàn toàn offline** trên GPU.

Có công cụ tự dò vùng phụ đề, nên thêm game mới chỉ mất khoảng 1 phút. Cấu hình sẵn cho Red Dead Redemption 2.

![Python](https://img.shields.io/badge/python-3.11-blue) ![Platform](https://img.shields.io/badge/platform-Windows-lightgrey) ![License](https://img.shields.io/badge/license-MIT-green)

---

## Nó làm gì

Chụp vùng phụ đề trên màn hình → nhận dạng chữ (OCR) → đọc thành tiếng.

Không cần mạng, không cần API key, không tốn tiền. Không đụng vào file game, không inject gì — chỉ đọc pixel trên màn hình, nên không bị anti-cheat để ý.

**Số đo thực tế** (RTX 3080 Ti, 105 câu thoại trong lúc chơi):

| Chỉ số | Giá trị |
|---|---|
| Độ trễ từ lúc phụ đề hiện đến lúc nghe | **0.39s** (median) |
| p90 | 0.56s |
| Tỷ lệ dùng giọng offline | **100%** |
| Câu bị mất | 0 |

## Hai giọng offline — chọn trong config

| | **VieNeu** (`engine: "vieneu"`) | **ViFastTts** (`engine: "vifast"`) |
|---|---|---|
| Chạy trên | GPU (NVIDIA) | **CPU** |
| Tạo giọng, câu ngắn | ~300ms | **27ms** |
| Tạo giọng, câu dài 8s | ~780ms | **117ms** |
| Số giọng | **25** (nam + nữ, 3 miền) | 1 (nữ) |
| Độ tự nhiên | **Cao hơn** (model lớn) | Khá (6.1M tham số) |
| Tranh GPU với game | **Có** — nếu game ăn 97% GPU thì chậm 6-10s | Không |
| Cài đặt | Python + torch CUDA (~4GB) | **1 file .exe** (124MB) |
| Giấy phép giọng | CC BY-NC (phi thương mại) | CC BY-NC (phi thương mại) |

Số đo trên cùng máy, cùng câu thoại.

**Chọn cái nào:**
- **Máy không có GPU NVIDIA** → `vifast`, không có lựa chọn khác.
- **Có GPU nhưng game ăn hết** → `vifast` cho độ trễ ổn định, hoặc giới hạn FPS game rồi dùng `vieneu`.
- **GPU còn dư, muốn giọng hay nhất** → `vieneu`.

Đổi engine: sửa `"engine"` trong `config.json` rồi khởi động lại. `start.bat` tự bật đúng server.

---

## Dùng cho game khác

Không có gì gắn cứng với RDR2. Phần riêng của mỗi game chỉ gồm 3 thứ, đều nằm trong config:

| Thứ | Khai báo ở | Bắt buộc? |
|---|---|---|
| Vùng phụ đề trên màn hình | `ocr_capture` + `ocr_filter` | Có |
| Tên cơ chế riêng hay hiện trên HUD | `hud_terms` | Không |
| Cách đọc tên riêng tiếng Anh | `pron_file` | Không |

Mọi thứ còn lại — lọc HUD, ghép câu bị ngắt, chống đọc lặp, hàng đợi, tăng tốc khi dồn, dự phòng giọng — đều dùng chung cho mọi game.

### Thêm game mới

Mở game, vào cảnh **đang có phụ đề**, rồi:

```bash
.venv\Scripts\python.exe do_vung_sub.py 60
```

Cứ chơi bình thường 60 giây. Công cụ ghi lại mọi dòng chữ kèm tọa độ, tự tìm ra dải nào là phụ đề thoại (dựa trên: xuất hiện nhiều, căn giữa, chiều cao chữ đồng đều), rồi in ra đoạn JSON dán thẳng vào `config.json`. Nó cũng liệt kê vài dòng nhận là thoại và vài dòng bị loại, để bạn kiểm tra ngay.

Xem thêm [`games/README.md`](games/).

### Yêu cầu với game

- Phụ đề là **chữ hiển thị trên màn hình** (không phải ảnh bitmap mờ)
- Chạy cửa sổ hoặc toàn màn hình không viền (fullscreen độc quyền có thể chặn chụp màn hình)
- Phụ đề ở vị trí cố định — gần như game nào cũng vậy

Đã thử: RDR2. Về nguyên tắc chạy được với mọi game có phụ đề tiếng Việt — visual novel, JRPG, game cốt truyện.

---

## Nguyên tắc thiết kế: không bỏ sót câu nào

Hàng đợi FIFO, không bao giờ cắt câu đang đọc. Khi phụ đề đến dồn dập, nó tăng tốc đọc (giữ nguyên cao độ) thay vì bỏ câu.

---

## Cần gì

- Windows 10/11
- GPU NVIDIA — **chỉ cần nếu dùng VieNeu**. Dùng ViFastTts thì CPU là đủ.
- Python 3.11
- [LunaTranslator](https://github.com/HIllya51/LunaTranslator) — chỉ để lấy engine OCR của Snipping Tool
- Một trong hai máy chủ giọng: **[ViFastTts](https://github.com/vifast-oss/ViFastTts)** (CPU, 1 file exe) hoặc **[VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) >= 3.8.6** (GPU, 25 giọng)

> ⚠️ **Bảo mật:** vieneu dưới 3.8.6 dính lỗ hổng [GHSA-v89x-433c-4w5r](https://github.com/pnnbao97/VieNeu-TTS/security/advisories/GHSA-v89x-433c-4w5r) (mức High) — cho phép chạy mã tùy ý khi load model lạ. Luôn dùng >= 3.8.6.

---

## Cài đặt

Chọn **một** trong hai máy chủ giọng (hoặc cài cả hai rồi đổi qua lại bằng config).

### 1a. ViFastTts — CPU, nhanh nhất, dễ cài nhất

Không cần Python, không cần GPU:

```bash
# Tải vifasttts-cli-windows-x64.zip (~124MB) từ https://tts.vifast.org/#tai-ve
# Giải nén vào ~/Apps/ViFastTts
cd ~/Apps/ViFastTts
./vifasttts.exe server --acoustic models/acoustic.onnx --vocoder models/vocoder.onnx --port 8732 --api-only
```

Khởi động trong ~2 giây. Đặt `"engine": "vifast"` trong `config.json`.

Repo: [vifast-oss/ViFastTts](https://github.com/vifast-oss/ViFastTts) — code MIT/Apache-2.0, model giọng CC BY-NC 4.0 (chỉ phi thương mại).

### 1b. VieNeu-TTS — GPU, nhiều giọng, tự nhiên hơn

```bash
mkdir -p ~/Apps/VieNeuTTS && cd ~/Apps/VieNeuTTS
uv venv --python 3.11
uv pip install vieneu

# Bản CUDA cho GPU — cài TRƯỚC khi thứ khác kéo bản CPU về
uv pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install "transformers==4.57.6"
```

> **Lưu ý:** nâng cấp `vieneu` sau này sẽ kéo theo `huggingface-hub>=2` và `tokenizers>=0.23.3`, làm **vỡ** transformers 4.57.6. Sau mỗi lần nâng cấp phải ghim lại:
> ```bash
> uv pip install "huggingface-hub==0.36.2" "tokenizers==0.22.2" --python .venv/Scripts/python.exe
> ```

Chép `tts-server/tts_server.py` vào thư mục đó rồi chạy:

```bash
.venv/Scripts/python.exe tts_server.py
```

Lần đầu tải model mất ~45 giây, các lần sau khởi động ~10 giây.

### 2. Narrator

```bash
mkdir -p ~/Apps/RDR2Narrator && cd ~/Apps/RDR2Narrator
uv venv --python 3.11
uv pip install edge-tts gtts miniaudio websockets comtypes numpy audiotsm oneocr mss pillow
```

Chép `narrator.py`, `do_vung_sub.py`, `start.bat` vào đây, rồi chọn cấu hình:

```bash
# Chơi RDR2 -> dùng cấu hình có sẵn
cp games/rdr2-config.json config.json

# Game khác -> bắt đầu từ mẫu, rồi chạy do_vung_sub.py để dò vùng phụ đề
cp config.example.json config.json
```

### 3. Engine OCR

`start.bat` tự chép 3 file (`oneocr.dll`, `oneocr.onemodel`, `onnxruntime.dll`) từ LunaTranslator sang `~/.config/oneocr`. Sửa biến `LUNA_DIR` và `TTS_DIR` ở đầu file cho đúng máy bạn.

---

## Chạy

Bấm `start.bat`. Nó tự bật máy chủ giọng nếu chưa chạy, rồi mở narrator.

---

## Cấu hình (`config.json`)

### Giọng đọc

```json
{
  "engine": "vieneu",
  "vieneu_voice": "Hải Đăng",
  "vieneu_grace": 2.0,
  "vieneu_slow_max": 3,
  "vieneu_hold_s": 90
}
```

Đổi `"engine"` thành `"vifast"` để dùng giọng CPU. Mỗi engine có bộ `*_grace` / `*_slow_max` / `*_hold_s` riêng:

- `*_grace` — chờ giọng offline tối đa bao lâu trước khi dùng giọng dự phòng. ViFast đặt 1.0s là thừa (thực tế 27-117ms); VieNeu cần 2.0s.
- `*_slow_max` — chậm liên tiếp bao nhiêu câu thì tạm nghỉ.
- `*_hold_s` — nghỉ bao lâu rồi thử lại (nhân đôi mỗi lần).



VieNeu có 25 giọng dựng sẵn. Một số giọng nam hợp game miền Tây: `Hải Đăng`, `Adam bựa`, `Thái Sơn`, `Quang Sơn`. Xem đủ danh sách:

```python
from vieneu import Vieneu
for label, vid in Vieneu().list_preset_voices():
    print(label, '->', vid)
```

### Vùng quét phụ đề

```json
{
  "ocr_capture": [300, 780, 1320, 300],
  "ocr_filter": {
    "y_min": 810, "y_max": 960,
    "center_x": 960, "center_tol": 80,
    "h_min": 20, "h_max": 45
  },
  "ocr_interval": 0.15
}
```

Giá trị trên dành cho RDR2 ở 1920×1080. Một dòng OCR chỉ được nhận nếu thỏa **cả ba**:

- Mép trên nằm trong `[y_min, y_max]`
- Tâm ngang cách `center_x` không quá `center_tol` (thoại luôn căn giữa, nút bấm thì không)
- Chiều cao chữ trong `[h_min, h_max]` — lọc chữ trong cảnh (biển hiệu, tài liệu) vốn to hơn nhiều

Muốn chỉnh cho game khác: ghi log mọi dòng OCR kèm tọa độ trong vài phút chơi, rồi chọn khoảng tách được thoại khỏi HUD.

### Tốc độ đọc

```json
{
  "speed_base": 1.15,
  "speed_step": 0.2,
  "speed_max": 1.7
}
```

Mỗi câu đang chờ trong hàng đợi làm tăng tốc độ thêm `speed_step`. Dùng WSOLA khung 40ms để giữ đúng thanh điệu tiếng Việt.

---

## Phiên âm tên riêng (`pron_file`)

Đổi tên tiếng Anh sang cách đọc tiếng Việt trước khi đưa vào giọng đọc:

```json
{
  "Arthur": "Á-thơ",
  "O'Driscoll": "Ô-đrít-côn",
  "Dutch": "Đất",
  "whiskey": "uýt-ki"
}
```

Sửa file rồi khởi động lại là có hiệu lực. Log vẫn giữ nguyên văn gốc.

---

## Cơ chế dự phòng

Chạy **song song** giọng offline và giọng online, ai xong trước trong `vieneu_grace` giây thì dùng:

1. **VieNeu hoặc ViFastTts** (offline) — giọng chính, theo `engine` trong config
2. **Google TTS** — khi GPU bận
3. **Edge TTS** — dự phòng tiếp
4. **SAPI tiếng Việt** — cuối cùng

Nếu giọng offline chậm `<engine>_slow_max` câu liên tiếp, nó tự nghỉ `<engine>_hold_s` giây rồi thử lại (thời gian nghỉ nhân đôi mỗi lần).

---

## Xử lý sự cố

**Giọng offline chậm 6-10 giây khi chơi game**

Game đang chiếm GPU ~97%. Hai cách:

1. **Đổi sang `"engine": "vifast"`** — chạy CPU, không tranh GPU, 27-117ms bất kể game nặng thế nào. Đánh đổi: chỉ 1 giọng nữ.
2. **Giới hạn FPS game** (NVIDIA Control Panel → Max Frame Rate 60) hoặc hạ đồ họa một bậc. Đo thực tế: 6516ms → **376ms**, vẫn giữ được 25 giọng của VieNeu.

**Máy chủ TTS chết im lặng khi mở bằng `start.bat`**

Console Windows mặc định code page 437, `print()` chữ có dấu sẽ ném `UnicodeEncodeError`. Đã xử lý bằng `chcp 65001` + `PYTHONIOENCODING=utf-8` + ép UTF-8 cho stdout. Triệu chứng: `/health` trả lời bình thường nhưng `POST /tts` lỗi, rồi mọi kết nối sau đó bị từ chối.

**Đọc nhầm chữ trong menu game**

Chữ menu lọt vào vùng quét. Siết `ocr_filter`, hoặc tắt narrator khi chỉnh settings.

**Câu bị đọc hai lần**

Đang chạy 2 bản narrator. Một bản chạy đúng sẽ có **2** tiến trình `python.exe` (uv tạo tiến trình con), nếu thấy 4 là đang chạy đôi.

**Chữ mất dấu**

So text trong `narrator.log` với phụ đề trên màn hình. Nếu log đúng dấu thì lỗi ở khâu phát, không phải OCR.

---

## Hạn chế

- **Một giọng cho tất cả nhân vật.** Hầu hết game không hiện tên người nói trong phụ đề nên không tách được giọng theo nhân vật.
- **Chỉ chạy Windows** — phụ thuộc engine OCR của Snipping Tool.
- **Fullscreen độc quyền** có thể chặn chụp màn hình; chuyển sang chế độ cửa sổ không viền.
- **Giọng offline đều là CC BY-NC** (phi thương mại) — dùng cá nhân thì không sao, nhưng đừng đóng gói bán.
- Hội thoại nhiều người nói nhanh vẫn có thể dồn 3-8 giây — cái giá của việc đọc đủ mọi câu.

---

## Giấy phép

MIT

## Cảm ơn

- [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) — mô hình giọng nói tiếng Việt
- [LunaTranslator](https://github.com/HIllya51/LunaTranslator) — engine OCR
- [oneocr](https://pypi.org/project/oneocr/) — binding Python cho OCR của Snipping Tool
