import base64, html, re, uuid, os
import datetime as dt
import streamlit as st
from bot import Bot, HELP
from train import huan_luyen
from nlp import bay_gio
from llm import Gemini, DEFAULT_MODEL

st.set_page_config(page_title="DeadlineBot", page_icon="⏰")
st.markdown("""<style>
.dau {position:relative;overflow:hidden;text-align:center;color:#fff;border-radius:24px;padding:28px 20px 24px;margin-bottom:20px;
  background:radial-gradient(circle at 12% 15%,rgba(236,72,153,.55),transparent 42%),radial-gradient(circle at 90% 90%,rgba(34,211,238,.6),transparent 45%),linear-gradient(135deg,#1e1b4b,#4338ca 55%,#0e7490);
  border:1px solid rgba(255,255,255,.18);box-shadow:0 14px 36px rgba(67,56,202,.35)}
.dau::before {content:"";position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.16) 1px,transparent 1.5px);background-size:18px 18px}
.dau * {position:relative}
.dau h1 a, .dau h1 span[data-testid="stHeaderActionElements"] {display:none}
.dau h1 {color:#fff;font-size:2.3rem;font-weight:800;letter-spacing:.5px;margin:0;padding:0;text-shadow:0 3px 14px rgba(0,0,0,.35)}
.dau p {margin:8px 0 0;font-size:1.08rem;opacity:.93}
.dau p i {display:inline-block;margin-top:10px;padding:8px 20px;border-radius:999px;font-style:normal;font-size:.95rem;background:rgba(255,255,255,.15);border:1px solid rgba(255,255,255,.3)}
[data-testid="stForm"] {border-radius:16px;padding:22px}
.stButton button, [data-testid="stFormSubmitButton"] button {width:100%;border-radius:10px;font-weight:600}
[data-testid="stFormSubmitButton"] button {background:#4f46e5;color:#fff;border:0}
.block-container, [data-testid="stMainBlockContainer"] {padding-top:2.5rem}
[data-testid="stSidebarHeader"] {height:2.5rem;padding-bottom:0;margin-bottom:0}
[data-testid="stSidebarUserContent"] {padding-top:0;padding-bottom:5rem}
.st-key-thoat {position:fixed;bottom:16px;left:20px;width:240px}
.dong {display:flex;align-items:flex-start;gap:10px;margin:14px 0}
.dong.ban {flex-direction:row-reverse}
.av {width:44px;height:44px;flex:none;border-radius:50%}
.tin {max-width:76%;padding:12px 16px;border-radius:14px;color:#111827;background:#c7e6ff}
.ban .tin {background:#e5dcff}
.the {background:rgba(127,127,127,.09);border-left:5px solid;border-radius:12px;padding:12px 14px;line-height:1.55}
.the .ten {font-weight:700;font-size:1.02rem}
.the .mo {opacity:.75;font-size:.88rem}
.nhan {display:inline-block;margin:8px 6px 0 0;padding:2px 10px;border-radius:99px;font-size:.78rem;font-weight:600;color:#fff}
</style>""", unsafe_allow_html=True)

def tieu_de(phu, slogan=""):
    st.markdown(f'<div class="dau"><h1>DeadlineBot</h1><p>{html.escape(phu)}</p>' + (f'<p><i>{html.escape(slogan)}</i></p>' if slogan else '') + f'</div>', unsafe_allow_html=True)

@st.cache_resource
def tai_mo_hinh(): return huan_luyen()

ss = st.session_state

def anh(than):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 44 44">{than}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()

AV_BOT = anh('<circle cx="22" cy="22" r="22" fill="#dbeafe"/><rect x="9" y="12" width="26" height="21" rx="10" fill="#2563eb"/><rect x="13" y="17" width="18" height="11" rx="5.5" fill="#0f172a"/><circle cx="18" cy="22.5" r="2.3" fill="#67e8f9"/><circle cx="26" cy="22.5" r="2.3" fill="#67e8f9"/><path d="M22 12V7" stroke="#2563eb" stroke-width="2.5"/><circle cx="22" cy="6" r="2.5" fill="#2563eb"/>')
AV_BAN = anh('<circle cx="22" cy="22" r="22" fill="#7c5cf0"/><circle cx="22" cy="17" r="7" fill="#fff"/><path d="M9 36c2-13 24-13 26 0" fill="#fff"/>')

