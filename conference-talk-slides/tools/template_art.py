"""Original, editable DrawingML artwork for Research Skills. SPDX-License-Identifier: MIT.

All coordinates are in points on a 960 x 540 canvas. No artwork is read from disk.
Adjacent strokes of the same material share a shape to keep the master editable.
"""

from math import cos, exp, pi, sin, tau
from xml.sax.saxutils import quoteattr

# Chinese name, title, accent, secondary, pale, cover surface, cover text.
PALETTES = {
    "tideline": ("汀线", "0C4145", "096761", "C56242", "E1F1EC", "F7F6EE", "0A3C40"),
    "dusk": ("江映", "37203D", "7A2C56", "E27D54", "F9EAF0", "241535", "FFFFFF"),
    "aperture": ("光阑", "0C2B4B", "155D88", "008D9A", "E0F2FA", "081A32", "F6FCFF"),
    "folio": ("书页", "4C1D26", "863145", "B47235", "F8EDE1", "F9F4EA", "521927"),
    "meridian": ("经纬", "2F2154", "583A89", "007B83", "EDEAF7", "24173E", "FEFCFF"),
    "margin": ("白序", "3A2A43", "724264", "AE7453", "F2EAF2", "FFFCFA", "38233E"),
}
DARK = {"dusk", "aperture", "meridian"}


def emu(n):
    # Round transcendentals before converting to drawing units for reproducibility.
    return round(round(n, 5) * 12700)


def fill(paint):
    if paint is None:
        return "<a:noFill/>"
    if isinstance(paint, str):
        return f'<a:solidFill><a:srgbClr val="{paint}"/></a:solidFill>'
    angle, *colors = paint
    stops = "".join(
        f'<a:gs pos="{round(i * 100000 / (len(colors) - 1))}"><a:srgbClr val="{c}"/></a:gs>'
        for i, c in enumerate(colors)
    )
    return (
        f'<a:gradFill rotWithShape="1"><a:gsLst>{stops}</a:gsLst>'
        f'<a:lin ang="{int(angle * 60000)}" scaled="1"/></a:gradFill>'
    )


def xfrm(x, y, w, h):
    return f'<a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'


def curve(start, c1, c2, end, steps=48):
    def point(t):
        s = 1 - t
        return tuple(
            s**3 * a + 3 * s * s * t * b + 3 * s * t * t * c + t**3 * d
            for a, b, c, d in zip(start, c1, c2, end)
        )

    return [point(i / steps) for i in range(steps + 1)]


def arc(x, y, r, a=0, b=tau, n=64):
    return [
        (x + r * cos(a + (b - a) * i / n), y + r * sin(a + (b - a) * i / n)) for i in range(n + 1)
    ]


class Art:
    def __init__(self):
        self.shapes = []

    def _shape(self, name, box, geometry, paint, ink=None, width=1):
        idx = 100 + len(self.shapes)
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{idx}" name={quoteattr(name)}/>'
            f"<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>{xfrm(*box)}{geometry}{fill(paint)}"
            f'<a:ln w="{emu(width)}" cap="rnd">{fill(ink)}<a:round/></a:ln>'
            "<a:effectLst/></p:spPr></p:sp>"
        )

    def block(self, name, box, paint, kind="rect"):
        self._shape(name, box, f'<a:prstGeom prst="{kind}"><a:avLst/></a:prstGeom>', paint)

    def disk(self, name, x, y, r, paint):
        self.block(name, (x - r, y - r, 2 * r, 2 * r), paint, "ellipse")

    def lines(self, name, paths, ink, width=1, paint=None):
        xs, ys = zip(*(pt for path in paths for pt in path))
        x, y = min(xs), min(ys)
        w, h = max(0.01, max(xs) - x), max(0.01, max(ys) - y)
        ops = []
        for path in paths:
            for i, (px, py) in enumerate(path):
                verb = "lnTo" if i else "moveTo"
                ops.append(f'<a:{verb}><a:pt x="{emu(px - x)}" y="{emu(py - y)}"/></a:{verb}>')
            if paint is not None:
                ops.append("<a:close/>")
        geom = (
            "<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>"
            '<a:rect l="l" t="t" r="r" b="b"/><a:pathLst>'
            f'<a:path w="{emu(w)}" h="{emu(h)}">{"".join(ops)}</a:path></a:pathLst></a:custGeom>'
        )
        self._shape(name, (x, y, w, h), geom, paint, ink, width)

    def polygon(self, name, points, paint):
        self.lines(name, [points], None, paint=paint)

    def xml(self):
        return "".join(self.shapes)


