"""把台羅（帶調符）轉成課本照片那種注音寫法：ㄎㄨㄚ + 數字調，鼻化音前面加小圈。

調號一律標「本調」，不標變調，和課本照片一致。
"""
import re
import unicodedata

# 兩張課本照片在 i 前面的寫法不同：
#   True  = 露螺那本：tsi/tshi/si → ㄐㄧ/ㄑㄧ/ㄒㄧ
#   False = 身軀那本：tsi/tshi/si → ㄗㄧ/ㄘㄧ/ㄙㄧ
PALATAL = True

TONE_MARKS = {"\u0301": 2, "\u0300": 3, "\u0302": 5, "\u030c": 6,
              "\u0304": 7, "\u030d": 8, "\u030b": 9}

INITIALS = [("tsh", "ㄘ"), ("ts", "ㄗ"), ("ph", "ㄆ"), ("th", "ㄊ"), ("kh", "ㄎ"),
            ("ng", "ㄫ"), ("p", "ㄅ"), ("b", "ㄪ"), ("m", "ㄇ"), ("t", "ㄉ"),
            ("n", "ㄋ"), ("l", "ㄌ"), ("k", "ㄍ"), ("g", "ㄫ"), ("h", "ㄏ"),
            ("s", "ㄙ"), ("j", "ㄖ")]
PALATALS = {"ㄗ": "ㄐ", "ㄘ": "ㄑ", "ㄙ": "ㄒ"}

RIMES = [("ang", "ㄤ"), ("ong", "ㄛㄥ"), ("ing", "ㄧㄥ"), ("an", "ㄢ"), ("in", "ㄧㄣ"),
         ("un", "ㄨㄣ"), ("am", "ㄚㄇ"), ("om", "ㄛㄇ"), ("ai", "ㄞ"), ("au", "ㄠ"),
         ("oo", "ㄛ"), ("ng", "ㄥ"), ("a", "ㄚ"), ("e", "ㄝ"), ("i", "ㄧ"),
         ("o", "ㄜ"), ("u", "ㄨ"), ("m", "ㄇ")]
STOPS = {"p": "ㄅ", "t": "ㄉ", "k": "ㄍ", "h": "ㄏ"}


def split_tl(line):
    """'ta̍k-ke gâu tsá' → ['ta̍k', 'ke', 'gâu', 'tsá']"""
    return [s for s in re.split(r"[\s\-]+", line.strip()) if s]


def convert(syllable):
    """一個台羅音節 → {'nasal': bool, 'zhuyin': str, 'tone': int}"""
    tone, plain = 0, ""
    for ch in unicodedata.normalize("NFD", syllable.lower()):
        if ch in TONE_MARKS:
            tone = TONE_MARKS[ch]
        else:
            plain += ch
    if not re.fullmatch(r"[a-z]+", plain):
        raise ValueError(f"看不懂的台羅音節：{syllable!r}")
    rest = plain

    initial = ""
    for roman, z in INITIALS:
        tail = rest[len(roman):]
        if not rest.startswith(roman) or not tail or rest == "ng":
            continue             # 「ng」單獨成音節（央 ng）時沒有聲母
        if roman == "ng" and tail[0] not in "aeiou":
            continue
        initial, rest = z, tail
        # ng- 開頭的音本身帶鼻音，用小圈和 g- 區分
        nasal_initial = roman == "ng"
        break
    else:
        nasal_initial = False

    stop = ""
    if rest[-1] in STOPS:
        stop, rest = STOPS[rest[-1]], rest[:-1]
    nasal = nasal_initial
    if rest.endswith("nn"):
        nasal, rest = True, rest[:-2]
        if rest.endswith("o") and not rest.endswith("oo"):
            rest += "o"          # onn 的母音是 oo
    if stop in ("ㄅ", "ㄉ", "ㄍ") and rest.endswith("o"):
        rest += "o"              # op / ok 的母音是 oo

    if initial in PALATALS and rest.startswith("i") and PALATAL:
        initial = PALATALS[initial]

    rime = ""
    while rest:
        for roman, z in RIMES:
            if rest.startswith(roman):
                rime, rest = rime + z, rest[len(roman):]
                break
        else:
            raise ValueError(f"看不懂的台羅音節：{syllable!r}")
    if not rime:
        raise ValueError(f"看不懂的台羅音節：{syllable!r}")

    return {"nasal": nasal, "zhuyin": initial + rime + stop,
            "tone": tone or (4 if stop else 1)}
