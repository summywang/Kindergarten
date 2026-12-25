#!/usr/bin/env python3
"""把 lessons/*.yaml 排成給老師校稿的 Word 檔。

    python3 proof/build_proof.py 輸出.docx

讀音只寫在 lessons/，要老師看的地方只寫在 proof/marks.yaml。
"""
import datetime
import pathlib
import re
import sys
import uuid
import zipfile

import yaml
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT as VA
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import zhuyin  # noqa: E402

HAN, LATIN = "Iansui", "STIX Two Text Medium"
PUNCT = set("，。、！？：；～~（）「」—…")
YELLOW, GREY = "FFF0B3", RGBColor(0x59, 0x59, 0x59)
LABEL_W, HAN_W, PUNCT_W, GAP_W, PAGE_W = 0.95, 1.3, 0.38, 0.25, 18.0


# ---------- 資料 ----------
def units(line):
    syl, n, out = zhuyin.split_tl(line["tl"]), 0, []
    raw = re.split(r"\s+|(?<!-)-(?!-)", line["tl"].strip())
    for ch in line["text"].strip():
        if ch.isspace():
            out.append({"kind": "gap"})
        elif ch in PUNCT:
            out.append({"kind": "punct", "ch": ch})
        else:
            out.append({"kind": "han", "ch": ch, "tl": raw[n], **zhuyin.convert(syl[n])})
            n += 1
    if not n == len(syl) == len(raw):
        sys.exit(f"「{line['text']}」漢字和台羅數目不同")
    return out


