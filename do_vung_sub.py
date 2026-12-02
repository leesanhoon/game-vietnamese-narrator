# do_vung_sub.py - Tim vung phu de cho mot game bat ky
#
# Cach dung:
#   1. Mo game, vao canh CO phu de dang hien
#   2. Chay:  .venv\Scripts\python.exe do_vung_sub.py 60
#      (60 = so giay ghi hinh; cu choi binh thuong trong luc do)
#   3. Script in ra doan JSON, dan thang vao config.json
#
# No ghi lai MOI dong chu tren man hinh kem toa do, roi tu tim ra
# dai nao la phu de thoai (dua tren: xuat hien nhieu, can giua, cao deu nhau).
import json, os, sys, time
from collections import Counter

import mss
import oneocr
from PIL import Image

DUR = int(sys.argv[1]) if len(sys.argv) > 1 else 60
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "do_vung_sub.json")


def main():
    eng = oneocr.OcrEngine()
    with mss.mss() as s:
        mon = s.monitors[1]
        W, H = mon["width"], mon["height"]
        print(f"Man hinh {W}x{H}. Ghi {DUR}s - cu choi binh thuong, de phu de hien ra.\n")

        # Quet nua duoi man hinh (phu de gan nhu luon o do)
        rect = {"left": mon["left"], "top": mon["top"] + H // 2,
                "width": W, "height": H // 2}
        off_x, off_y = rect["left"], rect["top"]

        rows = []
        seen = set()
        t_end = time.time() + DUR
        n = 0
        while time.time() < t_end:
            try:
                g = s.grab(rect)
                res = eng.recognize_pil(Image.frombytes("RGB", g.size, g.rgb))
                for l in res.get("lines", []):
                    txt = l["text"].strip()
                    if len(txt) < 2:
                        continue
                    b = l["bounding_rect"]
                    y1 = b["y1"] + off_y
                    x1, x2 = b["x1"] + off_x, b["x3"] + off_x
                    h = b["y3"] - b["y1"]
                    cx = (x1 + x2) // 2
                    key = (txt, y1 // 10)
                    if key in seen:
                        continue
                    seen.add(key)
                    rows.append({"text": txt, "y": y1, "cx": cx, "h": h,
                                 "lower": any(c.islower() for c in txt)})
            except Exception as e:
                print("  ocr loi:", type(e).__name__)
                time.sleep(1)
            n += 1
            left = int(t_end - time.time())
            if n % 20 == 0:
                print(f"  con {left:3d}s ... da ghi {len(rows)} dong", end="\r", flush=True)
            time.sleep(0.15)

    print(f"\n\nGhi xong: {len(rows)} dong chu khac nhau.\n")
    if len(rows) < 10:
        print("Qua it du lieu. Hay chay lai trong canh co nhieu hoi thoai.")
        return

    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # Thoai = co chu thuong (HUD thuong VIET HOA), va khong qua ngan
    cand = [r for r in rows if r["lower"] and len(r["text"]) >= 8]
    if not cand:
        print("Khong tim thay dong nao giong thoai. Xem file", OUT)
        return

    # Dai Y: lay nhom dong dac nhat theo hang 20px
    band = Counter(r["y"] // 20 * 20 for r in cand)
    hot = [y for y, c in band.items() if c >= max(2, band.most_common(1)[0][1] * 0.15)]
    y_min, y_max = min(hot), max(hot) + 20

    inband = [r for r in cand if y_min <= r["y"] <= y_max]
    hs = sorted(r["h"] for r in inband)
    cxs = sorted(r["cx"] for r in inband)
    h_min = max(8, int(hs[int(len(hs) * 0.05)] * 0.8))
    h_max = int(hs[int(len(hs) * 0.95)] * 1.25)
    cx_mid = cxs[len(cxs) // 2]
    tol = max(60, int(max(abs(c - cx_mid) for c in cxs) * 1.2))

    cap_top = max(0, y_min - 40)
    cap_h = (y_max - cap_top) + 60
    cap_x = max(0, cx_mid - tol - 220)
    cap_w = min(W - cap_x, (tol + 220) * 2)

    cfg = {
        "ocr_capture": [cap_x, cap_top, cap_w, cap_h],
        "ocr_filter": {"y_min": y_min, "y_max": y_max,
                       "center_x": cx_mid, "center_tol": tol,
                       "h_min": h_min, "h_max": h_max},
        "ocr_interval": 0.15,
    }

    print("=" * 62)
    print("DAN DOAN NAY VAO config.json:")
    print("=" * 62)
    print(json.dumps(cfg, ensure_ascii=False, indent=2)[1:-1].rstrip())
    print("=" * 62)
    print(f"\nDua tren {len(inband)} dong thoai trong dai y={y_min}..{y_max}.")
    print("Vai dong mau da nhan dien la thoai:")
    for r in inband[:6]:
        print(f"   y={r['y']:4d} cao={r['h']:3d} | {r['text'][:62]}")

    drop = [r for r in rows if not (y_min <= r["y"] <= y_max and r["lower"])]
    if drop:
        print(f"\n{len(drop)} dong bi loai (HUD/menu/chu trong canh). Vai vi du:")
        for r in drop[:6]:
            print(f"   y={r['y']:4d} cao={r['h']:3d} | {r['text'][:62]}")
    print(f"\nDu lieu day du: {OUT}")
    print("Neu loc sai, mo file do xem va tu chinh y_min/y_max/h_min/h_max.")


if __name__ == "__main__":
    main()
