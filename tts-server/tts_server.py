# VieNeu TTS server cho RDR2Narrator - giu model nam san trong VRAM, tra WAV qua HTTP
# Chay: .venv\Scripts\python.exe tts_server.py   (mac dinh cong 8731)
import io, json, os, sys, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

# Cua so cmd cua Windows mac dinh la code page 437 -> in tieng Viet se nem
# UnicodeEncodeError va lam chet server. Ep stdout ve UTF-8 va khong bao gio
# de log() nem loi ra ngoai.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PORT = int(os.environ.get("VIENEU_PORT", "8731"))
VOICE = os.environ.get("VIENEU_VOICE", "Hải Đăng")
SR_OUT = 24000  # narrator phat o 24kHz mono s16

LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tts_server.log")
_logf = open(LOG_PATH, "a", encoding="utf-8")

_lock = threading.Lock()
_tts = None


def log(*a):
    s = f"[{time.strftime('%H:%M:%S')}] " + " ".join(str(x) for x in a)
    try:
        _logf.write(s + "\n"); _logf.flush()
    except Exception:
        pass
    try:
        print(s, flush=True)
    except Exception:
        pass          # console khong in duoc tieng Viet -> bo qua, da ghi vao file


def get_tts():
    global _tts
    if _tts is None:
        from vieneu import Vieneu
        t = time.time()
        _tts = Vieneu()
        log(f"model san sang sau {time.time()-t:.1f}s")
    return _tts


def to_wav24k(audio):
    x = np.asarray(audio, dtype=np.float32).reshape(-1)
    # VieNeu tra 48kHz -> ha ve 24kHz bang lay mau tuyen tinh (du cho giong noi)
    n = int(round(len(x) * SR_OUT / 48000))
    if n > 1 and len(x) > 1:
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    m = float(np.abs(x).max()) if len(x) else 0.0
    if m > 1.0:
        x = x / m
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()
    b = io.BytesIO()
    w = wave.open(b, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR_OUT)
    w.writeframes(pcm); w.close()
    return b.getvalue()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/octet-stream"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/health"):
            ok = _tts is not None
            self._send(200, json.dumps({"ready": ok, "voice": VOICE}).encode(), "application/json")
        else:
            self._send(404, b"no")

    def do_POST(self):
        if not self.path.startswith("/tts"):
            self._send(404, b"no"); return
        try:
            n = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            text = (req.get("text") or "").strip()
            voice = req.get("voice") or VOICE
            if not text:
                self._send(400, b"empty"); return
            t = time.time()
            with _lock:                       # 1 GPU -> tuan tu
                audio = get_tts().infer(text, voice=voice)
            wav = to_wav24k(audio)
            log(f"{int((time.time()-t)*1000)}ms {voice}: {text[:50]}")
            self._send(200, wav, "audio/wav")
        except Exception as e:
            log("loi", type(e).__name__, e)
            try:
                self._send(500, str(e).encode()[:500])
            except Exception:
                pass


if __name__ == "__main__":
    log(f"dang nap model VieNeu (giong {VOICE})...")
    get_tts()
    get_tts().infer("Khởi động.", voice=VOICE)   # nap san kernel CUDA
    log(f"san sang tai http://127.0.0.1:{PORT}/tts")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