def load():
    lessons, split = {}, {}
    for p in sorted((ROOT / "lessons").glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        split[d["number"]] = len(d["left"])
        lessons[d["number"]] = [units(l) for l in [d["title"], *d["left"], *d["right"]]]
    marks = yaml.safe_load((ROOT / "proof/marks.yaml").read_text(encoding="utf-8"))
    for i, q in enumerate(marks["questions"], 1):
        q["id"] = str(i)
    spots = 0
    for q in marks["accents"] + marks["questions"]:
        for place in q["places"]:
            where, word = place.split()
            n, row = map(int, where.split("-"))
            cells = [u for u in lessons[n][row] if u["kind"] == "han"]
            text = "".join(u["ch"] for u in cells)
            hits = [m.start() for m in re.finditer(word, text)]
            if not hits:
                sys.exit(f"marks.yaml：第 {n} 課第 {row} 行沒有「{word}」")
            if word == "瞌":
                hits = hits[:1]
                word = "瞌瞌"
            spots += len(hits)
            for h in hits:
                for k in range(h, h + len(word)):
                    if "mark" in cells[k]:
                        sys.exit(f"{place} 重複標記")
                    cells[k]["mark"] = q["id"]
                    cells[k]["first"] = k == h
                    cells[k]["pending"] = q.get("pending", False)
    return lessons, split, marks, spots


# ---------- Word ----------
def fonts(run, name, size, color=None, bold=False):
    run.font.size, run.font.bold = Pt(size), bold
    run.font.name = name
    rf = run._r.get_or_add_rPr().get_or_add_rFonts()
    for a in ("ascii", "hAnsi", "eastAsia", "cs"):
        rf.set(qn(f"w:{a}"), name)
    if color is not None:
        run.font.color.rgb = color


def mixed(par, text, size, color=None, bold=False):
    """中文、注音用芫荽，台羅和數字用 STIX"""
    for part in re.findall(r"[\u0000-\u02ff\u0300-\u036f\u1e00-\u1eff]+|[^\u0000-\u02ff\u0300-\u036f\u1e00-\u1eff]+", text):
        latin = ord(part[0]) < 0x2000
        fonts(par.add_run(part), LATIN if latin else HAN, size, color, bold and latin)


def spacing(par, exact=None, before=0, after=0, keep=False, align=None):
    f = par.paragraph_format
    f.space_before, f.space_after, f.keep_with_next = Pt(before), Pt(after), keep
    if exact:
        f.line_spacing_rule, f.line_spacing = WD_LINE_SPACING.EXACTLY, Pt(exact)
    if align is not None:
        par.alignment = align
    return par


def child(parent, tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    parent.append(e)
    return e


def shade(cell, fill):
    child(cell._tc.get_or_add_tcPr(), "w:shd", val="clear", color="auto", fill=fill)


def borders(cell, **sides):
    b = OxmlElement("w:tcBorders")
    for s in ("top", "left", "bottom", "right"):
        if s in sides:
            child(b, "w:" + s, val=sides[s], sz=4, space=0, color="8C8C8C")
    pr = cell._tc.get_or_add_tcPr()
    shd = pr.find(qn("w:shd"))
    shd.addprevious(b) if shd is not None else pr.append(b)


def table(doc, rows, widths, pad=0):
    t = doc.add_table(rows, len(widths))
    t.autofit, t.alignment = False, WD_TABLE_ALIGNMENT.LEFT
    pr = t._tbl.tblPr
    child(pr, "w:tblInd", w=pad, type="dxa")
    w = pr.find(qn("w:tblW"))
    if w is None:
        w = child(pr, "w:tblW")
    w.set(qn("w:type"), "dxa")
    w.set(qn("w:w"), str(sum(round(x * 567) for x in widths)))
    m = OxmlElement("w:tblCellMar")
    for s in ("left", "right"):
        child(m, "w:" + s, w=pad, type="dxa")
    look = pr.find(qn("w:tblLook"))
    look.addprevious(m) if look is not None else pr.append(m)
    for col, g, x in zip(t.columns, t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        g.set(qn("w:w"), str(round(x * 567)))
        for c in col.cells:
            c.width = Cm(x)
    for r in t.rows:
        child(r._tr.get_or_add_trPr(), "w:cantSplit")
    return t


def zhuyin_runs(par, u, size, color=None):
    if u["nasal"]:
        fonts(par.add_run("°"), LATIN, size, color)
    fonts(par.add_run(u["zhuyin"]), HAN, size, color)
    r = par.add_run(str(u["tone"]))
    fonts(r, LATIN, size, color)
    r.font.superscript = True


def text_line(doc, label, us, title=False):
    """一行課文 = 四列的表：台羅、漢字、方音符號、修正"""
    used = LABEL_W + sum({"punct": PUNCT_W, "gap": GAP_W}.get(u["kind"], 0) for u in us)
    n = sum(u["kind"] == "han" for u in us)
    han = min(1.55, (PAGE_W - used) / n)
    if han < HAN_W - 0.02:
        sys.exit(f"{label} 太長，排不下")
    ws = [LABEL_W] + [{"han": han, "punct": PUNCT_W, "gap": GAP_W}[u["kind"]] for u in us]
    t = table(doc, 4, ws)
    for r, h in zip(t.rows, (0.52, 0.92, 0.55, 0.9)):
        r.height = Cm(h)
        for c in r.cells:
            c.vertical_alignment = VA.CENTER
            spacing(c.paragraphs[0], keep=True, align=AL.CENTER)
    for i, text in ((1, label), (3, "修正")):
        p = spacing(t.cell(i, 0).paragraphs[0], keep=i < 3, align=AL.LEFT)
        mixed(p, text, 9, GREY)
    for c, u in enumerate(us, 1):
        p = [t.cell(r, c).paragraphs[0] for r in range(4)]
        spacing(p[0], 14, keep=True)
        spacing(p[1], 25, keep=True)
        spacing(p[2], 15, keep=True)
        spacing(p[3], 13, align=AL.LEFT)
        if u["kind"] == "gap":
            continue
        fonts(p[1].add_run(u["ch"]), HAN, 20 if u["kind"] == "han" else 15)
        if u["kind"] == "punct":
            continue
        if u.get("pending"):
            mixed(p[0], "？", 10.5)
            mixed(p[2], "？", 10.5)
        else:
            fonts(p[0].add_run(u["tl"]), LATIN, 10.5)
            wide = len(u["zhuyin"]) + u["nasal"] * 0.5
            zhuyin_runs(p[2], u, 9 if wide > 3.5 else 10 if wide > 3 else 9.5 if han < 1.4 else 10.5)
        if "mark" in u:
            for r in range(3):
                shade(t.cell(r, c), YELLOW)
            if u["first"]:
                mixed(p[3], " " + u["mark"], 9, GREY)
        borders(t.cell(3, c), top="single", left="single", bottom="single", right="single")
    spacing(doc.add_paragraph(), 8)


def with_zhuyin(par, text, size):
    """「洗 sé、買 bé」→ 一詞一行，每個台羅後面補上方音符號"""
    for i, item in enumerate(text.split("、")):
        if i:
            par.add_run().add_break()
        *word, tl = item.split(" ")
        if word:
            mixed(par, word[0] + "　", size)
        mixed(par, tl + "  ", size)
        for k, s in enumerate(zhuyin.split_tl(tl)):
            if k:
                mixed(par, " ", size)
            zhuyin_runs(par, zhuyin.convert(s), size, GREY)


def q_table(doc, head, rows, widths):
    t = table(doc, 1 + len(rows), widths, pad=90)
    child(t.rows[0]._tr.get_or_add_trPr(), "w:tblHeader")
    for r, row in enumerate([head, *rows]):
        for c, content in enumerate(row):
            cell = t.cell(r, c)
            cell.vertical_alignment = VA.CENTER
            p = spacing(cell.paragraphs[0], before=2.5, after=2.5, keep=r < len(rows))
            p.paragraph_format.line_spacing = 1.1
            if r == 0:
                shade(cell, "EDEDED")
            borders(cell, top="single", left="single", bottom="single", right="single")
            if callable(content):
                content(p)
            else:
                mixed(p, content, 10.5)
    return t


def heading(doc, text, size, before=0, after=4, level=1, page=False):
    p = doc.add_paragraph(style=f"Heading {level}")
    spacing(p, before=before, after=after, keep=True)
    p.paragraph_format.page_break_before = page
    mixed(p, text, size, RGBColor(0, 0, 0))


def body(doc, text, after=3, size=11):
    p = spacing(doc.add_paragraph(), after=after)
    p.paragraph_format.line_spacing = 1.2
    mixed(p, text, size)
    return p


NUM = "一二三四五六七八九十"


def where(q):
    seen = []
    for p in q["places"]:
        w = p.split()[0]
        w = "第" + NUM[int(w.split("-")[0]) - 1] + "課" + ("標題" if w.endswith("-0") else " " + w)
        if w not in seen:
            seen.append(w)
    return seen


def build(out):
    lessons, split, marks, spots = load()
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(1.5)
    s.top_margin, s.bottom_margin = Cm(1.5), Cm(1.5)
    s.footer_distance = Cm(0.7)
    doc.core_properties.author = ""
    doc.core_properties.created = doc.core_properties.modified = datetime.datetime.now()
    doc.core_properties.title = "台語課文校稿（十課）"
    doc.core_properties.comments = ""
    st = doc.styles["Normal"]
    st.font.name = LATIN
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), HAN)
    fp = s.footer.paragraphs[0]
    spacing(fp, align=AL.CENTER)
    mixed(fp, "台語課文校稿　", 9, GREY)
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        r = fp.add_run()
        fonts(r, LATIN, 9, GREY)
        if kind:
            child(r._r, "w:fldChar", fldCharType=kind)
        else:
            child(r._r, "w:instrText").text = txt

    nq = len(marks["accents"]) + len(marks["questions"])
    heading(doc, "台語課文校稿（十課）", 20, after=6)
    body(doc, f"請老師校對十課課文的漢字、台羅和方音符號。黃底的 {spots} 處想請老師特別看，歸成 {nq} 題；其他地方有錯，也請直接改。")

    heading(doc, "怎麼改", 14, before=8, level=2)
    body(doc, "每個漢字上面是台羅，下面是方音符號和聲調數字。最下面的空格寫修正，空白代表沒問題。電腦上可以直接打字，也可以印出來手寫。")
    body(doc, "空格裡的「甲」「1」是題號。甲到己是腔調題，在這一頁下面；數字題在各課課文後面。")
    body(doc, "聲調一律標本調，不標變調。讀音對照教育部《臺灣台語常用詞辭典》（2026 年 12 月 25 日查）。同一個字有兩種腔調時先放其中一種，不代表已經決定。辭典沒有收整個詞的，例如炒卵飯、小朋友、拜二，照單字的讀音拼。")
    body(doc, "方音符號照手邊課本的寫法：ㄪ 是 b，ㄫ 是 g，ㄖ 是 j，ㄜ 是 o，ㄛ 是 oo。前面有 ° 是鼻音。入聲尾 p、t、k、h 寫 ㄅ、ㄉ、ㄍ、ㄏ。")

    heading(doc, "先決定：注音寫法", 14, before=8, level=2)
    body(doc, "tsi、tshi、si 現在寫 ㄐㄧ、ㄑㄧ、ㄒㄧ，另一種寫法是 ㄗㄧ、ㄘㄧ、ㄙㄧ。例如「四」現在寫 ㄒㄧ³，另一種是 ㄙㄧ³。手邊兩本課本寫法不同，請選一種，整份會一起改：")
    body(doc, "□ ㄐㄧ、ㄑㄧ、ㄒㄧ　　　□ ㄗㄧ、ㄘㄧ、ㄙㄧ　　　□ 其他：＿＿＿＿＿＿", after=4)

    heading(doc, "先決定：腔調", 14, before=8, level=2)
    body(doc, "這幾題選一次，全部課文一起改。", after=4)
    q_table(doc, ["題", "現在用", "辭典的另一種", "老師決定"],
            [[q["id"], lambda p, q=q: with_zhuyin(p, q["now"], 10.5),
              lambda p, q=q: with_zhuyin(p, q["alt"], 10.5), ""] for q in marks["accents"]],
            [0.9, 6.9, 6.9, 3.2])

    for n, lines in lessons.items():
        title = "".join(u.get("ch", " ") for u in lines[0])
        heading(doc, f"第{NUM[n - 1]}課　{title}", 16, after=6, page=True)
        text_line(doc, "標題", lines[0], title=True)
        asks = any(int(q["places"][0].split("-")[0]) == n for q in marks["questions"])
        half = split[n] if len(lines) > 7 or (len(lines) == 7 and asks) else None
        for i, us in enumerate(lines[1:], 1):
            if half and i == half + 1:          # 長的課分兩頁，斷在課本左右頁之間
                p = spacing(doc.add_paragraph(), after=6, keep=True)
                p.paragraph_format.page_break_before = True
                mixed(p, f"第{NUM[n - 1]}課　{title}（續）", 12, GREY)
            text_line(doc, f"{n}-{i}", us)
        rows, later = [], []
        for q in marks["questions"]:
            here = [int(p.split("-")[0]) for p in q["places"]]
            if here[0] == n:
                def now(p, q=q):
                    if q.get("now"):
                        with_zhuyin(p, q["now"], 10.5)
                    else:
                        mixed(p, "待填" if q.get("pending") else "照原稿", 10.5)
                rows.append([q["id"], q["word"], now, q["ask"], ""])
            elif n in here:
                later.append((q["id"], here[0]))
        if rows:
            q_table(doc, ["題", "字詞", "現在用", "想請教老師", "老師決定"], rows, [0.8, 2.1, 3.4, 8.4, 3.1])
        notes = [f"第 {i} 題寫在第{NUM[first - 1]}課後面。" for i, first in later]
        acc = [q["id"] for q in marks["accents"] if any(p.startswith(f"{n}-") for p in q["places"])]
        if acc:
            notes.append(f"{'、'.join(acc)}題寫在第 1 頁「先決定：腔調」。")
        if not (rows or notes):
            notes.append("這一課沒有要特別請教的地方，請照一般方式校對。")
        if notes:
            spacing(body(doc, "".join(notes), size=10.5), before=4)
    order = [qn("w:" + x) for x in ("tcW", "tcBorders", "shd", "vAlign", "tblStyle", "tblW", "jc", "tblInd",
                                    "tblLayout", "tblCellMar", "tblLook")]
    for pr in doc.element.body.iter(qn("w:tcPr"), qn("w:tblPr")):      # Word 要求固定順序
        pr[:] = sorted(pr, key=lambda e: order.index(e.tag))
    doc.save(out)
    embed(out)
    print(f"{out}：{nq} 題，{spots} 處；另有注音寫法 1 題")


def embed(path):
    """把字型放進 Word 檔（兩套都是 OFL，允許嵌入），老師的電腦不用另外裝"""
    src = zipfile.ZipFile(path)
    files = {i.filename: src.read(i) for i in src.infolist() if not i.is_dir()}
    src.close()
    decl, rels = "", ""
    for i, (name, f) in enumerate(((HAN, "Iansui-Regular"), (LATIN, "STIXTwoText-Medium")), 1):
        guid = str(uuid.uuid5(uuid.NAMESPACE_URL, f)).upper()
        key = bytes.fromhex(guid.replace("-", ""))[::-1]
        data = bytearray((ROOT / f"fonts/{f}.ttf").read_bytes())
        for k in range(32):
            data[k] ^= key[k % 16]
        files[f"word/fonts/font{i}.odttf"] = bytes(data)
        decl += (f'<w:font w:name="{name}"><w:charset w:val="{"88" if i == 1 else "00"}"/><w:family w:val="auto"/>'
                 f'<w:pitch w:val="variable"/><w:embedRegular r:id="rId{i}" w:fontKey="{{{guid}}}"/></w:font>')
        rels += (f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                 f'relationships/font" Target="fonts/font{i}.odttf"/>')
    files["word/fontTable.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:fonts '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">' + decl + "</w:fonts>").encode()
    files["word/_rels/fontTable.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships '
        'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + rels + "</Relationships>").encode()
    ct = files["[Content_Types].xml"].decode()
    files["[Content_Types].xml"] = ct.replace("<Default ", '<Default Extension="odttf" ContentType="application/vnd.'
                                              'openxmlformats-officedocument.obfuscatedFont"/><Default ', 1).encode()
    st = files["word/settings.xml"].decode()
    if "embedTrueTypeFonts" not in st:
        st = re.sub(r"(<w:zoom[^>]*/>)", '<w:zoom w:percent="100"/><w:embedTrueTypeFonts/>', st, count=1)
    files["word/settings.xml"] = st.encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "proof/台語課文校稿.docx"))
