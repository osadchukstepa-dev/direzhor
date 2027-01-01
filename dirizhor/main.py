import streamlit as st
import shelve
from ranks import ensure_user_fields, get_user_rank

st.set_page_config(
    page_title="Elbrus bank",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DB_FILE = "server_bank_db"
ADMIN_CODE = "248769794510455"

@st.cache_resource
def get_global_db():
    return {}

global_db = get_global_db()

defaults = {
    "n": 60000.0,
    "b": 1000.0,
    "nickname": "",
    "credit_taken": 0.0,
    "is_admin": False,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(circle at 10% 10%, rgba(120, 80, 255, 0.35), transparent 30%),
            radial-gradient(circle at 90% 20%, rgba(0, 180, 255, 0.30), transparent 30%),
            radial-gradient(circle at 50% 100%, rgba(255, 80, 180, 0.25), transparent 35%),
            linear-gradient(135deg, #090914, #111329, #0b1022);
        background-attachment: fixed;
    }
    .block-container { padding-top: 1.5rem; padding-bottom: 4rem; }
    section[data-testid="stSidebar"] {
        background: rgba(10, 12, 30, 0.85);
        backdrop-filter: blur(25px);
        border-right: 1px solid rgba(255,255,255,0.10);
    }
    .stButton > button {
        border-radius: 16px;
        border: 1px solid rgba(255,255,255,0.15);
        background: rgba(255,255,255,0.08);
        color: white;
        backdrop-filter: blur(15px);
    }
    div[data-testid="stMetric"] {
        background: rgba(255,255,255,0.07);
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 20px;
        padding: 18px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

nickname = st.session_state.get("nickname", "").strip()
current_user_rank_label = ""
user_banned_state = False
ban_info = {}

if nickname:
    try:
        db = shelve.open(DB_FILE, writeback=True)
        if nickname in db:
            user = ensure_user_fields(db[nickname])
            u_rank = get_user_rank(user)
            current_rank_id = f"{u_rank['level']}_{u_rank.get('prestige', 0)}"

            last_cel = user.get("last_celebrated_rank")
            if last_cel is None:
                user["last_celebrated_rank"] = current_rank_id
            elif last_cel != current_rank_id:
                user["last_celebrated_rank"] = current_rank_id
                st.balloons()
                st.toast(f"🎉 Новое звание: {u_rank['icon']} {u_rank['name']}!", icon="🏆")
                st.success(f"🎊 **ПОВЫШЕНИЕ ЗВАНИЯ!** Поздравляем, вы достигли уровня **{u_rank['icon']} {u_rank['name']}**!")

            db[nickname] = user
            db.sync()

            current_user_rank_label = f"{u_rank['icon']} {u_rank['name']}"
            st.session_state.b = float(user.get("balance", 1000.0))
            st.session_state.n = float(user.get("credit_limit", 60000.0))
            loans = user.get("loans", list())
            st.session_state.credit_taken = sum(float(l.get("amount", 0)) for l in loans)

            if user.get("is_banned", False):
                user_banned_state = True
                ban_info = {
                    "reason": user.get("ban_reason") or "Нарушение правил банка",
                    "is_vip": (u_rank["level"] == 4),
                    "appeal_sent": bool(user.get("ban_appeal", False)),
                    "appeal_text": str(user.get("ban_appeal_text", ""))
                }
        db.close()
    except Exception as e:
        st.error(f"Ошибка базы данных: {e}")

with st.sidebar:
    if nickname:
        st.markdown("### 👤 Профиль")
        st.write(f"**{nickname}** ({current_user_rank_label})")
        st.metric("Баланс", f"{st.session_state.b:,.2f} ₽".replace(",", " "))
        st.divider()

    st.markdown("### 🛡️ Администратор")
    if not st.session_state.is_admin:
        admin_password = st.text_input("Код администратора", type="password", key="admin_password_input")
        if st.button("Войти как админ", use_container_width=True):
            if admin_password == ADMIN_CODE:
                st.session_state.is_admin = True
                st.rerun()
            else:
                st.error("Неверный код!")
    else:
        st.success("Вы вошли как Администратор")
        if st.button("Выйти из админки", use_container_width=True):
            st.session_state.is_admin = False
            st.rerun()

# =========================================================
# ЭКРАН БЛОКИРОВКИ И АПЕЛЛЯЦИИ
# =========================================================
if user_banned_state:
    st.error("⛔ **ВАШ АККАУНТ ЗАБЛОКИРОВАН АДМИНИСТРАТОРОМ**")
    st.write(f"**Причина блокировки:** {ban_info['reason']}")
    st.divider()

    if ban_info["is_vip"]:
        st.info("👑 Как обладатель звания **VIP**, вы имеете право подать апелляцию и оспорить бан!")
        if ban_info["appeal_sent"]:
            st.warning(f"📩 Ваша заявка уже отправлена администратору:\n\n*«{ban_info['appeal_text']}»*")
        else:
            appeal_msg = st.text_area("Напишите объяснение для администратора:", placeholder="Прошу разблокировать, я всё верну вовремя...")
            if st.button("📨 Отправить апелляцию на разбан", type="primary"):
                if appeal_msg.strip():
                    db = shelve.open(DB_FILE, writeback=True)
                    try:
                        u_save = ensure_user_fields(db[nickname])
                        u_save["ban_appeal"] = True
                        u_save["ban_appeal_text"] = appeal_msg.strip()
                        db[nickname] = u_save
                        db.sync()
                    finally:
                        db.close()
                    st.success("✅ Запрос на разбан отправлен администратору!")
                    st.rerun()
                else:
                    st.warning("Напишите текст обращения перед отправкой.")
    else:
        st.caption("Оспорить блокировку могут только пользователи со званием 👑 VIP.")

    if st.session_state.is_admin:
        st.divider()
        if st.button("🛡️ Снять бан (кнопка для теста админа)"):
            db = shelve.open(DB_FILE, writeback=True)
            try:
                u_save = ensure_user_fields(db[nickname])
                u_save["is_banned"] = False
                u_save["ban_reason"] = ""
                u_save["ban_appeal"] = False
                u_save["ban_appeal_text"] = ""
                db[nickname] = u_save
                db.sync()
            finally:
                db.close()
            st.rerun()

    if st.button("🚪 Выйти из аккаунта"):
        st.session_state.nickname = ""
        st.rerun()

    st.stop()

pg_home = st.Page("page_2.py", title="Главная", icon="🏠", default=True)
pg_kredits = st.Page("kredits.py", title="Кредиты", icon="💳")
pg_roulette = st.Page("roulette.py", title="Рулетка", icon="🎯")
pg_lines = st.Page("lines.py", title="Lines", icon="〰️")
pg_reg = st.Page("project.py", title="Аккаунт", icon="👤")

pages_list = [pg_home, pg_kredits, pg_roulette, pg_lines, pg_reg]

if st.session_state.is_admin:
    pg_admin = st.Page("admin.py", title="Админка", icon="🛡️")
    pages_list.append(pg_admin)

pg = st.navigation(pages_list, position="top")
pg.run()
