#!/usr/bin/env python3
"""產生給 GPT 畫背景用的白底位置圖和提示詞。

    python gpt-background/build_gpt.py         十課全部
    python gpt-background/build_gpt.py 1 8     只做第 1、8 課（不更新合併檔和 zip）
"""
import io
import pathlib
import sys
import tempfile
import zipfile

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
    """白底 3:2 位置圖，和字的遮罩"""
    with tempfile.TemporaryDirectory() as tmp:
        png = pathlib.Path(tmp) / "text.png"
        build.compile_pdf(data, "text", png, format="png", ppi=H / 297 * 25.4)
        text = Image.open(io.BytesIO(png.read_bytes())).convert("RGBA").resize((SPREAD_W, H))
    page = Image.new("RGBA", (W, H), "white")
    page.alpha_composite(text, (PAD, 0))
    page = page.convert("RGB")
    return page, np.array(page.convert("L")) < 250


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


def make(number):
    data = build.load(HERE.parent / "lessons" / f"{number:02d}.yaml")
    page, mask = layout(data)
    bottoms = text_bottom(mask, 0, .5, TITLE_END), text_bottom(mask, .5, 1)
    left, right = map(area, bottoms)
    where = f"左右兩頁都是{left}" if left == right else f"左頁{left}、右頁{right}"
    title = "".join(u.get("text", "") for u in data["title"])
    return f"第{number:02d}課-{title.replace('，', '')}", page, f"第 {number} 課：{where}", bottoms


def prompt(lines, draw):
    text = (HERE / "prompt.txt").read_text(encoding="utf-8")
    return text.format(areas="\n".join(lines), draw=draw)


HEAD = """# 十課作圖範圍提示詞

十課都在這段，貼給 GPT 一次就好。角色、場景和畫風直接跟 GPT 說。
"""


def main():
    lessons = sorted(int(p.stem) for p in (HERE.parent / "lessons").glob("[0-9][0-9].yaml"))
    chosen = [int(a) for a in sys.argv[1:]] or lessons
    out = HERE / "output"
    (out / "提示詞").mkdir(parents=True, exist_ok=True)
    lines, files = [], []
    for n in chosen:
        name, page, line, bottoms = make(n)
        img, txt = out / f"{name}-位置圖.png", out / "提示詞" / f"{name}-提示詞.txt"
        page.save(img, optimize=True)
        txt.write_text(prompt([line], f"請畫第 {n} 課。"), encoding="utf-8")
        files += [img, txt]
        lines.append(line)
        print(line, "字排到 %.1f%% / %.1f%%" % bottoms)
    if chosen == lessons:
        md = out / "十課提示詞.md"
        body = prompt(lines, f"先畫第 {lessons[0]} 課。").strip()
        md.write_text(f"{HEAD}\n```text\n{body}\n```\n", encoding="utf-8")
        with zipfile.ZipFile(out / "十課位置圖和提示詞.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in [md, *files]:
                z.write(f, f.relative_to(out))


if __name__ == "__main__":
    main()
