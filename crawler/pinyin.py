"""汉字拼音首字母（GB2312 一级字编码区间法），零依赖。"""
from __future__ import annotations

# 每个声母对应的第一个 GB2312 一级汉字
_BOUNDS: list[tuple[str, str]] = [
    ("a", "啊"), ("b", "芭"), ("c", "擦"), ("d", "搭"), ("e", "蛾"), ("f", "发"),
    ("g", "噶"), ("h", "哈"), ("j", "击"), ("k", "喀"), ("l", "垃"), ("m", "妈"),
    ("n", "拿"), ("o", "哦"), ("p", "啪"), ("q", "期"), ("r", "然"), ("s", "撒"),
    ("t", "塌"), ("w", "挖"), ("x", "昔"), ("y", "压"), ("z", "匝"),
]
_TABLE: list[tuple[int, str]] = [(int.from_bytes(c.encode("gb2312"), "big"), letter) for letter, c in _BOUNDS]


def initial(ch: str) -> str:
    if "a" <= ch.lower() <= "z":
        return ch.upper()
    if "0" <= ch <= "9":
        return ch
    try:
        code = int.from_bytes(ch.encode("gb2312"), "big")
    except (UnicodeEncodeError, LookupError):
        return ""
    if code < 0xB0A1 or code > 0xD7F9:
        return ""
    letter = ""
    for bound, lt in _TABLE:
        if code >= bound:
            letter = lt
        else:
            break
    return letter.upper()


def initials(text: str) -> str:
    """'诡秘之主' -> 'GMZZ'；非汉字原样保留大写字母/数字。"""
    if not text:
        return ""
    return "".join(x for x in (initial(c) for c in text) if x)
