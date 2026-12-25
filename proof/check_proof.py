#!/usr/bin/env python3
"""python3 proof/check_proof.py 校稿.docx 原稿.txt：從 Word 檔讀回漢字和標點，逐行和原稿比對，並確認三列對齊。"""
import pathlib
import re
import sys

from docx import Document

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import zhuyin  # noqa: E402

got, blank, bad = [], [], 0
for t in Document(sys.argv[1]).tables:
    tl, han, zy = ([c.text for c in t.rows[r].cells] for r in range(3))
    got.append("".join(han))
    for a, h, z in zip(tl, han, zy):
        if a:
            u = zhuyin.convert(a.strip("-"))
            want = ("°" if u["nasal"] else "") + u["zhuyin"] + str(u["tone"])
        else:
            want = ""
            if h.isalpha():
                blank.append(h)
        if z != want or (a and len(h) != 1):
            bad += 1
            print("三列對不上：", a, h, z)
src = []
for line in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
    line = re.sub(r"[\s*]", "", line).lstrip("#")
    m = re.match(r"第.+?課", line)
    if line and "課文合輯" not in line:
        src.append(line[m.end():] if m else line)
for a, b in zip(src, got):
    if a != b:
        bad += 1
        print("不同：", a, "|", b)
if len(src) != len(got):
    bad += 1
print(f"原稿 {len(src)} 行，校稿檔 {len(got)} 行，{bad} 處不同，共 {sum(len(x) for x in got)} 字（含標點）；讀音留空：{"".join(blank) or "無"}")
sys.exit(bool(bad))
