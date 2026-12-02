# VieNeu TTS Server

Giữ model VieNeu-TTS nằm sẵn trong VRAM, trả WAV qua HTTP.

## Vì sao tách riêng

Narrator không nên nạp torch — venv nhẹ, khởi động nhanh, và không phải chờ 10 giây nạp model mỗi lần khởi động lại.

## Cài

Xem phần cài đặt trong README gốc. Đặt `tts_server.py` vào thư mục VieNeuTTS rồi:

```bash
.venv/Scripts/python.exe tts_server.py
```

## API

```
GET  /health          -> {"ready": true, "voice": "Hải Đăng"}
POST /tts             -> WAV bytes (24kHz mono s16)
     {"text": "...", "voice": "Hải Đăng"}
```

## Biến môi trường

| Tên | Mặc định |
|---|---|
| `VIENEU_PORT` | `8731` |
| `VIENEU_VOICE` | `Hải Đăng` |

## Ghi chú kỹ thuật

- Hạ 48kHz → 24kHz ngay trong server để narrator không phải đổi gì.
- `threading.Lock` quanh `infer()`: một GPU, gọi song song sẽ chậm hơn.
- Chạy sẵn một câu lúc khởi động để nạp CUDA graph, nếu không câu thật đầu tiên sẽ chậm ~2 giây.
- Log ghi ra `tts_server.log`; `print()` được bọc try/except vì console Windows code page 437 không in được chữ có dấu.
