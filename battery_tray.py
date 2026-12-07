import threading, time
import hid, pystray
from PIL import Image, ImageDraw, ImageFont

DEBUG = False

# ---------- Colors ----------

def state_color(pct, charging, stale=False, normal=(255, 255, 255)):
    if pct is None or stale:
        return (150, 150, 150)
    if charging:
        return (90, 220, 90)
    if pct <= 25:
        return (255, 80, 80)
    return normal

def make_headphones(color):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.arc([6, 4, 58, 56], start=180, end=360, fill=color, width=7)
    d.rounded_rectangle([2, 28, 18, 58], radius=6, fill=color)
    d.rounded_rectangle([46, 28, 62, 58], radius=6, fill=color)
    return img

def make_mouse(color):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([15, 2, 49, 62], radius=17, outline=color, width=6)
    d.line([32, 6, 32, 26], fill=color, width=5)
    d.line([16, 29, 48, 29], fill=color, width=5)
    return img

def make_pad(color):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 14, 62, 52], radius=18, outline=color, width=5)
    d.line([17, 26, 17, 40], fill=color, width=4)
    d.line([10, 33, 24, 33], fill=color, width=4)
    d.ellipse([41, 24, 48, 31], fill=color)
    d.ellipse([49, 33, 56, 40], fill=color)
    return img

def make_number(pct, color):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, 63, 63], radius=12, fill=color)
    text = "--" if pct is None else str(pct)
    size = 36 if len(text) >= 3 else 52
    try:
        font = ImageFont.truetype("arialbd.ttf", size)
    except Exception:
        font = ImageFont.load_default()
    d.text((32, 34), text, font=font, fill=(20, 20, 20), anchor="mm")
    return img

# ---------- Headphones ----------

def read_headset():
    path = None
    for d in hid.enumerate(0x1038):
        name = d.get("product_string") or ""
        if d["interface_number"] == 3 and ("Nova 7" in name or d["product_id"] == 0x2202):
            path = d["path"]
            break
    if not path:
        return None
    dev = hid.device()
    try:
        dev.open_path(path)
        dev.write([0x00, 0xB0] + [0] * 62)
        end = time.time() + 1.5
        while time.time() < end:
            data = dev.read(64, 200)
            if not data or len(data) < 4:
                continue
            if DEBUG:
                print("headset:", list(data))
            status, level = data[3], data[2]
            if status == 0x00:
                return None
            return min(level, 4) * 25, status == 0x01
    except Exception as e:
        if DEBUG:
            print("headset błąd:", e)
    finally:
        try:
            dev.close()
        except Exception:
            pass
    return None

# ---------- Mouse ----------

LOGI = 0x046D
RECEIVERS = {0xC539, 0xC547, 0xC54D}
WIRED = {0xC094}
SWID = 0x0A

def hidpp_request(dev, idx, feat, func, params=()):
    msg = [0x11, idx, feat, (func << 4) | SWID] + list(params)
    msg += [0] * (20 - len(msg))
    dev.write(msg)
    end = time.time() + 1.0
    while time.time() < end:
        r = dev.read(20, 100)
        if not r:
            continue
        if DEBUG:
            print("mouse:", list(r))
        if r[0] not in (0x10, 0x11) or r[1] != idx:
            continue
        if r[2] in (0x8F, 0xFF):
            return None
        if r[2] == feat and (r[3] & 0x0F) == SWID:
            return r[4:]
    return None

def mouse_battery(dev, idx):
    root = hidpp_request(dev, idx, 0x00, 0, [0x10, 0x04])
    if root and root[0]:
        r = hidpp_request(dev, idx, root[0], 1)
        if r:
            pct, level, status = r[0], r[1], r[2]
            if pct == 0:
                pct = 100 if level & 8 else 70 if level & 4 else 30 if level & 2 else 10
            return pct, status in (1, 2)

    root = hidpp_request(dev, idx, 0x00, 0, [0x10, 0x00])
    if root and root[0]:
        r = hidpp_request(dev, idx, root[0], 0)
        if r:
            return r[0], r[2] in (1, 4)

    root = hidpp_request(dev, idx, 0x00, 0, [0x10, 0x01])
    if root and root[0]:
        r = hidpp_request(dev, idx, root[0], 0)
        if r:
            mv = (r[0] << 8) | r[1]
            pct = max(0, min(100, int((mv - 3500) / (4200 - 3500) * 100)))
            return pct, bool(r[2] & 0x80)
    return None

