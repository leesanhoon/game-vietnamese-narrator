# RDR2 Narrator - doc sub tieng Viet tu LunaTranslator bang giong Edge HoaiMy
# - Hang doi FIFO: khong bao gio bo cau
# - Gop/khu lap: "A" roi "A B" -> chi doc them "B"; bo ban OCR loi dau cua cau vua doc
# - Tong hop truoc (prefetch) song song, thu lai khi loi, du phong giong Windows An
# - Tu tang toc khi bi don cau
import asyncio, difflib, io, json, os, re, sys, threading, time, unicodedata, wave
from collections import deque

import edge_tts, miniaudio, websockets

CFG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
CFG = {
    "ws": "ws://127.0.0.1:2333/api/ws/text/origin",
    "voice": "vi-VN-HoaiMyNeural",
    "base_rate": 15,        # % toc do binh thuong
    "rate_step": 15,        # % tang them cho moi cau dang cho
    "max_rate": 60,
    "pitch": "+0Hz",
    "volume": 1.0,
    "tts_timeout": 3.5,     # giay cho 1 lan goi Edge
    "tts_retries": 2,
    "fallback_windows_voice": True,
    "min_len": 2,
}
if os.path.exists(CFG_PATH):
    CFG.update(json.load(open(CFG_PATH, encoding="utf-8")))
else:
    json.dump(CFG, open(CFG_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

LOG = open(os.path.join(os.path.dirname(CFG_PATH), "narrator.log"), "a", encoding="utf-8")
T0 = time.time()

# Cua so cmd mac dinh code page 437 -> print tieng Viet nem UnicodeEncodeError.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def log(*a):
    s = f"[{time.strftime('%H:%M:%S')}] " + " ".join(str(x) for x in a)
    try:
        print(s, flush=True)
    except Exception:
        pass          # console khong in duoc -> van ghi vao file log
    LOG.write(s + "\n"); LOG.flush()


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").replace("đ", "d").replace("Đ", "D")


# Ten co che/HUD rieng cua tung game - khai bao trong config.json: "hud_terms"
# vd RDR2: ["Dead Eye", "Vòng Chọn", "Chế độ ảnh"]
_hud = [t for t in CFG.get("hud_terms", []) if t.strip()]
_HUD_RE = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in _hud) + r")\b", re.I) if _hud else None


def norm(s):
    s = strip_accents(s.lower())
    return re.sub(r"[^a-z0-9 ]+", "", re.sub(r"\s+", " ", s)).strip()


def clean(text):
    lines = [l.strip() for l in text.replace("\r", "\n").split("\n")]
    # bo dong rac 1-2 ky tu khong phai tu (vd "5", "z", ":", "T"); giu "Ừ.", "Ồ!", "À"
    V = "aeiouyàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹ"
    def letters(l): return re.sub(r"[^A-Za-zÀ-ỹ]", "", l)
    lines = [l for l in lines if letters(l) and (len(letters(l)) > 2 or any(c in V for c in letters(l).lower()))]
    # bo nhan giao dien viet HOA toan bo (vd "BES", "KIỂM TRA", "CHẾ ĐỘ ẢNH") - sub thoai luon co chu thuong
    lines = [l for l in lines if any(c.islower() for c in l) or len(re.sub(r"[^A-Za-zÀ-ỹ]", "", l)) <= 2]
    # bo dong rac khong co nguyen am / tu tieng Viet hop le (vd "FLLgL") - dong ngan <= 6 ky tu ma khong co nguyen am
    lines = [l for l in lines if not (len(l) <= 6 and not re.search(r"[aeiouyàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹ]", l.lower()))]
    text = re.sub(r"\s+", " ", " ".join(lines)).strip()
    # bo cum chu HOA dinh o dau cau (vd "LAY SUNG LUC CA Giữ LE ...")
    text = re.sub(r"^(?:[A-ZÀ-Ỹ0-9]{2,}\s+){2,}(?=[A-ZÀ-Ỹ][a-zà-ỹ])", "", text)
    # bo huong dan dieu khien: "Giữ X ...", "nhấn RT ...", "thả LE ..." (co ten nut tay cam/phim)
    BTN = r"(?:[A-Z]|LB|RB|LT|RT|LE|RE|L[1-3]|R[1-3]|LS|RS|Esc|Tab|Shift|Ctrl|Alt|Space|Enter|F\d+|[↑↓←→])"
    if re.search(r"(?i:\b(?:nhấn|giữ|bấm|thả|ấn|chạm)\b)\s+(?:\S+\s+){0,2}" + BTN + r"\b", text):
        return ""
    # bo ten co che rieng cua tung game (dat trong config: "hud_terms")
    if _HUD_RE and _HUD_RE.search(text):
        return ""
    return text


