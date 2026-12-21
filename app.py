import streamlit as st
from bot import Bot, HELP

st.set_page_config(page_title="Trợ lý Deadline", page_icon="⏰")
try: mk = st.secrets.get("password")
except Exception: mk = None
if mk and st.text_input("Mật khẩu", type="password") != mk: st.stop()

@st.cache_resource
def tao_bot(): return Bot()
bot = tao_bot()
st.title("⏰ Trợ lý Deadline")
if "chat" not in st.session_state: st.session_state.chat = [("assistant", HELP)]
if c := st.chat_input("Ví dụ: thêm nộp báo cáo mai 20h ưu tiên cao"):
    st.session_state.chat += [("user", c), ("assistant", bot.tra_loi(c))]
for vai, nd in st.session_state.chat:
    st.chat_message(vai).markdown(nd)
with st.sidebar:
    st.header("Công việc của bạn")
    for r in bot.ds():
        st.markdown(bot.hien([r]))
        a, b = st.columns(2)
        if not r[5] and a.button("Xong", key=f"x{r[0]}"):
            bot.chay("UPDATE viec SET xong=1 WHERE id=?", (r[0],)); st.rerun()
        if b.button("Xóa", key=f"d{r[0]}"):
            bot.chay("DELETE FROM viec WHERE id=?", (r[0],)); st.rerun()
