import html
import streamlit as st
from bot import Bot, HELP
from train import huan_luyen

st.set_page_config(page_title="Trợ lý Deadline", page_icon="⏰")
@st.cache_resource
def tai_mo_hinh(): return huan_luyen()

ss = st.session_state
if "user" not in ss:
    st.title("Trợ lý Deadline")
    che_do = st.radio("Bạn muốn", ["Đăng nhập", "Đăng ký"], horizontal=True)
    ten = st.text_input("Tên đăng nhập").strip().lower()
    mk = st.text_input("Mật khẩu (ít nhất 6 ký tự)", type="password")
    if st.button(che_do):
        b = Bot(model=tai_mo_hinh())
        ok = b.dang_ky(ten, mk) if che_do == "Đăng ký" else b.dang_nhap(ten, mk)
        if ok:
            ss.user = ten
            st.rerun()
        st.error("Tên đã có người dùng hoặc thông tin chưa hợp lệ." if che_do == "Đăng ký" else "Sai tên đăng nhập hoặc mật khẩu.")
    st.stop()
bot = Bot(model=tai_mo_hinh(), chu=ss.user)
if st.sidebar.button(f"Đăng xuất ({ss.user})"):
    ss.clear()
    st.rerun()
st.title("Trợ lý Deadline")
if "chat" not in st.session_state: st.session_state.chat = [("assistant", HELP)]
if c := st.chat_input("Nhập yêu cầu của bạn về công việc, deadline..."):
    st.session_state.chat += [("user", c), ("assistant", bot.tra_loi(c))]
for vai, nd in st.session_state.chat:
    ban = vai == "user"
    st.markdown(
        f'<div style="display:flex;justify-content:{"flex-end" if ban else "flex-start"};margin:10px 0">'
        f'<div style="max-width:80%;padding:12px 16px;border-radius:16px;color:{"#fff" if ban else "#111"};background:{"#2563eb" if ban else "#e9edf3"}">'
        f'<b>{"Bạn" if ban else "Trợ lý"}</b><br>{html.escape(nd).replace(chr(10), "<br>")}</div></div>',
        unsafe_allow_html=True)
with st.sidebar:
    st.header("Công việc của bạn")
    for r in bot.ds():
        st.text(bot.hien([r]))
        a, b = st.columns(2)
        if not r[5] and a.button("Xong", key=f"x{r[0]}"):
            bot.chay("UPDATE viec SET xong=1 WHERE id=?", (r[0],)); st.rerun()
        if b.button("Xóa", key=f"d{r[0]}"):
            bot.chay("DELETE FROM viec WHERE id=?", (r[0],)); st.rerun()
