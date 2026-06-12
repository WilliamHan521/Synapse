import re
from typing import Optional


CHINESE_SURNAMES: set[str] = {
    "Li", "Wang", "Zhang", "Liu", "Chen", "Yang", "Zhao", "Huang", "Zhou", "Wu",
    "Xu", "Sun", "Hu", "Zhu", "Gao", "Lin", "He", "Guo", "Ma", "Luo",
    "Liang", "Song", "Zheng", "Xie", "Han", "Tang", "Feng", "Yu", "Dong", "Xiao",
    "Cheng", "Cao", "Yuan", "Deng", "Fu", "Shen", "Zeng", "Peng", "Lv", "Lu",
    "Su", "Jiang", "Cai", "Jia", "Ding", "Wei", "Xue", "Ye", "Yan", "Yu",
    "Pan", "Du", "Dai", "Xia", "Zhong", "Wang", "Tian", "Ren", "Jiang", "Fan",
    "Fang", "Shi", "Yao", "Tan", "Liao", "Zou", "Xiong", "Jin", "Tao", "Hao",
    "Kong", "Bai", "Cui", "Kang", "Mao", "Qiu", "Qin", "Jiang", "Shi", "Gu",
    "Hou", "Shao", "Meng", "Long", "Wan", "Duan", "Cao", "Qian", "Yin", "Yi",
    "Chang", "Wu", "Qiao", "He", "Lai", "Gong", "Wen", "Pang", "Lan", "Yin",
    "Ni", "Niu", "Wen", "Lu", "Ji", "Ge", "Wei", "You", "Bi", "Nie",
    "Chai", "Jiao", "Xiang", "Sang", "Zang", "Tong", "Guan", "Ying", "Kuang",
    "Rao", "Ouyang", "Situ", "Sima", "Zhuge", "Xiahou",
    "Chang", "Chao", "Che", "Chin", "Chou", "Chu", "Chuang", "Chun",
    "Hsieh", "Hsu", "Hsiao", "Hsia", "Hsu",
    "Lee",
}
_CHINESE_CHAR_RE = re.compile(r"[\u4e00-\u9fff]+")
AUTHOR_LESS_THAN_AS_CHINESE = True


def is_chinese_name(name: str) -> bool:
    if not name:
        return False
    if _CHINESE_CHAR_RE.search(name):
        return True
    for part in name.strip().split():
        clean = part.rstrip(".")
        if clean in CHINESE_SURNAMES:
            return True
    return False


def _get_name_parts(name: str) -> list[str]:
    name = name.strip()
    if not name:
        return []

    if "," in name:
        parts = [p.strip() for p in name.split(",", 1)]
        return parts if parts[0] else []

    parts = name.split()
    cleaned = []
    for p in parts:
        p = p.rstrip(".")
        if p:
            cleaned.append(p)
    return cleaned


def has_chinese_author(authors: list) -> bool:
    if not authors:
        return AUTHOR_LESS_THAN_AS_CHINESE

    for author in authors:
        if isinstance(author, dict):
            name = author.get("name", "")
        else:
            name = str(author)

        parts = _get_name_parts(name)
        for part in parts:
            if part in CHINESE_SURNAMES:
                return True

    return False
