#!/usr/bin/env python3
"""把 lessons/*.yaml 做成 PDF。

    python build.py            全部
    python build.py 1 8        只做第 1、8 課
    python build.py 1 --bleed 3   四邊加 3mm 出血（送印刷廠用）
"""
import argparse
import io
import json
import pathlib
import sys
import tempfile

import typst
import yaml
from PIL import Image

import zhuyin

ROOT = pathlib.Path(__file__).resolve().parent
PUNCT = set("，。、！？：；～~（）「」—…")
MAX_LINES = 4
BANDS = 30                      # 每頁由上到下取幾次底色，漸層的背景才會跟著變
INK = (31, 26, 23)               # 和 template 的 ink 一樣


def units(line, where):
    """一行課文 + 台羅 → 一個個排版單位"""
    syllables = zhuyin.split_tl(line["tl"])
    out, n = [], 0
    for ch in line["text"].strip():
        if ch.isspace():
            if out and out[-1]["kind"] != "gap":
                out.append({"kind": "gap"})
        elif ch in PUNCT:
            out.append({"kind": "punct", "text": ch})
        else:
            if n < len(syllables):
                out.append({"kind": "han", "text": ch, "tl": syllables[n],
                            **zhuyin.convert(syllables[n])})
            n += 1
    if n != len(syllables):
        sys.exit(f"{where}「{line['text']}」有 {n} 個漢字，但台羅有 {len(syllables)} 個音節")
    return out


def load(path):
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    for side in ("left", "right"):
        if len(raw[side]) > MAX_LINES:
            sys.exit(f"{path.name} 的 {side} 有 {len(raw[side])} 行，一頁最多 {MAX_LINES} 行")
    bg = raw.get("background", "default.svg")
    bg = bg if isinstance(bg, list) else [bg]
    for b in bg:
        if not (ROOT / "backgrounds" / b).is_file():
            sys.exit(f"{path.name} 要的背景 backgrounds/{b} 找不到")
    return {
        "number": raw["number"],
        "title": units(raw["title"], path.name),
        "left": [units(l, path.name) for l in raw["left"]],
        "right": [units(l, path.name) for l in raw["right"]],
        "background": [f"/backgrounds/{b}" for b in bg],
        "veil": raw.get("veil", 0),
        "halo": raw.get("halo"),
        "comic": raw.get("comic"),        # 漫畫版的格子，只有做成漫畫的課才寫
    }


def luminance(rgb):
    c = [v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def base_color(area, veil):
    """這塊背景裡面積最大的顏色。底色太深時往白色調，黑字才讀得出來"""
    raw = area.tobytes()
    pixels = list(zip(raw[::3], raw[1::3], raw[2::3]))
    groups = {}
    for p in pixels:
        groups.setdefault(tuple(v // 16 for v in p), []).append(p)
    center = max(groups, key=lambda k: len(groups[k]))
    near = [p for k, g in groups.items() if all(abs(a - b) <= 1 for a, b in zip(k, center)) for p in g]
    rgb = [sum(p[i] for p in near) / len(near) for i in range(3)]
    rgb = [v + (255 - v) * veil / 100 for v in rgb]
    while (luminance(rgb) + 0.05) / (luminance(INK) + 0.05) < 7:
        rgb = [v + (255 - v) * 0.1 for v in rgb]
    return "#%02x%02x%02x" % tuple(round(v) for v in rgb)


def halo_colors(data):
    """字的描邊顏色：左頁、右頁各一串，由上到下"""
    if data["halo"]:
        h = data["halo"]
        return [[c] for c in (h if isinstance(h, list) else [h, h])]
    png = typst_compile(data, "background", None, format="png", ppi=18)
    img = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = img.size
    half = h * 14 / 297            # 一行字大約高 28mm
    out = []
    for x in (0, w - w // 2):
        mids = [(i + 0.5) * h / BANDS for i in range(BANDS)]
        out.append([base_color(img.crop((x, max(0, int(m - half)), x + w // 2, min(h, int(m + half)))),
                               data["veil"]) for m in mids])
    return out


def comic_halos(comic):
    """漫畫版：每一格的描邊顏色取自那一格放字的地方"""
    for p in comic["panels"]:
        if not p.get("picture") or p.get("halo"):
            continue
        img = Image.open(ROOT / "backgrounds" / p["picture"]).convert("RGB")
        xs, ys = zip(*p["shape"])
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        scale = min(img.width / w, img.height / h)          # 和 template 一樣置中鋪滿
        ox, oy = (img.width - w * scale) / 2, (img.height - h * scale) / 2
        x, y, qw, qh = p["quiet"][0]
        x, y = ox + (x - min(xs)) * scale, oy + (y - min(ys)) * scale
        area = img.crop([max(0, int(v)) for v in (x, y, x + qw * scale, y + qh * scale)])
        area.thumbnail((200, 200))
        p["halo"] = base_color(area, 0)


def compile_pdf(data, mode, output, bleed=0, **kw):
    if data.get("comic"):
        comic_halos(data["comic"])
    typst_compile({**data, "halo": halo_colors(data)}, mode, output, bleed, **kw)


def typst_compile(data, mode, output, bleed=0, **kw):
    data = {k: v for k, v in data.items() if v is not None}
    # Typst 只讀專案資料夾裡的檔案，所以暫存檔放在這裡，做完就刪
    with tempfile.NamedTemporaryFile("w", suffix=".json", dir=ROOT, encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        f.flush()
        return typst.compile(ROOT / "template" / "spread.typ", output=output, root=ROOT,
                             font_paths=[ROOT / "fonts"], ignore_system_fonts=True,
                             sys_inputs={"data": "/" + pathlib.Path(f.name).name,
                                         "mode": mode, "bleed": str(bleed)}, **kw)


def main():
    ap = argparse.ArgumentParser(description="台語教材跨頁")
    ap.add_argument("lesson", nargs="*", type=int, help="課次，不寫就全部做")
    ap.add_argument("--bleed", type=float, default=0, help="出血 mm，送印刷廠通常是 3")
    args = ap.parse_args()

    paths = [ROOT / "lessons" / f"{n:02d}.yaml" for n in args.lesson] \
        or sorted((ROOT / "lessons").glob("*.yaml"))
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    for p in paths:
        if not p.is_file():
            sys.exit(f"找不到 {p.relative_to(ROOT)}")
        data = load(p)
        tag = f"{p.stem}{'-bleed' if args.bleed else ''}"
        compile_pdf(data, "spread", out / f"{tag}-spread.pdf", args.bleed)
        compile_pdf(data, "pages", out / f"{tag}-pages.pdf", args.bleed)
        print(f"第 {data['number']} 課 → output/{tag}-spread.pdf（跨頁）、output/{tag}-pages.pdf（左右兩頁）")


if __name__ == "__main__":
    main()
