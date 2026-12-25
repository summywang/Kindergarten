# 校稿檔

`台語課文校稿.docx` 給老師在電腦上改，`台語課文校稿.pdf` 內容相同，給印出來手寫用。

- 漢字和讀音來自 `lessons/`，和跨頁教材同一份。老師改完後，只要改 `lessons/` 對應的那一行。
- 要請老師特別看的地方寫在 `marks.yaml`，題號自動編。
- 第 2 課「嗯」的讀音辭典查不到，`lessons/02.yaml` 裡的 `m` 只是佔位，要等老師決定。

重新產生（需要 python-docx、PyYAML；轉 PDF 需要 LibreOffice，並先安裝 `fonts/` 裡的芫荽和 STIX Two Text）：

```sh
python3 proof/build_proof.py proof/台語課文校稿.docx
soffice --headless --convert-to pdf --outdir proof proof/台語課文校稿.docx
python3 proof/check_proof.py proof/台語課文校稿.docx 原稿.txt   # 和原稿逐行比對
```