def inlet(a, dark):
    """Sine ridges with local detail, reflected light and a widening estuary."""
    if dark:
        a.block("深色天光", (0, 0, 960, 402), (90, "190E33", "361B50", "792A60", "E4635A", "FFD093"))
        a.disk("落日", 480, 366, 31, (90, "FFF4C2", "FFB672"))
        palettes = [
            ("B85362", "EE8068"),
            ("883356", "B75169"),
            ("572449", "873557"),
            ("301B3C", "5B2845"),
        ]
        water = (90, "F59876", "9B3F63", "49204C", "271532")
        light = "FFD6A1"
    else:
        a.block("宣纸色天光", (0, 0, 960, 402), (90, "F4F4EC", "FDF9EE", "E5EEE2"))
        a.disk("丹霞", 752, 171, 39, (95, "EC885A", "C45B42"))
        palettes = [
            ("B7D3C8", "EEF1E7"),
            ("83B2AB", "DEEBE0"),
            ("468D8B", "C0DCD0"),
            ("1C6266", "90BAB1"),
        ]
        water = (90, "CCE1D9", "F9F5E8", "91C8BB")
        light = "FCFAEF"
    for layer, colors in enumerate(palettes):
        ridge = []
        for u in range(161):
            x = 6 * u
            t = x / 960
            weight = (abs(t - 0.5) * 2) ** 1.2 if dark else 0.17 + 0.83 * t**3
            wave = sum(
                ampl * sin(freq * t + layer * phase)
                for ampl, freq, phase in [
                    (15, 14, 2.9),
                    (10, 26, -1.8),
                    (4, 74, 5),
                    (2.1, 142, -2),
                    (0.95, 361, 3),
                ]
            )
            y = 369 + layer * 8 - weight * ((84 - 12 * layer if dark else 207 - 26 * layer) + wave)
            ridge.append((x, y))
        a.polygon(f"山脊 {layer + 1}", ridge + [(960, 403), (0, 403)], (90, *colors))
        if not dark:
            a.lines(
                f"等高线 {layer + 1}",
                [[(x, y + i * (1.5 + 0.5 * cos(x / 40))) for x, y in ridge] for i in (1, 3)],
                "D5E8D9",
                0.38,
            )
    a.block("水面", (0, 399, 960, 141), water)
    center = 480 if dark else 653
    ripples = []
    for k in range(52):
        y = 400 + k**1.27 * 0.84
        cx = center + sin(3.71 * k) * (k + 16)
        half = (11 + k * 1.4) * (1 + 0.48 * sin(6.7 * k))
        ripples.append([(cx - half, y), (cx + half, y)])
    a.lines("日影", ripples, light, 0.86)
    for i in range(3):
        side = -1 if i == 1 else 1
        reach = [383, 541, 674][i]
        tip = (reach if side == -1 else 960 - reach, 412 + i * 46)
        edge = 0 if side == -1 else 960
        top = (edge, [335, 365, 433][i])
        shape = curve(top, (edge - side * 180, top[1] - 5), (tip[0] + side * 97, tip[1] - 13), tip)
        for j, (x, y) in enumerate(shape):
            shape[j] = x, y + sin(j * pi / 48) * (6 * sin(0.29 * j + i) + 1.3 * cos(1.2 * j))
        shape += curve(
            tip,
            (tip[0] + side * 32, tip[1] + 7),
            (edge - side * 105, tip[1] + 4),
            (edge, min(tip[1] + 43, 540)),
        )
        if i == 2:
            shape[49:] = [
                (422, 511),
                (565, 513),
                (647, 521),
                (679, 525),
                (598, 534),
                (529, 540),
                (960, 540),
            ]
        gradient = (
            [("683055", "402044"), ("301B3F", "211432"), ("261531", "160F2A")]
            if dark
            else [("39857D", "73A793"), ("337467", "76A292"), ("145050", "093A41")]
        )
        a.polygon(f"岸线 {i + 1}", shape, (60, *gradient[i]))
        a.lines(f"滩涂 {i + 1}", [shape[:49]], "BE765F" if dark else "C9D4AC", 0.72)
    if not dark:
        for x, y, r in [(635, 233, 9), (661, 225, 6), (677, 236, 5)]:
            a.lines(
                "飞鸟",
                [
                    [
                        (x - r, y - 2),
                        (x - r * 0.6, y - 2),
                        (x, y + 1),
                        (x + r * 0.4, y - 3),
                        (x + r, y - 5),
                    ]
                ],
                "345B59",
                0.9,
            )


