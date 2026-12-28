#!/usr/bin/env python3
"""量十課的字排到哪裡，產生給 GPT 的作圖範圍提示詞。

    python gpt-background/build_gpt.py
"""
import io
import pathlib
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build  # noqa: E402

W, H = 3072, 2048                 # GPT 的標準橫式比例 3:2
SPREAD_W = round(H * 420 / 297)   # 跨頁本身是 1.414:1，左右各多出約 3%，套圖時會裁掉
PAD = (W - SPREAD_W) // 2
TITLE_END = 0.235                 # 左頁標題和課文的分界（從上面算）
# 作圖範圍：（說法，從上面算的起點 %），由大到小；字排到的地方不能超過起點
AREAS = [("下半部", 50), ("下面三分之一", 66.7), ("最下面五分之一", 80)]


def layout(data):
    """課文排在 3:2 白底上時，字的遮罩"""
    with tempfile.TemporaryDirectory() as tmp:
        png = pathlib.Path(tmp) / "text.png"
        build.compile_pdf({**data, "halo": "#ffffff"}, "text", png, format="png", ppi=H / 297 * 25.4)
        text = Image.open(io.BytesIO(png.read_bytes())).convert("RGBA").resize((SPREAD_W, H))
    page = Image.new("RGBA", (W, H), "white")
    page.alpha_composite(text, (PAD, 0))
    return np.array(page.convert("L")) < 250


def text_bottom(mask, x0, x1, y0=0):
    """這一塊的字排到多低，從上面算的 %"""
    rows = np.where(mask[int(y0 * H):, int(x0 * W):int(x1 * W)].any(1))[0]
    return 100 * (rows[-1] / H + y0)


def area(bottom):
    """字下面放得下的最大作圖範圍"""
    for words, top in AREAS:
        if bottom <= top:
            return words
    raise SystemExit(f"字排到 {bottom:.0f}%，下面放不下圖")


def comic(number, panels):
    """漫畫版一格一張圖，尺寸和範圍寫在課文檔每一格的 gpt，不用量"""
    lines = [f"第 {number} 課：漫畫，不是一張跨頁，一格一張圖，一共 {len(panels)} 張"]
    return "\n".join(lines + [f"- 第 {i} 張：{p['gpt']}" for i, p in enumerate(panels, 1)])


def make(number):
    data = build.load(HERE.parent / "lessons" / f"{number:02d}.yaml")
    if data["comic"]:
        return comic(number, data["comic"]["panels"]), None
    mask = layout(data)
    bottoms = text_bottom(mask, 0, .5, TITLE_END), text_bottom(mask, .5, 1)
    left, right = map(area, bottoms)
    where = f"左右兩頁都是{left}" if left == right else f"左頁{left}、右頁{right}"
    return f"第 {number} 課：{where}", bottoms


HEAD = """# 十課作圖範圍提示詞

十課都在這段，貼給 GPT 一次就好。角色、場景和畫風直接跟 GPT 說。
"""


def main():
    lessons = sorted(int(p.stem) for p in (HERE.parent / "lessons").glob("[0-9][0-9].yaml"))
    lines = []
    for n in lessons:
        line, bottoms = make(n)
        lines.append(line)
        print(line, "字排到 %.1f%% / %.1f%%" % bottoms if bottoms else "")
    body = (HERE / "prompt.txt").read_text(encoding="utf-8").format(
        areas="\n".join(lines), draw=f"先畫第 {lessons[0]} 課。").strip()
    out = HERE / "output"
    out.mkdir(exist_ok=True)
    (out / "十課提示詞.md").write_text(f"{HEAD}\n```text\n{body}\n```\n", encoding="utf-8")


if __name__ == "__main__":
    main()
