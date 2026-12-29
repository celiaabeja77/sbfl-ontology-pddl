# 【這支程式在做什麼】讀 SUMO，查一個英文字是哪一類。
#
# 【參考文獻】SUMO：Niles & Pease (2001), Towards a Standard Upper Ontology, FOIS。
#   檔案：Merge.kif、Mid-level-ontology.kif、Transportation.kif（類別的上下層）
#   WordNetMappings30-noun.txt、-verb.txt（SUMO 官方的「英文字 → SUMO 概念」對照表，
#   Niles & Pease 2003, Linking Lexicons and Ontologies: Mapping WordNet to SUMO）
#
# 我們只用到 SUMO 的這幾類：
#   交通工具 VEHICLE ＝ TransportationDevice 底下的（Truck、Airplane……）
#   地方     PLACE   ＝ Region 底下的（City、Airport、GeographicArea……）
#   移動     MOVE    ＝ Translocation 底下的（Driving、Flying、Walking……），但不含下面兩種
#   放到     PUT     ＝ Putting 底下的
#   拿走     REMOVE  ＝ Removing 底下的
#
# 【自己的設計】一個字在 WordNet 有好幾個意思，每個意思對到一個 SUMO 概念。
#   我們數每一類有幾個意思，取最多的；一樣多就算不知道。
#   例：drive 有 8 個意思是移動（Driving、Impelling）、1 個是拿走 → 移動
import re
from collections import Counter, defaultdict
from functools import lru_cache

from sumo_paths import SUMO

ROOTS = {"VEHICLE": "TransportationDevice", "PLACE": "Region",
         "PUT": "Putting", "REMOVE": "Removing", "MOVE": "Translocation"}


def _taxonomy():
    up = defaultdict(set)
    for f in ("Merge.kif", "Mid-level-ontology.kif", "Transportation.kif"):
        for a, b in re.findall(r"^\(subclass (\S+) (\S+)\)", (SUMO / f).read_text(encoding="utf-8"), re.M):
            up[a].add(b)
    return up


UP = _taxonomy()


@lru_cache(maxsize=None)
def ancestors(term):
    seen, todo = {term}, [term]
    while todo:
        for b in UP.get(todo.pop(), ()):
            if b not in seen:
                seen.add(b)
                todo.append(b)
    return frozenset(seen)


def _wordnet(fn):
    out = defaultdict(list)
    for line in (SUMO / fn).read_text(encoding="utf-8", errors="replace").splitlines():
        if not line[:1].isdigit():
            continue
        p = line.split(" ")
        words = [p[4 + 2 * i].lower() for i in range(int(p[3], 16))]
        terms = re.findall(r"&%([A-Za-z0-9_-]+)[=+@:\[\]]", line)
        for w in words:
            out[w] += terms
    return out


NOUN, VERB = _wordnet("WordNetMappings30-noun.txt"), _wordnet("WordNetMappings30-verb.txt")


# 一個 SUMO 概念屬於哪一類（沒有就是 None）
def kind_of_term(term, kinds):
    a = ancestors(term)
    if "MOVE" in kinds and "Translocation" in a and not {"Putting", "Removing"} & a:
        return "MOVE"
    for k in kinds:
        if k != "MOVE" and ROOTS[k] in a:
            return k
    return None


# 名詞：交通工具、地方，或其他（OTHER＝查得到，但兩類都不是）
def noun_category(word):
    terms = NOUN.get(word.lower(), [])
    votes = Counter(k for t in terms if (k := kind_of_term(t, ("VEHICLE", "PLACE"))))
    return _majority(votes, terms)


# 動詞：移動、放到、拿走
def verb_kind(word):
    terms = VERB.get(word.lower(), [])
    votes = Counter(k for t in terms if (k := kind_of_term(t, ("PUT", "REMOVE", "MOVE"))))
    return _majority(votes, terms, other=None)


def _majority(votes, terms, other="OTHER"):
    if not votes:
        return other if terms else None
    (k, n), *rest = votes.most_common()
    return None if rest and rest[0][1] == n else k


# 把 PDDL 的名稱拆成英文字。例：?loc-from → loc、from；communicate_soil_data → communicate、soil、data
def words(name):
    return [w for w in re.split(r"[^a-z]+", name.lower()) if len(w) >= 3]
