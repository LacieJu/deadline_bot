import hashlib, os, re, sqlite3, datetime as dt
from nlp import tach, bo_dau, bay_gio
from train import huan_luyen
from hoidap import HoiDap, DU_LIEU

HUONG_DAN = """Mình có thể giúp bạn:
1. Tạo deadline: cho mình biết tên việc, ngày hạn, giờ và mức ưu tiên (nếu có).
2. Xem danh sách công việc đang cần làm.
3. Tra cứu deadline theo tên việc hoặc theo ngày.
4. Cập nhật ngày, giờ hoặc tên của một công việc.
5. Đặt mức ưu tiên: cao, trung bình hoặc thấp.
6. Đánh dấu công việc đã hoàn thành.
7. Xóa công việc không còn cần nữa.
Khi sửa, xóa hoặc đánh dấu hoàn thành, bạn nhớ kèm mã số của công việc nhé."""
HELP = "Chào bạn! Mình là DeadlineBot, giúp bạn ghi nhớ và theo dõi các hạn công việc.\n\n" + HUONG_DAN + "\n\nHôm nay bạn muốn mình hỗ trợ việc gì?"
THU = ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]

class Bot:
    def __init__(self, db="deadline_v2.db", model=None, chu=""):
        self.chu = chu
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS viec(id INTEGER PRIMARY KEY AUTOINCREMENT, ten TEXT, ngay TEXT, gio TEXT, uu_tien TEXT, xong INTEGER DEFAULT 0, chu TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS tk(ten TEXT PRIMARY KEY, muoi BLOB, mk BLOB)")
        self.nang_cap()
        self.hoidap = HoiDap()
        self.model = model or huan_luyen()

    def nang_cap(self):
        if "so" not in [c[1] for c in self.db.execute("PRAGMA table_info(viec)")]:
            self.chay("ALTER TABLE viec ADD COLUMN so INTEGER", ())
            self.chay("UPDATE viec SET so=id", ())

    def xong_viec(self, so):
        self.chay("UPDATE viec SET xong=1 WHERE so=? AND chu=?", (so, self.chu))

    def xoa_viec(self, so):
        self.chay("DELETE FROM viec WHERE so=? AND chu=?", (so, self.chu))

    def ds(self, where="1", args=()):
        return self.db.execute(f"SELECT so,ten,ngay,gio,uu_tien,xong FROM viec WHERE chu=? AND ({where}) ORDER BY xong, ngay, gio", (self.chu, *args)).fetchall()

    def _bam(self, mk, muoi):
        return hashlib.pbkdf2_hmac("sha256", mk.encode(), muoi, 100_000)

    def dang_ky(self, ten, mk):
        if not ten or len(mk) < 6: return False
        muoi = os.urandom(16)
        try: self.chay("INSERT INTO tk VALUES(?,?,?)", (ten, muoi, self._bam(mk, muoi)))
        except sqlite3.IntegrityError: return False
        return True

    def dang_nhap(self, ten, mk):
        r = self.db.execute("SELECT muoi, mk FROM tk WHERE ten=?", (ten,)).fetchone()
        return bool(r) and self._bam(mk, r[0]) == r[1]

    def chay(self, sql, args):
        self.db.execute(sql, args); self.db.commit()

    def hien(self, rows):
        if not rows: return "Hiện không có công việc nào phù hợp."
        out, nay = [], bay_gio()
        for i, ten, ngay, gio, ut, xong in rows:
            d = dt.date.fromisoformat(ngay); n = (d - nay.date()).days
            if xong: tt = "đã hoàn thành"
            elif f"{ngay} {gio}" < nay.strftime("%Y-%m-%d %H:%M"): tt = "chưa hoàn thành, ĐÃ QUÁ HẠN"
            else: tt = "chưa hoàn thành, " + ("hạn ngay hôm nay" if n == 0 else f"còn {n} ngày")
            out.append(f"Công việc {'đã hoàn thành' if xong else 'cần làm'}: {ten}\n   Mã số: {i}\n   Hạn: {gio}, {THU[d.weekday()]} ngày {d:%d/%m/%Y}\n   Mức ưu tiên: {ut}\n   Tình trạng: {tt}")
        return "\n\n".join(out)

    def y_dinh(self, c):
        p = self.model.predict_proba([c])[0]
        return self.model.classes_[p.argmax()] if p.max() >= .35 else "khac"

    def phan_loai(self, c):
        y, e, s = self.y_dinh(c), tach(c), bo_dau(c).strip()
        # luật ưu tiên cho các lệnh rõ ràng ở đầu câu (phương pháp kết hợp)
        for p, v in (("them ", "them"), ("tao ", "them"), ("xoa ", "xoa"), ("sua ", "sua"), ("doi ", "sua"), ("tim ", "tra_cuu"), ("hoan thanh ", "hoan_thanh")):
            if s.startswith(p): y = v
        if y == "sua" and "uu_tien" in e and "ngay" not in e and "gio" not in e: y = "uu_tien"
        return y

    BO = set("xoa sua doi cap nhat hoan thanh danh dau xong viec cong deadline uu tien muc do cao thap trung binh gap khan sang thanh ten gio ngay han "
             "minh toi da roi r nhe nha di cho cai giup hay len xuong la de bo huy muon can vao luc den lai o".split())

    def tim_theo_ten(self, c, y):
        """Tìm việc mà tên chứa TẤT CẢ các từ nội dung người dùng nhắc đến."""
        if y == "sua" and "tên" in c.lower() and "thành" in c.lower(): c = c[:c.lower().index("thành")]
        tu = {w for w in re.findall(r"[a-z0-9]+", bo_dau(tach(c)["ten"])) if w not in self.BO}
        rows = self.ds("xong=0" if y == "hoan_thanh" else "1")
        for bo in (set(), {"nop", "lam"}):
            can = tu - bo
            kq = [r for r in rows if can and can <= set(re.findall(r"[a-z0-9]+", bo_dau(r[1])))]
            if kq: return [r for r in kq if not r[5]] or kq   # ưu tiên việc chưa xong
        return []

    dang_cho = None   # (ý định, câu gốc) đang chờ người dùng bổ sung thông tin

    def tra_loi(self, c):
        cho, self.dang_cho = self.dang_cho, None
        s = bo_dau(c).strip(" .!?")
        so = re.fullmatch(r"(?:(?:cong )?viec |ma |deadline )?(?:so )?#?(\d+)(?: nhe| nha| di)?", s)
        if cho:
            y, goc = cho
            if s in ("huy", "thoi", "khong", "bo qua", "khong can nua"):
                return "Được rồi, mình đã bỏ qua yêu cầu đó. Bạn cần gì cứ nhắn mình nhé."
            e = tach(c)
            lenh = s.startswith(("them ", "tao ", "tim ", "xoa ", "sua ", "hoan thanh ", "danh sach", "xem "))
            if so and y != "them": return self._xu_ly(f"{goc} việc {so[1]}", y)
            if not lenh and "id" not in e:
                tim = self.tim_theo_ten(c, y) if y != "them" else []
                if len(tim) == 1: return self._xu_ly(f"{goc} việc {tim[0][0]}", y)
                if y == "them" and (not tach(goc)["ten"] or "ngay" in e or "gio" in e): return self._xu_ly(f"{goc} {c}", y)
                if y == "sua" and {"ngay", "gio", "uu_tien"} & e.keys(): return self._xu_ly(f"{goc} {c}", y)
        if so:
            rows = self.ds("so=?", (int(so[1]),))
            if rows: return self.hien(rows) + "\n\nBạn muốn làm gì với công việc này: hoàn thành, sửa hay xóa?"
        return self._xu_ly(c)

    def _xu_ly(self, c, ep=None):
        y, e, s = ep or self.phan_loai(c), tach(c), bo_dau(c).strip()
        ngan = len(s.split()) <= 5
        lenh = s.startswith(("them ", "tao ", "tim ", "xoa ", "sua ", "hoan thanh ", "danh sach"))
        if not lenh and "id" not in e and "ngay" not in e and "gio" not in e and (k := self.hoidap.tim(c)) is not None and (k == 0 or not re.search(r"uu tien|gap nhat|lam truoc", s)):
            return DU_LIEU[k][1] or HUONG_DAN
        if ngan and re.match(r"(xin chao|chao|hello|hi|alo|hey)\b", s): return HELP
        if ngan and re.search(r"cam on|thank", s): return "Không có gì đâu bạn. Khi có thêm hạn công việc mới, bạn cứ nhắn cho mình nhé."
        if ngan and re.search(r"tam biet|bye", s): return "Tạm biệt bạn, chúc bạn hoàn thành công việc đúng hạn!"
        trung = []
        if y in ("xoa", "sua", "hoan_thanh", "uu_tien") and "id" not in e:
            trung = self.tim_theo_ten(c, y)
            if len(trung) == 1: e["id"] = trung[0][0]
        if "loi" in e: return e["loi"] + " Bạn kiểm tra lại rồi nhắn giúp mình nhé."
        if y == "them":
            if not e["ten"] or "ngay" not in e:
                self.dang_cho = ("them", c)
                return ("Mình chưa thể tạo deadline vì còn thiếu " + ("tên công việc" if not e["ten"] else "ngày đến hạn") + ". Bạn chỉ cần nhắn thêm phần còn thiếu nhé.")
            self.chay("INSERT INTO viec(ten,ngay,gio,uu_tien,chu,so) VALUES(?,?,?,?,?,(SELECT COALESCE(MAX(so),0)+1 FROM viec WHERE chu=?))", (e["ten"], e["ngay"], e.get("gio", "23:59"), e.get("uu_tien", "Trung bình"), self.chu, self.chu))
            return "Mình đã ghi lại deadline mới cho bạn:\n\n" + self.hien(self.ds("so=(SELECT MAX(so) FROM viec WHERE chu=?)", (self.chu,)))
        if y in ("danh_sach", "xoa", "sua", "hoan_thanh", "uu_tien") and not self.ds():
            return "Hiện tại bạn chưa có công việc nào trong danh sách. Khi có deadline mới, bạn nhắn cho mình để ghi lại nhé."
        if y != "them" and "id" not in e and re.search(r"uu tien|gap nhat|lam truoc|quan trong nhat|khan cap", s):
            cho = self.ds("xong=0")
            if not cho: return "Hiện tại bạn không có công việc nào đang chờ, nên chưa có việc gì cần ưu tiên."
            hang = {"Cao": 0, "Trung bình": 1, "Thấp": 2}
            cho.sort(key=lambda r: (hang[r[4]], r[2], r[3]))
            gan = min(cho, key=lambda r: (r[2], r[3]))
            tl = "Theo mức ưu tiên rồi đến hạn chót, bạn nên làm việc này trước:\n\n" + self.hien(cho[:1])
            if gan[0] != cho[0][0]: tl += "\n\nBạn cũng lưu ý, công việc có hạn sớm nhất là:\n\n" + self.hien([gan])
            if cho[1:]: tl += "\n\nCác việc tiếp theo theo thứ tự ưu tiên:\n\n" + self.hien(cho[1:])
            return tl
        if y == "danh_sach": 
            cho = self.ds("xong=0")
            xong = self.ds("xong=1")
            tl = f"Bạn đang có {len(cho)} công việc cần làm:\n\n" + self.hien(cho) if cho else "Bạn không còn công việc nào đang chờ. Làm tốt lắm!"
            return tl + (f"\n\nCác công việc đã hoàn thành:\n\n" + self.hien(xong) if xong else "")
        if y == "tra_cuu":
            if "id" in e: return self.hien(self.ds("so=?", (e["id"],)))
            if "ngay" in e: return self.hien(self.ds("ngay=?", (e["ngay"],)))
            bo = {"tim","tra","cuu","khi","nao","phai","nop","han","cua","la","bao","gio","xem","deadline","viec","giup","minh","kiem","den","ngay"}
            tu = [w for w in s.split() if w not in bo]
            return self.hien([r for r in self.ds() if tu and all(w in bo_dau(r[1]) for w in tu)])
        if y in ("xoa", "sua", "hoan_thanh", "uu_tien"):
            if "id" not in e:
                self.dang_cho = (y, c)
                if trung: return "Mình thấy có nhiều công việc khớp với tên bạn nhắc. Bạn chọn giúp mình bằng mã số nhé.\n\n" + self.hien(trung)
                viec = {"xoa": "xóa", "sua": "sửa", "hoan_thanh": "đánh dấu hoàn thành", "uu_tien": "đổi mức ưu tiên"}[y]
                return f"Bạn muốn {viec} công việc nào? Bạn nhắn tên công việc hoặc mã số đều được.\n\n" + self.hien(self.ds() if y == "xoa" else self.ds("xong=0"))
            i = e["id"]
            if not self.ds("so=?", (i,)): return f"Mình không tìm thấy công việc số {i}. Bạn hãy xem lại danh sách công việc để lấy đúng mã số nhé."
            if y == "xoa":
                self.xoa_viec(i); return f"Mình đã xóa công việc số {i} khỏi danh sách của bạn."
            if y == "hoan_thanh": moi = {"xong": 1}
            elif y == "uu_tien": moi = {k: e[k] for k in ["uu_tien"] if k in e}
            else:
                moi = {k: e[k] for k in ("ngay", "gio", "uu_tien") if k in e}
                if "thành" in c.lower() and "tên" in c.lower(): moi = {"ten": c[c.lower().index("thành") + 5:].strip()}
            if not moi:
                self.dang_cho = ("sua", f"sửa việc {i}")
                return "Bạn muốn thay đổi điều gì ở công việc này: ngày, giờ, tên hay mức ưu tiên? Hãy nhắn lại kèm nội dung mới nhé."
            for k, v in moi.items(): self.chay(f"UPDATE viec SET {k}=? WHERE so=? AND chu=?", (v, i, self.chu))
            return ("Chúc mừng bạn đã hoàn thành công việc!\n\n" if y == "hoan_thanh" else "Mình đã cập nhật công việc cho bạn:\n\n") + self.hien(self.ds("so=?", (i,)))
        return "Xin lỗi, mình chưa hiểu yêu cầu này hoặc nó nằm ngoài khả năng của mình.\n\n" + HUONG_DAN