def dinh_dang(nd, ban):
    s = html.escape(nd)
    if not ban:
        s = re.sub(r"(?m)^(Công việc (?:cần làm|đã hoàn thành): .*)$", r"<b>\1</b>", s)
        s = re.sub(r"(?m)^(\s*)(Mã số|Hạn|Mức ưu tiên|Tình trạng):", r"\1<b>\2:</b>", s)
        s = re.sub(r"(?m)^(\d\. )(Tạo deadline|Xem danh sách|Tra cứu deadline|Cập nhật|Đặt mức ưu tiên|Đánh dấu|Xóa công việc)", r"\1<b>\2</b>", s)
        s = re.sub(r"(DeadlineBot|mã số|ĐÃ QUÁ HẠN|Mình có thể giúp bạn:)", r"<b>\1</b>", s)
    return s.replace("\n", "<br>")

def the_viec(r):
    i, ten, ngay, gio, ut, xong = r
    han = dt.datetime.fromisoformat(f"{ngay} {gio}")
    if xong: tt, mau = "Đã hoàn thành", "#16a34a"
    elif han < bay_gio(): tt, mau = "Quá hạn", "#dc2626"
    else:
        n = (han.date() - bay_gio().date()).days
        tt, mau = ("Hôm nay" if n == 0 else f"Còn {n} ngày"), "#2563eb"
    m = {"Cao": "#dc2626", "Trung bình": "#d97706", "Thấp": "#64748b"}[ut]
    return (f'<div class="the" style="border-left-color:{m}"><div class="ten">{i}. {html.escape(ten)}</div>'
            f'<div class="mo">Hạn <b>{gio}</b> ngày <b>{han:%d/%m/%Y}</b></div>'
            f'<span class="nhan" style="background:{m}">Ưu tiên {ut.lower()}</span><span class="nhan" style="background:{mau}">{tt}</span></div>')

def vao(user):
    ss.clear()
    ss.user = user
    st.rerun()

if "user" not in ss:
    st.markdown("<style>.block-container, [data-testid='stMainBlockContainer'] {max-width:520px}</style>", unsafe_allow_html=True)
    tieu_de("Trợ lý quản lý công việc cá nhân", "Deadline để DeadlineBot nhớ, bạn chỉ việc làm")
    for tab, che_do in zip(st.tabs(["Đăng nhập", "Đăng ký"]), ["Đăng nhập", "Đăng ký"]):
        with tab, st.form(che_do):
            ten = st.text_input("Tên đăng nhập", key=f"ten{che_do}").strip().lower()
            mk = st.text_input("Mật khẩu (ít nhất 6 ký tự)", type="password", key=f"mk{che_do}")
            lai = st.text_input("Nhập lại mật khẩu", type="password", key="mk_lai") if che_do == "Đăng ký" else mk
            if st.form_submit_button(che_do):
                if lai != mk:
                    st.error("Hai mật khẩu chưa khớp, bạn nhập lại giúp mình nhé.")
                else:
                    b = Bot(model=tai_mo_hinh())
                    if (b.dang_ky if che_do == "Đăng ký" else b.dang_nhap)(ten, mk): vao(ten)
                    st.error("Tên đã có người dùng hoặc thông tin chưa hợp lệ." if che_do == "Đăng ký" else "Sai tên đăng nhập hoặc mật khẩu.")
    if st.button("Dùng thử với tài khoản khách"): vao("khach:" + uuid.uuid4().hex)
    st.caption("Tài khoản khách không cần đăng ký. Công việc sẽ không còn khi bạn thoát hoặc tải lại trang.")
    st.stop()

khach = ss.user.startswith("khach:")
def cau_hinh(key, default=""):
    try:
        return str(st.secrets.get(key, os.getenv(key, default)))
    except (FileNotFoundError, KeyError):
        return os.getenv(key, default)