def optics(a):
    """Radial glass, shutter blades and a graduated rim."""
    x, y = 742, 270
    a.block("深蓝光场", (0, 0, 960, 540), (15, "071529", "0B233C", "154566"))
    for i, (r, p) in enumerate(
        [
            (214, (40, "3B718C", "05111E", "91BBCB")),
            (211, (25, "153D58", "071322", "184663")),
            (187, (60, "538CA5", "0D1E35", "7DCBCE")),
            (184, (90, "03111E", "1C4764")),
        ]
    ):
        a.disk(f"镜筒 {i + 1}", x, y, r, p)
    ticks = []
    for i in range(120):
        ang = i * tau / 120
        ticks.append([(x + r * cos(ang), y + r * sin(ang)) for r in (194 if i % 5 else 189, 201)])
    a.lines("刻度", ticks, "70ABBB", 0.7)
    for i in range(9):
        angle = i * tau / 9
        outer = arc(x, y, 171, angle, angle + tau / 9, 16)
        inner = arc(x, y, 79, angle + 1.83, angle + 1.83 - tau / 9, 12)
        a.polygon(f"叶片 {i + 1}", outer + inner, ((i * 40 + 75) % 360, "386D8A", "1C4364", "0A253F"))
        a.lines(f"叶缘 {i + 1}", [[outer[0], inner[-1]]], "86C1CF", 0.66)
    a.disk("透镜", x, y, 78, (55, "50D5D0", "133B61", "061426", "174E7B"))
    a.disk("透镜内面", x, y, 62, (235, "158B9E", "061326", "0E2745"))
    a.lines(
        "高光",
        [arc(x, y, 165, 3.46, 4.88), arc(x, y, 205, 0.62, 1.65), arc(x, y, 69, 3.55, 4.65)],
        "9FEAF1",
        1.4,
    )
    a.disk("入射光", x - 28, y - 28, 13, (60, "B6FEFF", "4CBCCE", "153357"))
    a.disk("反光", x + 29, y + 27, 5, "6AC7DB")


def pages(a):
    a.block("书脊", (567, 0, 393, 540), (15, "44101C", "79293B", "3C1121"))
    a.lines("烫金细线", [[(578, 0), (578, 540)], [(583, 0), (583, 540)]], "C59468", 0.65)
    for i in range(12):
        t = i / 11
        x, y = 697 + 233 * (1 - (1 - t) ** 1.55), 54 + 192 * t
        top = (610, 245)
        upper = curve(top, (631 + 150 * t, 119 + 85 * t), (x - 40, y - 4 - 73 * t), (x, y))
        lower = [(u, v + 255) for u, v in upper]
        a.polygon(
            f"纸页 {i + 1}",
            upper + list(reversed(lower)),
            (83, "FFF1CC", "C39360", "7D4635", "C1976E"),
        )
        a.lines(f"页边 {i + 1}", [upper, [(x, y), lower[-1]]], "FBE5B7", 1.15)
    a.lines("锁线", [[(610, 245), (610, 500)]], "EED2A3", 2)
    a.lines("页眉", [[(54, 55), (512, 55)]], "B38059", 0.75)