def _unused_clean_tail(lines):
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def has_accents(s):
    return sum(1 for c in s if strip_accents(c) != c)


class Item:
    __slots__ = ("text", "key", "rate", "audio", "ready", "t_in")

    def __init__(self, text, rate):
        self.text, self.key, self.rate = text, norm(text), rate
        self.audio = None
        self.ready = threading.Event()
        self.t_in = time.time()


queue = deque()
qlock = threading.Lock()
qcond = threading.Condition(qlock)
recent = deque(maxlen=8)   # cac cau da nhan (key)
loop = asyncio.new_event_loop()


def sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


stage = {"text": None, "t": 0}
stage_lock = threading.Lock()


def receive(text):
    """Cho chu on dinh ~stable_ms: neu ban moi giong ban cu (OCR loi dau / sub hien dan)
    thi giu ban co nhieu dau hon / dai hon, roi moi dua vao hang doi."""
    text = clean(text)
    if len(text) < CFG["min_len"] or not norm(text):
        return
    with stage_lock:
        cur = stage["text"]
        if cur and (sim(norm(cur), norm(text)) > 0.8 or norm(text).startswith(norm(cur))):
            better = text if (len(norm(text)) > len(norm(cur)) + 2 or
                              (abs(len(norm(text)) - len(norm(cur))) <= 2 and has_accents(text) > has_accents(cur))) else cur
            if len(norm(text)) > len(norm(cur)) + 2:
                stage["t"] = time.time()   # chi cho them khi sub dang hien dan (dai ra)
            stage["text"] = better
            return
        prev = cur
        stage["text"] = text; stage["t"] = time.time()
    if prev:
        submit(prev)


FRAG = {"text": None, "t": 0}
FRAG_LOCK = threading.Lock()


def is_fragment(text):
    """Cau mo dau ngan bi ngat sang sub sau: 'Thì ...', 'Này', 'Được rồi,', 'Gượm đã ....'"""
    words = text.split()
    if len(words) > CFG.get("frag_max_words", 3):
        return False
    t = text.rstrip()
    return t.endswith(("...", "…", ",")) or not t.endswith((".", "!", "?"))


def submit(text):
    with FRAG_LOCK:
        pend = FRAG["text"]; FRAG["text"] = None
    if pend:
        second = text
        text = f"{pend} {text}"
        log("noi cau:", text)
        accept(text)
        recent.append(norm(second))     # de cac ban OCR lap lai cua phan sau khong bi doc them
        return
    elif is_fragment(text) and CFG.get("frag_hold_ms", 1000) > 0:
        with FRAG_LOCK:
            FRAG["text"] = text; FRAG["t"] = time.time()
        return
    accept(text)


def stager():
    while True:
        time.sleep(0.05)
        with stage_lock:
            cur = stage["text"]
            if cur and time.time() - stage["t"] >= CFG.get("stable_ms", 250) / 1000:
                stage["text"] = None
            else:
                cur = None
        if cur:
            submit(cur)
        with FRAG_LOCK:
            pend = None
            if FRAG["text"] and time.time() - FRAG["t"] >= CFG.get("frag_hold_ms", 1000) / 1000:
                pend = FRAG["text"]; FRAG["text"] = None
        if pend:
            accept(pend)


