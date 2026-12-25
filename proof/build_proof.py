#!/usr/bin/env python3
"""把 lessons/*.yaml 排成給老師校稿的 Word 檔。

    python3 proof/build_proof.py 輸出.docx

一課一頁，只有課文：上面台羅、中間漢字、下面方音符號。讀音只寫在 lessons/。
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
GREY = RGBColor(0x59, 0x59, 0x59)
HAN_W, PUNCT_W, GAP_W, PAGE_W = 1.3, 0.45, 0.35, 18.0
# 辭典查不到讀音的字，讀音留空給老師填
BLANK = {"嗯"}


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
    lessons = {}
    for p in sorted((ROOT / "lessons").glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        lessons[d["number"]] = [units(l) for l in [d["title"], *d["left"], *d["right"]]]
    return lessons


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


def text_line(doc, us, gap):
    """一行課文 = 三列的表：台羅、漢字、方音符號；下面留白給老師寫"""
    used = sum({"punct": PUNCT_W, "gap": GAP_W}.get(u["kind"], 0) for u in us)
    han = min(1.65, (PAGE_W - used) / sum(u["kind"] == "han" for u in us))
    if han < HAN_W:
        sys.exit("這一行太長，排不下：" + "".join(u.get("ch", " ") for u in us))
    t = table(doc, 3, [{"han": han, "punct": PUNCT_W, "gap": GAP_W}[u["kind"]] for u in us])
    for r, h in zip(t.rows, (0.55, 1.0, 0.6)):
        r.height = Cm(h)
        for c in r.cells:
            c.vertical_alignment = VA.CENTER
    for c, u in enumerate(us):
        p = [t.cell(r, c).paragraphs[0] for r in range(3)]
        for x, h in zip(p, (15, 28, 16)):
            spacing(x, h, keep=True, align=AL.CENTER)
        if u["kind"] == "gap":
            continue
        fonts(p[1].add_run(u["ch"]), HAN, 22 if u["kind"] == "han" else 16)
        if u["kind"] == "han" and u["ch"] not in BLANK:
            fonts(p[0].add_run(u["tl"]), LATIN, 11)
            wide = len(u["zhuyin"]) + u["nasal"] * 0.5
            zhuyin_runs(p[2], u, 9.5 if wide > 3.5 else 10 if wide > 3 or han < 1.4 else 11)
    spacing(doc.add_paragraph(), gap)


def heading(doc, text, page):
    p = doc.add_paragraph(style="Heading 1")
    spacing(p, after=4, keep=True)
    p.paragraph_format.page_break_before = page
    mixed(p, text, 13, GREY)


NUM = "一二三四五六七八九十"


def build(out):
    lessons = load()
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

    for n, lines in lessons.items():
        heading(doc, f"第{NUM[n - 1]}課", page=n > 1)
        gap = min(34, (26.7 - 1.0) / len(lines) * 28.35 - 63)     # 每行下面平均留白，一課剛好一頁
        for us in lines:
            text_line(doc, us, gap)
    order = [qn("w:" + x) for x in ("tcW", "tcBorders", "shd", "vAlign", "tblStyle", "tblW", "jc", "tblInd",
                                    "tblLayout", "tblCellMar", "tblLook")]
    for pr in doc.element.body.iter(qn("w:tcPr"), qn("w:tblPr")):      # Word 要求固定順序
        pr[:] = sorted(pr, key=lambda e: order.index(e.tag))
    doc.save(out)
    embed(out)
    print(f"{out}：{len(lessons)} 課")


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