gemini = Gemini(cau_hinh("GEMINI_API_KEY"), cau_hinh("GEMINI_MODEL", DEFAULT_MODEL))
dung_ai = gemini.enabled  # Tự động bật khi cấu hình Gemini hợp lệ.
bot = Bot(model=tai_mo_hinh(), chu=ss.user, gemini=gemini if dung_ai else None)
bot.context = ss.get("context", {})
loi_chao = "Xin chào, " + ("bạn đang dùng tài khoản khách" if khach else ss.user)
st.markdown("""<style>
.thanh {position:fixed;top:0;left:0;right:0;height:64px;z-index:999980;display:flex;align-items:center;gap:12px;padding:0 64px;
  background:#1c1b22;color:#fff;border-bottom:1px solid rgba(255,255,255,.08);box-shadow:0 6px 20px rgba(0,0,0,.25)}
.thanh::after {content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:linear-gradient(90deg,#ec4899,#6366f1,#22d3ee)}
.thanh img {width:40px;height:40px}
.thanh b {display:block;font-size:1.2rem;line-height:1.25}
.thanh span {display:block;font-size:.8rem;color:#a5b4c8}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {top:64px;height:calc(100vh - 64px)}
.block-container, [data-testid="stMainBlockContainer"] {padding-top:80px}
[data-testid="stSidebarUserContent"] {padding-top:.5rem}
</style>""", unsafe_allow_html=True)
st.markdown(f'<div class="thanh"><img src="{AV_BOT}" alt=""><div><b>DeadlineBot</b><span>{html.escape(loi_chao)}</span></div><details style="margin-left:auto;font-size:.78rem;position:relative"><summary style="cursor:pointer;color:#a5b4c8">Quyền riêng tư</summary><div style="position:absolute;right:0;top:24px;width:240px;max-width:75vw;background:#262630;color:#fff;padding:12px;border-radius:10px;box-shadow:0 6px 20px #15151566">Khi Gemini được cấu hình, câu chat liên quan có thể được gửi tới Google. Không nhập thông tin nhạy cảm.</div></details></div>', unsafe_allow_html=True)
if "chat" not in ss: ss.chat = [("assistant", HELP)]
def tin_html(vai, nd):
    ban = vai == "user"
    return (f'<div class="dong {"ban" if ban else ""}"><img class="av" src="{AV_BAN if ban else AV_BOT}" alt="{"Bạn" if ban else "DeadlineBot"}">'
            f'<div class="tin">{dinh_dang(nd, ban)}</div></div>')

c = st.chat_input("Nhập yêu cầu của bạn về công việc, deadline...")
# Render the conversation before waiting on any network request. One markdown block
# for existing messages reduces per-message Streamlit element overhead.
if ss.chat:
    st.markdown("\n".join(tin_html(vai, nd) for vai, nd in ss.chat), unsafe_allow_html=True)
if c:
    st.markdown(tin_html("user",c), unsafe_allow_html=True)
    bot.dang_cho = ss.get("cho")
    with st.spinner("DeadlineBot đang xử lý..."):
        phan_hoi = bot.tra_loi(c, history=ss.chat)
    ss.chat += [("user", c), ("assistant", phan_hoi)]
    ss.cho = bot.dang_cho
    ss.context = bot.context
    ss.engine = bot.last_engine
    ss.gemini_error = gemini.error
    st.markdown(tin_html("assistant",phan_hoi), unsafe_allow_html=True)
with st.sidebar:
    st.header("Công việc của bạn")
    rows = bot.ds()
    if not rows: st.caption("Chưa có công việc nào.")
    for r in rows:
        st.markdown(the_viec(r), unsafe_allow_html=True)
        a, b = st.columns(2)
        if not r[5] and a.button("Hoàn thành", key=f"x{r[0]}"):
            bot.xong_viec(r[0]); ss.pop("context", None); ss.pop("cho", None); st.rerun()
        if b.button("Xóa", key=f"d{r[0]}"):
            bot.xoa_viec(r[0]); ss.pop("context", None); ss.pop("cho", None); st.rerun()
    with st.container(key="thoat"):
        if st.button("Thoát tài khoản khách" if khach else "Đăng xuất"):
            if khach: bot.chay("DELETE FROM viec WHERE chu=?", (ss.user,))
            ss.clear()
            st.rerun()