def accept(text):
    key = norm(text)
    if not key:
        return
    # cau cut do sub dang mo di: la phan dau cua cau vua doc -> bo
    # Chi ap dung voi cau du dai: "Ha?" (key='ha') vo tinh la dau cua "Han noi dung do"
    # -> cau cam than ngan bi nuot. Doan sub mo di that su luon dai hon nhieu.
    if len(key) >= 8:
        for k in recent:
            if len(key) < len(k) and k.startswith(key):
                log("skip fragment:", text); return
    for k in recent:
        if k == key or sim(k, key) > 0.85:
            log("skip dup:", text); return
    # "A" roi "A B" -> doc phan moi "B"
    for k in reversed(recent):
        if len(k) > 6 and key.startswith(k[: max(6, int(len(k) * 0.85))]):
            # cat theo so tu da doc (dem tren ban da chuan hoa de "..." khong lam lech)
            words = text.split(); kw = len(k.split()); i = 0; cnt = 0
            while i < len(words) and cnt < kw:
                if norm(words[i]):
                    cnt += 1
                i += 1
            rest = " ".join(words[i:]).strip()
            if len(norm(rest)) < 2:
                log("skip prefix-dup:", text); return
            log("merge -> new part:", rest)
            text, key = rest, norm(rest)
            break
    recent.append(norm(text))
    with qcond:
        backlog = sum(1 for it in queue)
        rate = 0
        it = Item(text, rate)
        queue.append(it)
        qcond.notify_all()
    log(f"in  (+{rate}%, cho {backlog}):", text)
    asyncio.run_coroutine_threadsafe(synth(it), loop)


async def edge_once(text, rate):
    buf = bytearray()
    com = edge_tts.Communicate(text, CFG["voice"], rate=f"+{rate}%", pitch=CFG["pitch"])
    async for c in com.stream():
        if c["type"] == "audio":
            buf += c["data"]
    return bytes(buf)


