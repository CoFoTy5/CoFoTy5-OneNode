"""연속 생성 목록 파일 읽기 — CoFoTy5 OneNode · OneNode-LoraTester · riam_zen 공용 (세 곳 모두 같은 파일)
ComfyUI 없이도 테스트할 수 있게 표준 라이브러리만 사용합니다.

열 구성 (엑셀 · CSV, 왼쪽부터 8칸):
    설명 | 출력이름1 | 출력이름2 | 태그1 | - | 태그2 | - | 태그3
- '-' 칸은 칸막이입니다. 태그1이 길어서 옆 칸을 침범해 보이는 것을 막으려고 빈 칸에 - 만 채워 둔 것이라 읽지 않습니다.
  (제목 줄이 있으면 제목 이름으로 열을 찾으므로 칸막이가 없어도, 다른 자리에 있어도 됩니다.)
- 설명     : 목록에 보이는 이름 (알아보기용, 파일 이름에는 안 씀)
- 출력이름 : 저장 파일 이름. 출력이름1 + 출력이름2 를 그대로 이어 붙임 (SS + a01 → SSa01)
- 태그1~3  : 채워진 칸만 순서대로 쉼표로 이어 붙임 (태그1 = 기본, 2·3 = 추가)

- 첫 줄이 제목 줄(설명 · 출력이름1 · 태그1 …)이면 건너뜁니다. 제목 줄이 없어도 위 순서로 읽습니다.
- 엑셀은 시트 하나 = 묶음 하나(시트 이름), CSV · 메모장은 파일 이름이 묶음 이름.
- 설명 칸이 #으로 시작하는 줄, 이름이 # 또는 _ 로 시작하는 시트는 읽지 않습니다 (메모용).
- 태그 1~3이 모두 빈 줄은 건너뜁니다.
- 메모장(.txt): 한 줄에 한 항목, 칸은 | 또는 탭으로 구분 (칸막이 없이 6칸: 설명 | 출력이름1 | 출력이름2 | 태그1 | 태그2 | 태그3).
  [묶음이름] 줄로 묶기. |·탭이 없는 줄은 태그만 쓴 줄.
"""
import csv
import io
import os
import re

EXTS = (".xlsx", ".csv", ".tsv", ".txt")
FORMAT_VERSION = 3  # 설명 | 출력이름1 | 출력이름2 | 태그1 | - | 태그2 | - | 태그3

FIELDS = ("desc", "name1", "name2", "tag1", "tag2", "tag3")
# 제목 줄이 없을 때 읽는 자리: 엑셀 · CSV는 태그 사이에 칸막이(-) 열이 하나씩 있고, 메모장은 칸막이 없음
COLS_SHEET = {"desc": 0, "name1": 1, "name2": 2, "tag1": 3, "tag2": 5, "tag3": 7}
COLS_MEMO = {f: i for i, f in enumerate(FIELDS)}
HEADER_NAMES = {
    "desc": ("설명", "명칭", "메모", "desc", "description"),
    "name1": ("출력이름1", "출력이름", "출력1", "파일이름1", "파일이름", "name1", "name", "output1"),
    "name2": ("출력이름2", "출력2", "파일이름2", "name2", "output2"),
    "tag1": ("태그1", "태그", "tag1", "tag", "tags"),
    "tag2": ("태그2", "tag2"),
    "tag3": ("태그3", "tag3"),
}
_HEAD = {k: {re.sub(r"[\s_\-]+", "", n).lower() for n in v} for k, v in HEADER_NAMES.items()}


def _hnorm(s):
    return re.sub(r"[\s_\-]+", "", str(s or "")).lower()


def _header_map(row):
    """제목 줄이면 {필드: 열 번호}, 아니면 None. 제목 칸이 2개 이상 맞아야 제목 줄로 봄."""
    found = {}
    for i, cell in enumerate(row):
        c = _hnorm(cell)
        for f in FIELDS:
            if f not in found and c in _HEAD[f]:
                found[f] = i
                break
    if len(found) < 2:
        return None
    return {f: found.get(f) for f in FIELDS}  # 제목 줄에 없는 칸은 비어 있는 것으로


def _clean_tag(s):
    s = str(s or "").strip().strip(",").strip()
    return "" if re.fullmatch(r"[-–—_\s]*", s) else s  # - 만 있는 칸(칸막이)은 빈 칸


def join_tags(*parts):
    return ", ".join(p for p in (_clean_tag(x) for x in parts) if p)


def safe_label(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(s or "")).strip(" ._")
    return s[:60]


