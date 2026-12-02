# Cấu hình sẵn cho từng game

Mỗi game cần 2 file: `*-config.json` (vùng quét + tên cơ chế riêng) và `*-phien_am.json` (cách đọc tên riêng).

## Dùng cấu hình có sẵn

```bash
cp games/rdr2-config.json config.json
```

Mở `config.json`, sửa `pron_file` cho đúng đường dẫn nếu cần.

## Thêm game mới

### 1. Dò vùng phụ đề

Mở game, vào cảnh **đang có phụ đề hiện ra**, rồi chạy:

```bash
.venv\Scripts\python.exe do_vung_sub.py 60
```

Cứ chơi bình thường 60 giây. Script ghi lại mọi dòng chữ trên màn hình kèm tọa độ, rồi tự tìm ra dải nào là phụ đề thoại — dựa trên 3 dấu hiệu: xuất hiện nhiều lần, căn giữa màn hình, và chiều cao chữ đồng đều.

Nó in ra đoạn JSON dán thẳng vào `config.json`, kèm vài dòng mẫu nó nhận là thoại và vài dòng nó loại, để bạn kiểm tra ngay.

### 2. Tên cơ chế riêng của game

Những từ hay hiện trên HUD mà không phải thoại:

```json
"hud_terms": ["Dead Eye", "Vòng Chọn", "Chế độ ảnh"]
```

Bộ lọc nút bấm ("Nhấn F để...", "Giữ RT...") đã có sẵn, không cần khai báo.

### 3. Phiên âm tên riêng

Tạo `games/<game>-phien_am.json`:

```json
{
  "Arthur": "Á-thơ",
  "Dutch": "Đất"
}
```

Bỏ trống cũng được — khi đó tên tiếng Anh đọc nguyên văn.

---

## Game đã có sẵn

| Game | Độ phân giải | File |
|---|---|---|
| Red Dead Redemption 2 | 1920×1080 | `rdr2-config.json`, `rdr2-phien_am.json` |

Dò xong game mới thì gửi PR thêm vào đây.
