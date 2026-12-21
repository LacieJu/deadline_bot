import html, uuid
import streamlit as st
from bot import Bot, HELP
from train import huan_luyen

st.set_page_config(page_title="DeadlineBot", page_icon="⏰")
st.markdown("""<style>
.dau {background:linear-gradient(135deg,#4f46e5,#06b6d4);color:#fff;border-radius:18px;padding:26px 24px;text-align:center;margin-bottom:18px}
.dau h1 {color:#fff;font-size:2rem;margin:0;padding:0}
.dau p {margin:8px 0 0;opacity:.92}
[data-testid="stForm"] {border-radius:16px;padding:22px}
.stButton button, [data-testid="stFormSubmitButton"] button {width:100%;border-radius:10px;font-weight:600}
[data-testid="stFormSubmitButton"] button {background:#4f46e5;color:#fff;border:0}
</style>""", unsafe_allow_html=True)

def tieu_de(phu, slogan=""):
    st.markdown(f'<div class="dau"><h1>DeadlineBot</h1><p>{html.escape(phu)}</p>' + (f'<p><i>{html.escape(slogan)}</i></p>' if slogan else '') + f'</div>', unsafe_allow_html=True)

@st.cache_resource
def tai_mo_hinh(): return huan_luyen()

ss = st.session_state

def vao(user):
    ss.clear()
    ss.user = user
    st.rerun()

if "user" not in ss:
    tieu_de("Trợ lý quản lý công việc cá nhân", "Deadline để DeadlineBot nhớ, bạn chỉ việc làm")
    for tab, che_do in zip(st.tabs(["Đăng nhập", "Đăng ký"]), ["Đăng nhập", "Đăng ký"]):
        with tab, st.form(che_do):
            ten = st.text_input("Tên đăng nhập", key=f"ten{che_do}").strip().lower()
            mk = st.text_input("Mật khẩu (ít nhất 6 ký tự)", type="password", key=f"mk{che_do}")
            if st.form_submit_button(che_do):
                b = Bot(model=tai_mo_hinh())
                if (b.dang_ky if che_do == "Đăng ký" else b.dang_nhap)(ten, mk): vao(ten)
                st.error("Tên đã có người dùng hoặc thông tin chưa hợp lệ." if che_do == "Đăng ký" else "Sai tên đăng nhập hoặc mật khẩu.")
    if st.button("Dùng thử với tài khoản khách"): vao("khach:" + uuid.uuid4().hex)
    st.caption("Tài khoản khách không cần đăng ký. Công việc sẽ không còn khi bạn thoát hoặc tải lại trang.")
    st.stop()

khach = ss.user.startswith("khach:")
bot = Bot(model=tai_mo_hinh(), chu=ss.user)
tieu_de("Xin chào, " + ("bạn đang dùng tài khoản khách" if khach else ss.user))
if "chat" not in ss: ss.chat = [("assistant", HELP)]
if c := st.chat_input("Nhập yêu cầu của bạn về công việc, deadline..."):
    ss.chat += [("user", c), ("assistant", bot.tra_loi(c))]
for vai, nd in ss.chat:
    ban = vai == "user"
    st.markdown(
        f'<div style="display:flex;justify-content:{"flex-end" if ban else "flex-start"};margin:10px 0">'
        f'<div style="max-width:80%;padding:12px 16px;border-radius:16px;color:{"#fff" if ban else "#111"};background:{"#4f46e5" if ban else "#e9edf3"}">'
        f'<b>{"Bạn" if ban else "DeadlineBot"}</b><br>{html.escape(nd).replace(chr(10), "<br>")}</div></div>',
        unsafe_allow_html=True)
with st.sidebar:
    if st.button("Thoát tài khoản khách" if khach else "Đăng xuất"):
        if khach: bot.chay("DELETE FROM viec WHERE chu=?", (ss.user,))
        ss.clear()
        st.rerun()
    st.header("Công việc của bạn")
    rows = bot.ds()
    if not rows: st.caption("Chưa có công việc nào.")
    for r in rows:
        with st.container(border=True):
            st.text(bot.hien([r]))
            a, b = st.columns(2)
            if not r[5] and a.button("Xong", key=f"x{r[0]}"):
                bot.chay("UPDATE viec SET xong=1 WHERE id=?", (r[0],)); st.rerun()
            if b.button("Xóa", key=f"d{r[0]}"):
                bot.chay("DELETE FROM viec WHERE id=?", (r[0],)); st.rerun()
