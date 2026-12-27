"""The Penguin on the Night Shift at the Tiny Lighthouse.

Stdlib-only PNG renderer (zlib + struct), 1024x1024.
Drawn at 2x and box-downsampled for smooth edges.
"""
import math
import os
import struct
import zlib

W = H = 1024
S = 2  # supersample factor
FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "11111 00100 00100 00100 00100 00100 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


class Canvas:
    def __init__(self):
        self.w, self.h = W * S, H * S
        self.px = bytearray(self.w * self.h * 3)

    def _row(self, y, x0, x1, c):
        x0 = max(0, x0); x1 = min(self.w - 1, x1)
        if x1 < x0 or y < 0 or y >= self.h:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, c):
        for yy in range(int(y * S), int((y + h) * S)):
            self._row(yy, int(x * S), int((x + w) * S) - 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            t = ((yy / S) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._row(yy, int((cx - dx) * S), int((cx + dx) * S), c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            xs = []
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                self._row(yy, int(a * S), int(b * S), c)

    def line(self, x1, y1, x2, y2, wdt, c):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, c)

    def text(self, x, y, s, cell, c):
        cx = x
        for ch in s.upper():
            rows = FONT[ch].split()
            for r, row in enumerate(rows):
                for col, bit in enumerate(row):
                    if bit == "1":
                        self.rect(cx + col * cell, y + r * cell, cell, cell, c)
            cx += 6 * cell
        return cx - cell

    def text_w(self, s, cell):
        return len(s) * 6 * cell - cell


def save_png(cv, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * cv.w + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += cv.px[i]; g += cv.px[i + 1]; b += cv.px[i + 2]
            raw += bytes((r // 4, g // 4, b // 4))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def draw():
    cv = Canvas()
    # night sky gradient
    top, bot = (16, 24, 64), (38, 84, 110)
    for y in range(0, 760):
        t = y / 760
        cv.rect(0, y, W, 1, tuple(int(top[i] + (bot[i] - top[i]) * t)
                                   for i in range(3)))
    # stars (deterministic scatter)
    seed = 12345
    for _ in range(160):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 560
        r = 2 + (seed % 3)
        cv.circle(x, y, r, (255, 244, 200))
    # moon + crescent shadow
    cv.circle(888, 118, 58, (255, 238, 170))
    cv.circle(916, 100, 50, (22, 34, 76))
    # sea
    cv.rect(0, 742, W, 282, (18, 74, 102))
    for i, y in enumerate(range(786, 1000, 44)):
        for x in range(30 + (i % 2) * 70, 1000, 150):
            cv.line(x, y, x + 56, y, 7, (92, 168, 196))
    # light beams from lamp (drawn before lighthouse/penguin)
    cv.poly([(322, 300), (40, 640), (150, 700)], (250, 226, 140))
    cv.poly([(322, 300), (760, 560), (700, 650)], (244, 214, 120))
    # rocky island
    cv.ellipse(400, 830, 360, 120, (74, 82, 104))
    cv.ellipse(400, 800, 320, 100, (96, 106, 130))
    cv.ellipse(250, 780, 90, 42, (120, 130, 152))
    cv.ellipse(560, 792, 80, 36, (120, 130, 152))
    # tiny lighthouse (striped, tapered)
    for i, c in enumerate([(232, 76, 70), (250, 248, 240)] * 3):
        y0 = 690 - i * 62
        wdt = 118 - i * 9
        cv.poly([(322 - wdt / 2, y0), (322 + wdt / 2, y0),
                 (322 + (wdt - 9) / 2, y0 - 62),
                 (322 - (wdt - 9) / 2, y0 - 62)], c)
    cv.rect(296, 596, 52, 66, (90, 52, 44))          # door
    cv.circle(322, 622, 5, (255, 210, 90))           # knob
    cv.rect(262, 318, 120, 18, (52, 58, 80))         # gallery
    cv.rect(278, 252, 88, 68, (255, 214, 92))        # lamp room glow
    cv.rect(314, 252, 16, 68, (52, 58, 80))
    cv.circle(322, 286, 24, (255, 246, 190))
    cv.poly([(258, 254), (386, 254), (322, 190)], (200, 56, 56))  # roof
    cv.circle(322, 186, 11, (255, 210, 90))
    # sleepy little boat, bottom-left, guided by the beam
    cv.poly([(70, 902), (300, 902), (262, 956), (112, 956)], (166, 92, 54))
    cv.rect(70, 888, 230, 16, (196, 116, 66))
    cv.rect(176, 742, 10, 150, (110, 72, 44))
    cv.poly([(192, 752), (192, 884), (282, 884)], (250, 244, 226))
    cv.poly([(170, 770), (170, 884), (96, 884)], (240, 220, 196))
    cv.line(226, 812, 248, 812, 6, (70, 60, 60))     # closed sleepy eye
    cv.circle(252, 834, 10, (244, 170, 150))         # cheek
    cv.text(96, 688, "Z", 6, (150, 196, 242))
    cv.text(138, 638, "Z", 9, (150, 196, 242))
    cv.text(192, 574, "Z", 13, (150, 196, 242))
    # ---- the penguin keeper, big and warm, right of the lighthouse ----
    cv.ellipse(690, 872, 66, 22, (244, 150, 52))     # feet
    cv.ellipse(812, 872, 66, 22, (244, 150, 52))
    cv.ellipse(752, 640, 168, 238, (36, 44, 66))     # body
    cv.ellipse(752, 682, 118, 182, (250, 248, 242))  # belly
    cv.poly([(612, 560), (540, 720), (596, 748), (646, 620)],
            (36, 44, 66))                            # left flipper down
    cv.poly([(856, 536), (952, 618), (916, 682), (836, 608)],
            (36, 44, 66))                            # right flipper raised
    cv.ellipse(752, 448, 104, 92, (250, 248, 242))   # face patch
    cv.line(692, 448, 724, 448, 9, (36, 44, 66))     # sleepy closed eyes
    cv.line(780, 448, 812, 448, 9, (36, 44, 66))
    cv.circle(678, 492, 20, (246, 178, 158))         # cheeks
    cv.circle(826, 492, 20, (246, 178, 158))
    cv.poly([(722, 478), (782, 478), (752, 516)], (244, 150, 52))  # beak
    # beanie with pompom
    cv.ellipse(752, 382, 118, 62, (214, 64, 72))
    cv.rect(634, 382, 236, 34, (178, 44, 56))
    cv.circle(752, 316, 30, (250, 248, 242))
    # scarf
    cv.rect(640, 522, 224, 42, (214, 64, 72))
    cv.rect(640, 522, 224, 12, (250, 200, 90))
    cv.poly([(822, 556), (884, 556), (872, 690), (812, 676)], (214, 64, 72))
    cv.line(820, 682, 828, 712, 7, (250, 200, 90))
    cv.line(846, 688, 852, 718, 7, (250, 200, 90))
    cv.line(870, 690, 874, 720, 7, (250, 200, 90))
    # mug of cocoa in raised flipper + steam
    cv.rect(886, 600, 72, 62, (250, 200, 90))
    cv.ellipse(968, 631, 17, 23, (250, 200, 90))
    cv.ellipse(968, 631, 9, 14, (38, 84, 110))
    cv.rect(886, 600, 72, 14, (120, 72, 40))
    for x in (906, 932):
        cv.line(x, 596, x - 8, 566, 6, (220, 236, 248))
        cv.line(x - 8, 566, x + 4, 538, 6, (220, 236, 248))
    # wooden sign
    cv.rect(540, 916, 16, 76, (110, 72, 44))
    cv.rect(928, 916, 16, 76, (110, 72, 44))
    cv.rect(478, 896, 522, 76, (146, 96, 56))
    cv.rect(478, 896, 522, 10, (176, 122, 74))
    label = "NIGHT SHIFT"
    cell = 6
    cv.text(739 - cv.text_w(label, cell) // 2, 912, label, cell,
            (255, 240, 200))
    return cv


def main():
    os.makedirs("/output", exist_ok=True)
    save_png(draw(), "/output/entry.png")


if __name__ == "__main__":
    main()