def sapi_an(text, rate):
    try:
        import comtypes.client
        sp = comtypes.client.CreateObject("SAPI.SpVoice")
        stream = comtypes.client.CreateObject("SAPI.SpMemoryStream")
        for v in sp.GetVoices():
            if "An" in v.GetDescription() and "Vietnam" in v.GetDescription():
                sp.Voice = v; break
        sp.Rate = int(rate / 10)
        sp.AudioOutputStream = stream
        sp.Speak(text)
        data = bytes(stream.GetData())
        fmt = stream.Format.GetWaveFormatEx()
        b = io.BytesIO(); w = wave.open(b, "wb")
        w.setnchannels(fmt.Channels); w.setsampwidth(fmt.BitsPerSample // 8); w.setframerate(fmt.SamplesPerSec)
        w.writeframes(data); w.close()
        return b.getvalue()
    except Exception as e:
        log("sapi fail", e)
        return None


def google_once(text):
    from gtts import gTTS
    b = io.BytesIO(); gTTS(text, lang="vi").write_to_fp(b)
    return b.getvalue()


def vieneu_once(text):
    """Giong VieNeu chay ngay tren may (GPU) - tra WAV 24kHz mono."""
    import urllib.request
    body = json.dumps({"text": text, "voice": CFG.get("vieneu_voice", "Hải Đăng")}).encode("utf-8")
    req = urllib.request.Request(CFG.get("vieneu_url", "http://127.0.0.1:8731/tts"),
                                 body, {"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=CFG.get("vieneu_timeout", 8)).read()


def vifast_once(text):
    """Giong ViFastTts chay tren CPU (ONNX) - khong dung GPU nen khong tranh voi game.
    Nhanh hon VieNeu ~10 lan nhung chi co mot giong nu."""
    import urllib.request
    body = json.dumps({"text": text}).encode("utf-8")
    req = urllib.request.Request(CFG.get("vifast_url", "http://127.0.0.1:8732/api/tts"),
                                 body, {"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=CFG.get("vifast_timeout", 8)).read()


# Giong chay tren may: ten engine -> ham goi
LOCAL_TTS = {"vieneu": vieneu_once, "vifast": vifast_once}


STATS = {"vieneu": 0, "vifast": 0, "edge": 0, "google": 0, "an": 0}
# Che do "dinh" giong: uu tien HoaiMy; neu HoaiMy cham -> dinh Google mot luc cho giong
# khong nhay qua lai, nhung van tham do HoaiMy ngam de tu quay lai khi on dinh.
VOICE = {"mode": "edge", "good": 0}


async def _edge_task(text):
    t = time.time()
    a = await asyncio.wait_for(edge_once(text, 0), 8)
    return a, time.time() - t


# Bang phien am ten rieng -> cach doc tieng Viet. Rieng tung game.
# Duong dan dat trong config: "pron_file" (mac dinh phien_am.json canh script).
PRON_PATH = os.path.join(os.path.dirname(CFG_PATH), CFG.get("pron_file", "phien_am.json"))
try:
    PRON = json.load(open(PRON_PATH, encoding="utf-8"))
except Exception:
    PRON = {}          # khong co file -> doc nguyen van, khong doi gi
    log(f"khong doc duoc {os.path.basename(PRON_PATH)} - se doc nguyen van ten rieng")
_PRON_RE = (re.compile(r"(?<![\wÀ-ỹ])(" + "|".join(re.escape(k) for k in sorted(PRON, key=len, reverse=True)) + r")(?![\wÀ-ỹ])")
            if PRON else None)


def pronounce(text):
    """Chi doi chu khi dua vao giong doc (log van giu nguyen ban goc)."""
    return _PRON_RE.sub(lambda m: PRON[m.group(1)], text) if _PRON_RE else text


async def synth(it: Item):
    t = time.time()
    say = pronounce(it.text)

    # --- Giong chinh chay tren may (config: engine = vieneu | vifast | none) ---
    # VieNeu dung GPU -> khi choi game GPU ban co the cham 6-10s.
    # ViFastTts dung CPU -> khong tranh voi game, nhanh hon nhung chi co 1 giong nu.
    # Du dung engine nao cung khong bao gio ngoi cho: chay song song giong du phong,
    # ai xong truoc trong han "<engine>_grace" thi dung.
    ENG = CFG.get("engine", "vieneu")
    local_fn = LOCAL_TTS.get(ENG)
    if local_fn and VOICE.get("local_ok", True):
        name = {"vieneu": "VieNeu", "vifast": "ViFast"}.get(ENG, ENG)
        grace_v = CFG.get(f"{ENG}_grace", 1.2)
        vn = asyncio.ensure_future(asyncio.to_thread(local_fn, say))
        gg = asyncio.ensure_future(asyncio.to_thread(google_once, say))
        try:
            await asyncio.wait_for(asyncio.shield(vn), grace_v)
        except Exception:
            pass
        got = vn.result() if (vn.done() and not vn.cancelled() and not vn.exception()) else None
        if got:
            it.audio = got
            STATS[ENG] = STATS.get(ENG, 0) + 1
            VOICE["local_slow"] = 0
            log(f"{name} {int((time.time()-t)*1000)}ms:", it.text[:40])
            gg.cancel(); it.ready.set(); return

        # giong tren may khong kip -> dung giong du phong ngay, khong de cau bi tre
        VOICE["local_slow"] = VOICE.get("local_slow", 0) + 1
        try:
            it.audio = await asyncio.wait_for(asyncio.shield(gg), 4)
            STATS["google"] += 1
            log(f"Google {int((time.time()-t)*1000)}ms ({name} cham):", it.text[:40])
        except Exception:
            pass
        if not it.audio:                       # du phong cuoi: cho them chut
            try:
                it.audio = await asyncio.wait_for(asyncio.shield(vn), 6)
                STATS[ENG] = STATS.get(ENG, 0) + 1
            except Exception:
                pass
        if VOICE["local_slow"] >= CFG.get(f"{ENG}_slow_max", 3):
            VOICE["local_ok"] = False
            VOICE["local_fails"] = VOICE.get("local_fails", 0) + 1
            hold = min(900, CFG.get(f"{ENG}_hold_s", 90) * (2 ** (VOICE["local_fails"] - 1)))
            VOICE["local_retry_at"] = time.time() + hold
            log(f"{name} cham {VOICE['local_slow']} cau lien -> dung giong du phong {int(hold)}s")
        if it.audio:
            it.ready.set(); return
        # khong co gi -> roi xuong duong Edge/Google ben duoi

    if not VOICE.get("local_ok", True) and time.time() >= VOICE.get("local_retry_at", 0):
        VOICE["local_ok"] = True; VOICE["local_slow"] = 0
        log("thu lai giong tren may")


    grace = CFG.get("edge_grace", 1.0)          # cho HoaiMy toi da bao lau
    edge = asyncio.ensure_future(_edge_task(say))
    google = asyncio.ensure_future(asyncio.to_thread(google_once, say))

    def edge_result():
        if edge.done() and not edge.cancelled() and not edge.exception():
            return edge.result()
        return None

    if VOICE["mode"] == "edge":
        try:
            await asyncio.wait_for(asyncio.shield(edge), grace)
        except Exception:
            pass
        r = edge_result()
        if r and r[0]:
            it.audio = r[0]; STATS["edge"] += 1
            if time.time() - VOICE.get("since_ok", time.time()) > 600:
                VOICE["fails"] = 0          # on dinh lau -> reset thoi gian phat
            VOICE.setdefault("since_ok", time.time())
            log(f"HoaiMy {int(r[1]*1000)}ms:", it.text[:40])
        else:
            # HoaiMy vua that bai -> phat Google; lan quay lai sau phai cho lau hon (tranh nhay giong lien tuc)
            VOICE["mode"] = "google"; VOICE["good"] = 0
            VOICE.pop("since_ok", None)
            VOICE["fails"] = VOICE.get("fails", 0) + 1
            hold = min(900, CFG.get("edge_hold_s", 120) * (2 ** (VOICE["fails"] - 1)))
            VOICE["hold_until"] = time.time() + hold
            log(f"HoaiMy cham -> dung giong Google it nhat {hold}s")
    if not it.audio:
        try:
            it.audio = await asyncio.wait_for(asyncio.shield(google), 4)
            STATS["google"] += 1
            log(f"Google {int((time.time()-t)*1000)}ms:", it.text[:40])
        except Exception as e:
            log("google loi", type(e).__name__)
    if not it.audio:
        r = edge_result()
        if r and r[0]:
            it.audio = r[0]; STATS["edge"] += 1
    if not it.audio and CFG["fallback_windows_voice"]:
        STATS["an"] += 1
        it.audio = await asyncio.to_thread(sapi_an, say, 0)
        log("dung giong du phong An:", it.text[:40])
    it.ready.set()

    # tham do HoaiMy ngam khi dang o che do Google
    if VOICE["mode"] == "google":
        try:
            _, dt = await edge
            if dt < CFG.get("edge_recover", 0.8):
                VOICE["good"] += 1
                if VOICE["good"] >= CFG.get("edge_recover_count", 8) and time.time() >= VOICE.get("hold_until", 0):
                    VOICE["mode"] = "edge"; log("HoaiMy on dinh lai -> dung HoaiMy")
            else:
                VOICE["good"] = 0
        except Exception:
            VOICE["good"] = 0
    else:
        google.cancel()


def prepare(audio_bytes, speed):
    import numpy as np
    from audiotsm import wsola
    from audiotsm.io.array import ArrayReader, ArrayWriter
    dec = miniaudio.decode(audio_bytes, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=24000)
    x = np.frombuffer(dec.samples, dtype=np.int16).astype(np.float32) / 32768
    # cat khoang lang dau/cuoi (de lai 80ms truoc / 120ms sau de khong mat phu am nhe nhu s, x, th, ph)
    nz = np.where(np.abs(x) > 0.005)[0]
    if len(nz):
        x = x[max(0, nz[0] - 1900): nz[-1] + 2900]
    if speed > 1.02:
        # khung 40ms, buoc lon -> giu duong cong thanh dieu tieng Viet tot hon khi tang toc
        w = ArrayWriter(1); wsola(1, frame_length=960, synthesis_hop=480, speed=speed).run(ArrayReader(x[None, :]), w); x = w.data[0]
    # can bang am luong giua cac giong (HoaiMy/Google/An) ve cung muc
    rms = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0
    if rms > 1e-4:
        x = x * min(4.0, 0.12 / rms)
    x = np.clip(x * CFG["volume"], -1, 1)
    return (x * 32767).astype(np.int16).tobytes()


class Stream:
    """Thiet bi am thanh mo lien tuc; phat im lang khi khong co gi -> khong bao gio cat dau/cuoi cau."""
    def __init__(self):
        import array
        self.array = array
        self.buf = array.array("h"); self.lock = threading.Lock()
        self.dev = miniaudio.PlaybackDevice(output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1,
                                            sample_rate=24000, buffersize_msec=60)
        g = self._gen(); next(g); self.dev.start(g)

    def _gen(self):
        n = yield b""
        while True:
            with self.lock:
                chunk = self.buf[:n]; del self.buf[:n]
            if len(chunk) < n:
                chunk.extend([0] * (n - len(chunk)))
            n = yield chunk

    def play(self, pcm: bytes):
        a = self.array.array("h"); a.frombytes(pcm)
        with self.lock:
            self.buf.extend(a)

    def remaining(self):
        with self.lock:
            return len(self.buf) / 24000


def player():
    st = Stream()
    pad = b"\x00\x00" * int(24000 * 0.05)        # 50ms dem dau cau (thiet bi da mo lien tuc)
    while True:
        with qcond:
            while not queue:
                qcond.wait()
            it = queue[0]
        it.ready.wait(15)
        with qcond:
            queue.popleft()
            backlog = len(queue)
        if not it.audio:
            continue
        try:
            lag = time.time() - it.t_in
            speed = CFG["speed_base"] + CFG["speed_step"] * backlog + (0.15 if lag > 4 else 0)
            speed = min(CFG["speed_max"], speed)
            pcm = prepare(it.audio, speed)
            dur = len(pcm) / 2 / 24000
            # cho cau truoc gan het moi day cau moi vao (de con tinh toc do theo hang doi)
            while st.remaining() > 0.15:
                time.sleep(0.02)
            log(f"doc x{speed:.2f} ({dur:.1f}s, tre {lag:.2f}s, cho {backlog}):", it.text)
            st.play(pad + pcm)
        except Exception as e:
            log("play fail", e)


async def ws_main():
    while True:
        try:
            async with websockets.connect(CFG["ws"], ping_interval=None, max_size=None) as ws:
                log("Da ket noi LunaTranslator")
                async for msg in ws:
                    if isinstance(msg, bytes):
                        msg = msg.decode("utf-8", "ignore")
                    receive(msg)
        except Exception as e:
            log("Cho LunaTranslator...", type(e).__name__)
            await asyncio.sleep(2)


def ocr_main():
    """Tu doc sub tren man hinh bang OCR cua Snipping Tool (chinh xac dau hon Luna)."""
    import mss, oneocr
    from PIL import Image
    eng = oneocr.OcrEngine()
    r = CFG["ocr_capture"]; f = CFG["ocr_filter"]
    log("Dang doc sub truc tiep tu man hinh (OCR)")
    last = ""
    with mss.MSS() as s:
        while True:
            t = time.time()
            try:
                g = s.grab({"left": r[0], "top": r[1], "width": r[2], "height": r[3]})
                img = Image.frombytes("RGB", g.size, g.rgb)
                res = eng.recognize_pil(img)
                lines = []
                for l in res.get("lines", []):
                    b = l["bounding_rect"]
                    x1 = b["x1"] + r[0]; x2 = b["x3"] + r[0]; y1 = b["y1"] + r[1]
                    cx = (x1 + x2) / 2
                    h = b["y3"] - b["y1"]
                    # chi lay dong nam trong dai sub thoai (giua man hinh) va co chieu cao dung co chu sub
                    if f["y_min"] <= y1 <= f["y_max"] and abs(cx - f["center_x"]) <= f["center_tol"] \
                            and f.get("h_min", 20) <= h <= f.get("h_max", 45):
                        lines.append(l["text"])
                txt = " ".join(lines).strip()
                if txt != last:
                    last = txt
                    if txt:
                        receive(txt)
            except Exception as e:
                log("ocr loi", type(e).__name__, e); time.sleep(1)
            time.sleep(max(0.0, CFG["ocr_interval"] - (time.time() - t)))


if __name__ == "__main__":
    threading.Thread(target=player, daemon=True).start()
    threading.Thread(target=stager, daemon=True).start()
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        threading.Thread(target=loop.run_forever, daemon=True).start()
        for s, gap in [("Chúng tôi cần giúp đỡ!", 0.6), ("Chúng tôi cần giúp đỡ! Ra đây, đỡ anh ấy xuống ngựa nào.", 0.4),
                       ("Ra đây, đỡ anh ấy xuống ngựa nào.", 1.0),
                       ("Bình thường đa thảm, gio nhìn anh con thảm ho", 0.1), ("Bình thường đã thảm, giờ nhìn anh còn thảm hơn.", 0.8),
                       ("Anh còn sống! Ôi, anh còn sống!", 0.3), ("5", 0.3), ("Được rồi, anh ấy đã về. Chúng tôi cũng đã về.", 0.5)]:
            receive(s); time.sleep(gap)
        time.sleep(20); sys.exit()
    asyncio.set_event_loop(loop)
    if CFG.get("source", "ocr") == "ocr":
        threading.Thread(target=ocr_main, daemon=True).start()
        loop.run_forever()
    else:
        loop.run_until_complete(ws_main())
