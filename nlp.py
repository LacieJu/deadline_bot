import re, unicodedata, datetime as dt
from zoneinfo import ZoneInfo

def bo_dau(s):
    s = unicodedata.normalize("NFC", s.lower()).replace("đ", "d")
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s)

def bay_gio():
    return dt.datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)

def tach(text, now=None):
    """Tách mã số, ngày, giờ, mức ưu tiên, tên việc. Trả về dict."""
    now = now or bay_gio()
    goc = unicodedata.normalize("NFC", text.strip())
    s, spans, r = bo_dau(goc), [], {}
    def tim(p):
        for m in re.finditer(p, s):
            if not any(m.start() < b and a < m.end() for a, b in spans):
                spans.append(m.span()); return m
    m = tim(r"(?:#|\b(?:so|ma|id|viec|deadline) (?:so )?)(\d+)\b(?![/:h])")
    if m: r["id"] = int(m[1])
    m = tim(r"\b(?:(?:muc )?(?:do )?uu tien(?: (?:la|thanh|len|xuong))? |(?:la|len|xuong) )(cao|trung binh|thap|gap|khan)\b|\b(gap|khan)(?= lam\b| cap\b)(?: lam| cap)")
    if m: r["uu_tien"] = {"trung binh": "Trung bình", "thap": "Thấp"}.get(m[1] or m[2], "Cao")
    day = None
    try:
        if m := tim(r"\b(?:ngay )?(\d{1,2})/(\d{1,2})(?:/(\d{4}))?"):
            day = dt.date(int(m[3] or now.year), int(m[2]), int(m[1]))
            if not m[3] and day < now.date(): day = day.replace(year=now.year + 1)
        elif m := tim(r"\b(\d+) ngay nua\b"): day = now.date() + dt.timedelta(int(m[1]))
        elif m := tim(r"\b(hom nay|toi nay|ngay mai|mai|ngay kia|mot)\b"):
            day = now.date() + dt.timedelta({"hom nay":0,"toi nay":0,"ngay kia":2,"mot":2}.get(m[1], 1))
        elif m := tim(r"\b(?:thu ([2-7])|chu nhat)( tuan sau)?\b"):
            wd = int(m[1]) - 2 if m[1] else 6
            if m[2]: day = now.date() + dt.timedelta(7 - now.weekday() + wd)
            else: day = now.date() + dt.timedelta((wd - now.weekday()) % 7)
    except ValueError:
        r["loi"] = "Ngày không hợp lệ."
    if day: r["ngay"] = day.isoformat()
    if m := tim(r"\b(?:luc )?(\d{1,2})(?:h|:| gio)(\d{2})?(?: (sang|chieu|toi))?"):
        h, p = int(m[1]), int(m[2] or 0)
        if m[3] in ("chieu", "toi") and h < 12: h += 12
        if h < 24 and p < 60: r["gio"] = f"{h:02d}:{p:02d}"
        else: r["loi"] = "Giờ không hợp lệ."
    t = "".join(" " if any(a <= i < b for a, b in spans) else c for i, c in enumerate(goc))
    t = re.sub(r"(?i)^\s*(?:(?:hãy|giúp|cho|mình|tôi|tao|thêm|tạo|đặt|ghi|nhắc|lưu|mới|deadline|công việc|việc|them|tao|nhac)\b[\s:]*)+", "", t)
    t = re.sub(r"(?i)(\s+(hạn|han|vào|vao|lúc|trước|đến|ưu tiên|nhé|nha))+\s*$", "", " ".join(t.split()))
    r["ten"] = t.strip(" ,.:-")
    return r
