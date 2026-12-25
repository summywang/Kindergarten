#!/usr/bin/env python3
"""把 lessons/*.yaml 做成 PDF。

    python build.py            全部
    python build.py 1 8        只做第 1、8 課
    python build.py 1 --bleed 3   四邊加 3mm 出血（送印刷廠用）
"""
import argparse
import json
import pathlib
import sys
import tempfile

import typst
import yaml

import zhuyin

ROOT = pathlib.Path(__file__).resolve().parent
PUNCT = set("，。、！？：；～~（）「」—…")
MAX_LINES = 4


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
    }


def compile_pdf(data, mode, output, bleed=0, **kw):
    # Typst 只讀專案資料夾裡的檔案，所以暫存檔放在這裡，做完就刪
    with tempfile.NamedTemporaryFile("w", suffix=".json", dir=ROOT, encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        f.flush()
        typst.compile(ROOT / "template" / "spread.typ", output=output, root=ROOT,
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