def read_mouse():
    for d in hid.enumerate(LOGI):
        pid = d["product_id"]
        if pid not in RECEIVERS | WIRED:
            continue
        if d["usage_page"] != 0xFF00 or d["usage"] != 0x0002:
            continue
        dev = hid.device()
        try:
            dev.open_path(d["path"])
            for idx in ((0xFF,) if pid in WIRED else (1, 2)):
                res = mouse_battery(dev, idx)
                if res:
                    return res
        except Exception as e:
            if DEBUG:
                print("mouse błąd:", e)
        finally:
            try:
                dev.close()
            except Exception:
                pass
    return None

# ---------- DualSense ----------

SONY = 0x054C
DS_PIDS = {0x0CE6, 0x0DF2}

def read_pad():
    for d in hid.enumerate(SONY):
        if d["product_id"] not in DS_PIDS:
            continue
        if d["usage_page"] != 0x01 or d["usage"] != 0x05:
            continue
        dev = hid.device()
        try:
            dev.open_path(d["path"])
            try:
                dev.get_feature_report(0x05, 41)
            except Exception:
                pass
            end = time.time() + 1.5
            while time.time() < end:
                data = dev.read(78, 200)
                if not data:
                    continue
                if DEBUG:
                    print("pad:", list(data))
                if data[0] == 0x01 and len(data) >= 54:
                    status = data[53]
                elif data[0] == 0x31 and len(data) >= 55:
                    status = data[54]
                else:
                    continue
                cap, state = status & 0x0F, status >> 4
                if state == 0x2:
                    return 100, True
                if state in (0x0, 0x1):
                    return min(cap * 10 + 5, 100), state == 0x1
                return None
        except Exception as e:
            if DEBUG:
                print("pad błąd:", e)
        finally:
            try:
                dev.close()
            except Exception:
                pass
    return None

# ---------- Icons ----------

class Pair:
    def __init__(self, name, draw_icon, reader, menu, keep_last=False, normal=(255, 255, 255), hide_missing=False):
        self.name, self.draw_icon, self.reader, self.keep_last = name, draw_icon, reader, keep_last
        self.normal = normal
        self.hide_missing = hide_missing
        self.last = None
        self.ico = pystray.Icon(name + "_ico", draw_icon(state_color(None, False)), name, menu=menu)
        self.num = pystray.Icon(name + "_num", make_number(None, state_color(None, False)), name, menu=menu)

    def update(self):
        r = self.reader()
        if r is None and self.hide_missing:
            self.ico.visible = False
            self.num.visible = False
            return
        stale = False
        if r:
            self.last = r
        elif self.keep_last and self.last:
            r, stale = self.last, True
        pct, chg = r if r else (None, False)
        color = state_color(pct, chg, normal=self.normal)
        if pct is None:
            title = f"{self.name}: brak połączenia"
        else:
            title = f"{self.name}: {pct}%" + (" (ładowanie)" if chg else "") + (" (ostatni odczyt)" if stale else "")
        self.ico.icon = self.draw_icon(color)
        self.num.icon = make_number(pct, color)
        self.ico.title = self.num.title = title
        if self.hide_missing:
            self.ico.visible = True
            self.num.visible = True

running = True
pairs = []

def quit_all(icon=None, item=None):
    global running
    running = False
    for p in pairs:
        p.ico.stop()
        p.num.stop()

menu = pystray.Menu(pystray.MenuItem("Zamknij", quit_all))
pairs.append(Pair("Arctis Nova 7", make_headphones, read_headset, menu))
pairs.append(Pair("Superlight", make_mouse, read_mouse, menu, keep_last=True, normal=(115, 115, 115)))
pairs.append(Pair("DualSense", make_pad, read_pad, menu, hide_missing=True))

hidden_at_start = set()
for p in pairs:
    if p.hide_missing:
        hidden_at_start.update([p.ico, p.num])

def updater():
    while running:
        for p in pairs:
            p.update()
        time.sleep(15)

def on_start(icon):
    if icon not in hidden_at_start:
        icon.visible = True
    threading.Thread(target=updater, daemon=True).start()

# ---------- Icons order ----------

REVERSE_ORDER = False

order = []
for p in pairs:
    order += [p.ico, p.num]
if REVERSE_ORDER:
    order.reverse()

for icon in order[:-1]:
    icon.run_detached(setup=(lambda i: None) if icon in hidden_at_start else None)
    time.sleep(0.5)
time.sleep(0.5)
order[-1].run(setup=on_start)
