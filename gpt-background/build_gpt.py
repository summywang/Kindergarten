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
SLACK = 3                         # 字的範圍每邊多留 3%，課文小改時不用重畫
GAP = 2                           # 主角和字之間再隔 2%
TITLE_END = 0.235                 # 左頁標題和課文的分界（從上面算）
ACCENT = (54, 92, 5, 20)          # 右頁最上方的小點綴；字上移到這裡時就不畫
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


def zone(mask, x0, x1, y0, y1):
    """這一塊裡有字的範圍，% ，已加上餘裕"""
    part = mask[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)]
    ys, xs = np.where(part.any(1))[0], np.where(part.any(0))[0]
    px = lambda v, o: 100 * (v / W + o)
    py = lambda v, o: 100 * (v / H + o)
    return (max(0, int(px(xs[0], x0)) - SLACK), min(100, int(px(xs[-1], x0)) + 1 + SLACK),
            max(0, int(py(ys[0], y0)) - SLACK), min(100, int(py(ys[-1], y0)) + 1 + SLACK))


def make(number, scene):
    data = build.load(HERE.parent / "lessons" / f"{number:02d}.yaml")
    page, mask = layout(data)
    zones = {"標題": zone(mask, 0, .5, 0, TITLE_END),
             "左頁課文": zone(mask, 0, .5, TITLE_END, 1),
             "右頁課文": zone(mask, .5, 1, 0, 1)}   # 右頁沒有標題
    spots = {"left": (8, 46, zones["左頁課文"][3] + GAP, 95),
             "right": (54, 92, zones["右頁課文"][3] + GAP, 95)}
    other = "left" if scene["main"] == "right" else "right"
    say = lambda z: f"橫 {z[0]}–{z[1]}%，直 {z[2]}–{z[3]}%"
    side = {"left": "左頁下方", "right": "右頁下方"}
    title = "".join(u.get("text", "") for u in data["title"])
    prompt = (HERE / "prompt.txt").read_text(encoding="utf-8").format(
        number=NAMES[number - 1], title=title, calm=scene["calm"],
        note=f"\n・{scene['note']}" if scene.get("note") else "",
        subjects=(f"・主角放{side[scene['main']]}（{say(spots[scene['main']])}）：{scene['main_scene']}\n"
                  f"・配角放{side[other]}（{say(spots[other])}），畫小一點：{scene['other_scene']}"
                  + (f"\n・右頁最上方（{say(ACCENT)}）可以有小點綴，要畫得淡：{scene['accent']}"
                     if zones["右頁課文"][2] > ACCENT[3] else "")),
        zones="\n".join(f"・{k}：{say(z)}" for k, z in zones.items()))
    name = f"第{number:02d}課-{title.replace('，', '')}"
    return name, title, page, prompt, zones, spots


HEAD = """# 十課背景圖提示詞

1. 填好【畫風】。十課都填同一句，整本才會一致。
2. 開一個新對話，附上同一課的位置圖，再貼上提示詞。
3. 先做一課試試看，滿意後再做其他課。做其他課時，可以把滿意的那張也附上，並加一句「畫風和人物請跟第二張附圖一致」。
4. 圖回來如果字的地方太花，可以回它：「其他都不要改，只把放字的三塊改成更淡、更單純的底。」
"""


def main():
    scenes = yaml.safe_load((HERE / "scenes.yaml").read_text(encoding="utf-8"))
    chosen = [int(a) for a in sys.argv[1:]] or sorted(scenes)
    out = HERE / "output"
    (out / "提示詞").mkdir(parents=True, exist_ok=True)
    doc, files = [HEAD], []
    for n in chosen:
        name, title, page, prompt, zones, spots = make(n, scenes[n])
        img, txt = out / f"{name}-位置圖.png", out / "提示詞" / f"{name}-提示詞.txt"
        page.save(img, optimize=True)
        txt.write_text(prompt, encoding="utf-8")
        files += [img, txt]
        doc.append(f"## 第{NAMES[n - 1]}課　{title}\n\n附圖：{img.name}\n\n```text\n{prompt.strip()}\n```\n")
        print(name, zones, spots)
    if len(chosen) == len(scenes):
        md = out / "十課提示詞.md"
        md.write_text("\n".join(doc), encoding="utf-8")
        with zipfile.ZipFile(out / "十課位置圖和提示詞.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in [md, *files]:
                z.write(f, f.relative_to(out))


if __name__ == "__main__":
    main()
