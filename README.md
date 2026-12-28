# 台語教材跨頁 template

一課 = 左右兩頁 A4（攤開 420 × 297 mm）。左頁是標題和最多 4 行課文，右頁最多 4 行課文。每個漢字上方是台羅拼音，下方是注音和聲調。

`output/` 裡是做好的 PDF：`01-spread.pdf` 是跨頁一整張，`01-pages.pdf` 是左右兩頁分開。

## 換背景

1. 把圖放進 `backgrounds/`。
2. 打開那一課的檔案，例如 `lessons/01.yaml`，把 `background:` 後面改成圖的檔名。
3. 重新產生 PDF（見下面）。

```yaml
background: my-picture.jpg              # 一張圖鋪滿左右兩頁
background: [left.jpg, right.jpg]       # 或左右各一張
veil: 70                                # 圖太花時，字下面墊半透明白底，0 到 100
```

- 字外圍的描邊會自動配合那一行後面的底色，不用設定。想自己指定就加一行 `halo: "#fcfb7f"`，左右頁不同寫成 `["#fcfb7f", "#ffffff"]`。
- 圖的比例接近 420 : 297（約 1.41 : 1）最好。比例不同會自動置中裁切，不會變形。
- 印刷用建議至少 4961 × 3508 px（300 dpi）。可用 JPG、PNG、SVG、WebP。
- 重要的東西避開中縫。課文在上面四分之三，圖的重點放下面比較不會被字蓋到。右頁下方的空間通常最大。

## 改課文或加一課

複製 `lessons/01.yaml`，改成新的課次，例如 `02.yaml`。每一行寫漢字和台羅，注音會自動從台羅換算，不用自己打。

```yaml
number: 1
title:
  text: 你好，𠢕早
  tl: lí hó gâu-tsá
background: default.svg
veil: 0
left:
  - text: 逐家𠢕早 逐家好，
    tl: ta̍k-ke gâu-tsá ta̍k-ke hó
right:
  - text: 你好 伊好，我嘛好，
    tl: lí hó i hó guá mā hó
```

漢字和台羅的字數對不上、一頁超過 4 行，或找不到背景圖時，會停下來說是哪一行。一行太長時，整課會一起先收字距、再縮字。

## 漫畫版

第 3 課排成五格漫畫，一格一句。格子的形狀、圖和字的位置都寫在 `lessons/03.yaml` 的 `comic:`，單位是 mm，欄位說明在檔案裡。

- 換圖：把圖放進 `backgrounds/`，改那一格的 `picture:`。圖會置中鋪滿格子，再切成格子的形狀。
- 格線顏色改 `line:`，格子之間的底色改 `gutter:`。
- 課文檔裡有 `comic:` 就會用漫畫版，刪掉就回到一般版型。

## 產生 PDF

需要 Python 3.9 以上。第一次先安裝：

```sh
python3 -m pip install -r requirements.txt
```

之後：

```sh
python3 build.py               # 全部
python3 build.py 1 8           # 只做第 1、8 課
python3 build.py 1 --bleed 3   # 四邊加 3 mm 出血，送印刷廠用（沒有裁切線）
```

## 改設計

左右頁課文合計超過 6 行（標題不算）時，右頁的字會自動整塊上移一行，右頁下方多出一行的高度放插畫。6 行以內不動。要改行數，調 `lift-over`。

字級、行距、留白、顏色和字型都在 `template/spread.typ` 最上面那一區。

課文、拼音和注音比字型原本粗一點點。要更粗或更細，調 `bold-width`，0 是原本的粗細。

## 標音規則

比照課本，用臺灣方音符號的教材寫法：

- 注音橫排，聲調用數字，標的是本調，不是連讀變調。
- 鼻音在左上角加小圈，例如 衫 `°ㄙㄚ1`。
- b 是 ㄪ，g 是 ㄫ，j 是 ㄖ，o 是 ㄜ，oo 是 ㄛ。入聲尾用 ㄅㄉㄍㄏ。
- tsi、tshi、si 目前寫 ㄐㄧ、ㄑㄧ、ㄒㄧ。要改成 ㄗㄧ、ㄘㄧ、ㄙㄧ，把 `zhuyin.py` 的 `PALATAL` 改成 `False`。

檢查換算規則：`python3 tests/test_zhuyin.py`

## 字型

都附在 `fonts/`，採 SIL Open Font License 1.1，可以印刷和商用，授權全文也在同一個資料夾。

| 用在 | 字型 |
| --- | --- |
| 課文、注音 | 芫荽 Iansui |
| 標題、課次 | 昭源環方 Chiron GoRound TC（只留常用字的子集） |
| 台羅、聲調數字 | STIX Two Text |

預設背景 `backgrounds/default.svg` 是為這份 template 新畫的。
