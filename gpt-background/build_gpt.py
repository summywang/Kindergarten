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
import yaml
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build  # noqa: E402

W, H = 3072, 2048                 # GPT 的標準橫式比例 3:2
SPREAD_W = round(H * 420 / 297)   # 跨頁本身是 1.414:1，左右各多出約 3%，套圖時會裁掉
PAD = (W - SPREAD_W) // 2
TITLE_END = 0.235                 # 左頁標題和課文的分界（從上面算）
NAMES = "一二三四五六七八九十"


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


def placement(left, right):
    """看左右頁的字排到多低，用白話說畫面重點放哪裡、哪裡留白"""
    if left > 70:                 # 左頁 4 行，左邊幾乎排滿
        return "右下方", "左邊和上半部"
    if right > 55:                # 左右都 3 行
        return "畫面下方", "上面大半"
    return "畫面下半部", "上半部"


def make(number, scene):
    data = build.load(HERE.parent / "lessons" / f"{number:02d}.yaml")
    page, mask = layout(data)
    where, empty = placement(text_bottom(mask, 0, .5, TITLE_END), text_bottom(mask, .5, 1))
    title = "".join(u.get("text", "") for u in data["title"])
    prompt = (HERE / "prompt.txt").read_text(encoding="utf-8").format(
        scene=scene["scene"], big=scene["big"], lively=scene["lively"], calm=scene["calm"],
        where=where, empty=empty, style=f"{scene['style']}，" if scene.get("style") else "")
    return f"第{number:02d}課-{title.replace('，', '')}", title, page, prompt, where


HEAD = """# 十課背景圖提示詞

1. 每一課開一個新對話，直接貼那一課的提示詞，不用附位置圖。
2. 畫風由 GPT 決定，每一課都要不同。如果跟前面的課太像，回它：「換一種完全不同的媒材和畫風。」
3. 先做一課，滿意後再做下一課。字的位置之後會配合圖微調。
"""


def main():
    scenes = yaml.safe_load((HERE / "scenes.yaml").read_text(encoding="utf-8"))
    chosen = [int(a) for a in sys.argv[1:]] or sorted(scenes)
    out = HERE / "output"
    (out / "提示詞").mkdir(parents=True, exist_ok=True)
    doc, files = [HEAD], []
    for n in chosen:
        name, title, page, prompt, where = make(n, scenes[n])
        img, txt = out / f"{name}-位置圖.png", out / "提示詞" / f"{name}-提示詞.txt"
        page.save(img, optimize=True)
        txt.write_text(prompt, encoding="utf-8")
        files += [img, txt]
        doc.append(f"## 第{NAMES[n - 1]}課　{title}\n\n```text\n{prompt.strip()}\n```\n")
        print(name, where)
    if len(chosen) == len(scenes):
        md = out / "十課提示詞.md"
        md.write_text("\n".join(doc), encoding="utf-8")
        with zipfile.ZipFile(out / "十課位置圖和提示詞.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in [md, *files]:
                z.write(f, f.relative_to(out))


if __name__ == "__main__":
    main()
