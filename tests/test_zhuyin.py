"""用兩張課本照片上看得清楚的字當標準答案。執行：python tests/test_zhuyin.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import zhuyin

LOO_LE = """tsi̍t=ㄐㄧㄉ8 tīn=ㄉㄧㄣ7 lōo=ㄌㄛ7 lê=ㄌㄝ5 khuann=°ㄎㄨㄚ1 á=ㄚ2 pê=ㄅㄝ5
sì=ㄒㄧ3 kè=ㄍㄝ3 lin=ㄌㄧㄣ1 long=ㄌㄛㄥ1 se̍h=ㄙㄝㄏ8 kuè=ㄍㄨㄝ3 tshân=ㄘㄢ5
huānn=°ㄏㄨㄚ7 pinn=°ㄅㄧ1 sua=ㄙㄨㄚ1 tē=ㄉㄝ7 in=ㄧㄣ1 beh=ㄪㄝㄏ4 khì=ㄎㄧ3
tshuē=ㄘㄨㄝ7 king=ㄍㄧㄥ1 tshù=ㄘㄨ3 ài=ㄞ3 ū=ㄨ7 tiān=ㄉㄧㄢ7 sī=ㄒㄧ7 kah=ㄍㄚㄏ4 uē=ㄨㄝ7"""
SIN_KHU = """guá=ㄫㄨㄚ2 ê=ㄝ5 sin=ㄙㄧㄣ1 khu=ㄎㄨ1 siang=ㄙㄧㄤ1 tshiú=ㄘㄧㄨ2 thâu=ㄊㄠ5
khak=ㄎㄚㄍ4 ba̍k=ㄪㄚㄍ8 tsiu=ㄗㄧㄨ1 bīn=ㄪㄧㄣ7 tíng=ㄉㄧㄥ2 tiong=ㄉㄧㄛㄥ1 ng=ㄥ1"""
# 照片上沒有、依規則推得的
RULES = "hó=ㄏㄜ2 o̍h=ㄜㄏ8 jī=ㄖㄧ7 mā=ㄇㄚ7 lāu=ㄌㄠ7 kám=ㄍㄚㄇ2 kok=ㄍㄛㄍ4 pn̄g=ㄅㄥ7 m̄=ㄇ7 ngóo=°ㄫㄛ2"


def check(cases, palatal):
    zhuyin.PALATAL = palatal
    bad = 0
    for case in cases.split():
        tl, want = case.split("=")
        r = zhuyin.convert(tl)
        got = ("°" if r["nasal"] else "") + r["zhuyin"] + str(r["tone"])
        if got != want:
            bad += 1
            print(f"✗ {tl}: 得到 {got}，應為 {want}")
    return bad


bad = check(LOO_LE, True) + check(SIN_KHU, False) + check(RULES, True)
print("全部通過" if not bad else f"{bad} 個不對")
sys.exit(bool(bad))
