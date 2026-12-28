# 給 GPT 的作圖範圍提示詞

`output/十課提示詞.md` 寫了十課各自的作圖範圍，整段貼給 GPT 一次就好。

課文或版面改了，重新產生：

```sh
python3 -m pip install -r requirements.txt numpy
python3 gpt-background/build_gpt.py
```

- 提示詞只寫每一課的作圖範圍。角色、場景和畫風由使用者直接跟 GPT 說。
- 範圍是照實際排版量的，課文行數或版面改了要重新產生。共用文字改 `prompt.txt`。
- 漫畫版的課（目前是第 3 課）一格一張圖，不用量。尺寸和範圍寫在 `lessons/03.yaml` 每一格的 `gpt:`。
- GPT 的標準橫圖是 3:2（1536 × 1024），比跨頁（1.41:1）寬一點。套進 template 時左右各裁約 3%，字的位置會對上。
- 1536 × 1024 放到跨頁大小只有約 88 dpi，適合看構圖；印刷前要換成更大的圖或放大。
- GPT 的圖放進 `backgrounds/`，再改 `lessons/*.yaml` 的 `background:`。字還是不夠清楚時調 `veil:`。
- 課文超過 6 行的課（目前是第 2、8 課），右頁文字會上移一行，讓右頁下半部都能畫圖。
