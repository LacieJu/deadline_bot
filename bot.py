import sqlite3, datetime as dt
from nlp import tach, bo_dau, bay_gio
from train import huan_luyen

HELP = """Bạn thử gõ:
- thêm nộp báo cáo AI mai 20h ưu tiên cao
- danh sách công việc
- tìm báo cáo / thứ 6 có deadline gì
- sửa việc 1 sang 30/12
- đổi tên việc 1 thành nộp đồ án
- việc 1 ưu tiên thấp
- hoàn thành việc 1
- xóa việc 1"""

class Bot:
    def __init__(self, db="deadline.db"):
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS viec(id INTEGER PRIMARY KEY AUTOINCREMENT, ten TEXT, ngay TEXT, gio TEXT, uu_tien TEXT, xong INTEGER DEFAULT 0)")
        self.model = huan_luyen()

    def ds(self, where="1", args=()):
        return self.db.execute(f"SELECT * FROM viec WHERE {where} ORDER BY xong, ngay, gio", args).fetchall()

    def chay(self, sql, args):
        self.db.execute(sql, args); self.db.commit()

    def hien(self, rows):
        if not rows: return "Không có công việc nào."
        out = []
        for i, ten, ngay, gio, ut, xong in rows:
            tre = " ⚠️ QUÁ HẠN" if not xong and f"{ngay} {gio}" < bay_gio().strftime("%Y-%m-%d %H:%M") else ""
            out.append(f"- {'✅' if xong else '⏳'} **#{i}** {ten}: {gio} {dt.date.fromisoformat(ngay):%d/%m/%Y}, ưu tiên {ut}{tre}")
        return "\n".join(out)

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

    def tra_loi(self, c):
        y, e, s = self.phan_loai(c), tach(c), bo_dau(c).strip()
        if "loi" in e: return e["loi"]
        if y == "them":
            if not e["ten"] or "ngay" not in e: return "Bạn ghi giúp mình cả tên việc và ngày hạn nhé. Ví dụ: thêm nộp báo cáo mai 20h"
            self.chay("INSERT INTO viec(ten,ngay,gio,uu_tien) VALUES(?,?,?,?)", (e["ten"], e["ngay"], e.get("gio", "23:59"), e.get("uu_tien", "Trung bình")))
            return "Đã thêm:\n" + self.hien(self.ds("id=(SELECT MAX(id) FROM viec)"))
        if y == "danh_sach": return self.hien(self.ds())
        if y == "tra_cuu":
            if "id" in e: return self.hien(self.ds("id=?", (e["id"],)))
            if "ngay" in e: return self.hien(self.ds("ngay=?", (e["ngay"],)))
            bo = {"tim","tra","cuu","khi","nao","phai","nop","han","cua","la","bao","gio","xem","deadline","viec","giup","minh","kiem","den","ngay"}
            tu = [w for w in s.split() if w not in bo]
            return self.hien([r for r in self.ds() if tu and all(w in bo_dau(r[1]) for w in tu)])
        if y in ("xoa", "sua", "hoan_thanh", "uu_tien"):
            if "id" not in e: return "Bạn cho mình mã số công việc nhé (gõ “danh sách” để xem)."
            i = e["id"]
            if not self.ds("id=?", (i,)): return f"Không tìm thấy việc #{i}."
            if y == "xoa":
                self.chay("DELETE FROM viec WHERE id=?", (i,)); return f"Đã xóa việc #{i}."
            if y == "hoan_thanh": moi = {"xong": 1}
            elif y == "uu_tien": moi = {k: e[k] for k in ["uu_tien"] if k in e}
            else:
                moi = {k: e[k] for k in ("ngay", "gio", "uu_tien") if k in e}
                if "thành" in c.lower() and "tên" in c.lower(): moi = {"ten": c[c.lower().index("thành") + 5:].strip()}
            if not moi: return "Bạn muốn đổi thành gì? Ví dụ: sửa việc 1 sang 30/12 20h"
            for k, v in moi.items(): self.chay(f"UPDATE viec SET {k}=? WHERE id=?", (v, i))
            return "Đã cập nhật:\n" + self.hien(self.ds("id=?", (i,)))
        return HELP