def make_row(category, desc, name1, name2, tag1, tag2, tag3):
    desc, name1, name2 = (str(x or "").strip() for x in (desc, name1, name2))
    t1, t2, t3 = _clean_tag(tag1), _clean_tag(tag2), _clean_tag(tag3)
    tags = join_tags(t1, t2, t3)
    if not tags:
        return None
    name = safe_label(name1 + name2) or safe_label(desc) or safe_label(tags.split(",")[0])[:30] or "item"
    label = desc or (name1 + name2) or tags.split(",")[0].strip()[:30]
    return {"category": category or "기본", "label": label, "desc": desc, "name": name,
            "name1": name1, "name2": name2, "tags": tags, "tag1": t1, "tag2": t2, "tag3": t3}


def _rows_from_table(table, category, default_cols=None):
    """table: list of row lists → list of row dicts."""
    table = [[("" if c is None else str(c)).strip() for c in r] for r in table]
    table = [r for r in table if any(r)]
    if not table:
        return []
    cols = _header_map(table[0])
    body = table[1:] if cols else table
    cols = cols or default_cols or COLS_SHEET
    out = []
    for r in body:
        if _header_map(r):
            continue  # 중간에 다시 나온 제목 줄
        get = lambda f: r[cols[f]] if cols[f] is not None and cols[f] < len(r) else ""
        if get("desc").startswith("#"):
            continue
        row = make_row(category, *(get(f) for f in FIELDS))
        if row:
            out.append(row)
    return out


def _decode(raw):
    for enc in ("utf-8-sig", "cp949", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _xlsx_sheets(path):
    """Minimal .xlsx reader using only the standard library.
    Yields (sheet_title, table) where table is a list of row lists."""
    import posixpath
    import zipfile
    import xml.etree.ElementTree as ET

    NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

    def col_index(ref):
        n = 0
        for ch in ref:
            if ch.isalpha():
                n = n * 26 + (ord(ch.upper()) - 64)
            else:
                break
        return n - 1

    def text_of(el):
        return "".join(t.text or "" for t in el.iter("{%s}t" % NS["m"]))

    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [text_of(si) for si in root.findall("m:si", NS)]
        rel_target = {}
        if "xl/_rels/workbook.xml.rels" in names:
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")):
                tgt = r.get("Target", "")
                tgt = tgt.lstrip("/") if tgt.startswith("/") else posixpath.normpath(posixpath.join("xl", tgt))
                rel_target[r.get("Id")] = tgt
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        for sh in wb.findall("m:sheets/m:sheet", NS):
            target = rel_target.get(sh.get(REL))
            if not target or target not in names:
                continue
            root = ET.fromstring(z.read(target))
            table = []
            for row in root.findall("m:sheetData/m:row", NS):
                cells = {}
                for c in row.findall("m:c", NS):
                    t, ref = c.get("t"), c.get("r", "")
                    v = c.find("m:v", NS)
                    if t == "s" and v is not None:
                        val = shared[int(v.text)]
                    elif t == "inlineStr":
                        is_ = c.find("m:is", NS)
                        val = text_of(is_) if is_ is not None else ""
                    else:
                        val = v.text if v is not None and v.text is not None else ""
                        if t == "b":
                            val = "TRUE" if val == "1" else "FALSE"
                        elif val.endswith(".0"):
                            val = val[:-2]
                    idx = col_index(ref) if ref else len(cells)
                    cells[idx] = val
                if cells:
                    table.append([cells.get(i, "") for i in range(max(cells) + 1)])
            yield sh.get("name", "Sheet"), table


def _memo_rows(text, stem):
    """메모장: 한 줄에 한 항목. 칸 구분은 | 또는 탭. [묶음] 줄, # · // 줄은 메모."""
    out, cat, table = [], stem, []

    def flush():
        if table:
            out.extend(_rows_from_table(table, cat, COLS_MEMO))
            table.clear()

    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "//")):
            continue
        m = re.fullmatch(r"\[(.+)\]", s)
        if m:
            flush()
            cat = m.group(1).strip()
            continue
        if "|" in s or "\t" in s:
            table.append([c.strip() for c in re.split(r"\||\t", s)])
        else:
            table.append(["", "", "", s])  # 태그만 쓴 줄
    flush()
    return out


def read_items(path):
    name = os.path.basename(path)
    stem = os.path.splitext(name)[0]
    ext = os.path.splitext(name)[1].lower()
    if ext == ".xlsx":
        rows = []
        for title, table in _xlsx_sheets(path):
            if title.startswith(("#", "_")):
                continue  # 메모 · 설명 시트
            rows += _rows_from_table(table, title)
        return rows
    with open(path, "rb") as f:
        text = _decode(f.read())
    if ext == ".txt":
        return _memo_rows(text, stem)
    try:
        delim = csv.Sniffer().sniff(text[:4096], delimiters=",\t;|").delimiter
    except csv.Error:
        delim = "\t" if ext == ".tsv" else ","
    return _rows_from_table(list(csv.reader(io.StringIO(text), delimiter=delim)), stem)


def row_key(row):
    """체크 상태 기억용 키 (묶음 + 출력이름 + 설명)"""
    return f"{row['category']}::{row['name']}::{row['desc']}"