def weave(a):
    a.block("深紫色场", (0, 0, 960, 540), (8, "1C1533", "2A2050", "463571"))

    def coord(t, v):
        height = 119 * exp(-(((t - 0.49) * 4.8) ** 2) - ((v - 0.34) * 2.9) ** 2)
        height += 69 * exp(-(((t - 0.85) * 5.6) ** 2) - ((v - 0.79) * 4.3) ** 2)
        return 535 + t * 336 + v * 77, 245 + v * 240 - 119 * t - height + 20 * sin(t * 7 + v * 2)

    for i in range(31):
        v = i / 30
        path = [coord(j / 70, v) for j in range(71)]
        a.lines(
            f"纬线 {i + 1}",
            [path],
            "66D5CF" if i in (10, 24) else "B3A3DB",
            1.7 if i in (10, 24) else 0.52,
        )
    for i in range(36):
        t = i / 35
        a.lines(f"经线 {i + 1}", [[coord(t, j / 60) for j in range(61)]], "8C7BB9", 0.5)
    for u, v in [(17, 10), (30, 24), (8, 24)]:
        x, y = coord(u / 35, v / 30)
        a.lines("测量垂线", [[(x, y - 43), (x, y)]], "F2CB95", 0.8)
        a.disk("取样点", x, y, 4.5, "FFD997")


def corner(a):
    a.block("书眉", (51, 54, 858, 0.8), "CCBDCA")
    for i, (light, base) in enumerate(
        [
            ("F0E8EF", "E4D5E5"),
            ("ECD9E4", "D3ABBE"),
            ("D7C1D7", "BC97B7"),
            ("BE98B3", "915D84"),
            ("905277", "6B405F"),
            ("6D3B5A", "3B233F"),
        ]
    ):
        t = i / 5
        start = (461 + t * 358, 540)
        fold = (718 + t * 166, 306 + t * 158)
        end = (960, 68 + t * 323)
        path = curve(start, (637 + t * 227, 498 + t * 20), (629 + t * 230, 383 + t * 134), fold)
        path += curve(fold, (807 + t * 109, 229 + t * 173), (910 + t * 12, 245 + t * 169), end)
        a.polygon(f"折角 {i + 1}", path + [(960, 540)], (39, light, base))
        a.lines(f"折痕 {i + 1}", [path], "FEF8F0", 1.4)
    a.lines("装订线", [[(54, 476), (232, 476)]], "B07B50", 1.2)


def decoration(key, role):
    a = Art()
    _, title, accent, second, tint, paper, _ = PALETTES[key]
    if role in ("cover", "section"):
        if key in ("dusk", "tideline"):
            inlet(a, key == "dusk")
        else:
            a.block("深色背景" if key in DARK else "纸色", (0, 0, 960, 540), paper)
            {"folio": pages, "aperture": optics, "meridian": weave, "margin": corner}[key](a)
        x = 451 if key == "dusk" else 54
        ink = {"dusk": "FFBC96", "aperture": "74E2F1", "meridian": "8BE7D8"}.get(key, accent)
        a.block("引题", (x, 98, 42, 3), ink)
        a.block("引题短线", (x + 47, 98, 11, 3), ink)
    else:
        a.block("页眉", (17, 42, 4, 27), accent)
        a.block("引线", (50, 432, 860, 0.9), tint)
        a.block("结论标记", (50, 432, 42, 1.5), accent)
        if key == "tideline":
            a.lines(
                "水波",
                [
                    curve((820, 22 + i * 5), (868, 23 + i * 5), (873, 3 + i * 5), (910, 13 + i * 5))
                    for i in range(3)
                ],
                accent,
                1,
            )
        elif key == "dusk":
            a.block("霞光", (0, 531, 960, 9), (0, "F59066", "AA395B", "4B2652"))
        elif key == "aperture":
            a.lines("光圈", [arc(888, 28, r, 2.96, 6.45, 24) for r in (11, 16, 21)], accent, 1.2)
        elif key == "folio":
            a.block("细书眉", (0, 0, 960, 5), title)
            a.block("金边", (0, 6, 960, 0.9), second)
        elif key == "meridian":
            a.lines("经纬", [[(840 + i * 8, 30), (852 + i * 8, 10)] for i in range(7)], accent, 1)
        else:
            for i, c in enumerate((tint, "C4A4C2", accent)):
                d = 59 - i * 16
                a.polygon("折页", [(960 - d, 0), (960, d), (960, 0)], c)
        if role == "evidence":
            a.block("读数侧栏", (654, 123, 256, 296), tint)
            a.block("读数强调线", (654, 123, 4, 296), accent)
        elif role == "process":
            for j in range(3):
                x = 50 + j * 294
                a.block("步骤线", (x, 163, 270, 3), accent if j != 1 else second)
        elif role == "sequence":
            a.block("次序分栏", (221, 121, 1.3, 287), tint)
    return a.xml()
