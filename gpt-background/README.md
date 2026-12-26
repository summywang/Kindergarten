# 給 GPT 畫背景的位置圖和提示詞

`output/` 裡每一課有一張白底位置圖（3:2，只排課文）和一段提示詞，`十課提示詞.md` 是全部放在一起的版本。

課文或版面改了，重新產生：

```sh
python3 -m pip install -r requirements.txt numpy pillow
python3 gpt-background/build_gpt.py
```

- 每課要畫什麼：改 `scenes.yaml`。提示詞的共用文字：改 `prompt.txt`。
- 字的範圍是從實際排版量的，四邊多留 3%，課文小改通常不用重畫圖。
- 位置圖比跨頁（1.41:1）寬一點，因為 GPT 的標準橫圖是 3:2（1536 × 1024）。套進 template 時左右各裁約 3%，字的位置會對上。
- 1536 × 1024 放到跨頁大小只有約 88 dpi，適合看構圖；印刷前要換成更大的圖或放大。
- GPT 的圖放進 `backgrounds/`，再改 `lessons/*.yaml` 的 `background:`。字還是不夠清楚時調 `veil:`。
- 課文超過 6 行的課（目前是第 2、8 課），右頁文字會上移一行，主角區變高；右頁最上方就不再放小點綴，提示詞會自動省略那一行。
