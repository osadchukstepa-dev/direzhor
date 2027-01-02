import streamlit as st
from ranks import RANKS_CONFIG, THEMES_CONFIG, open_safe_db, ensure_user_fields, get_user_rank, get_next_rank, render_rank_svg

username = st.session_state.get("nickname", "").strip()
st.title("🏠 Elbrus bank")

if not username:
    st.warning("У вас нет аккаунта. Перейдите во вкладку «Аккаунт» и войдите.")
    if st.button("👤 Перейти к входу / регистрации", type="primary"):
        st.switch_page("project.py")
    st.stop()

db = open_safe_db()

if username not in db:
    db[username] = ensure_user_fields({})
    db.sync()

user_data = ensure_user_fields(db[username])

balance = float(user_data.get("balance", 1000.0))
loans = user_data.get("loans", list())
current_rank = get_user_rank(user_data)
next_rank = get_next_rank(user_data)
points = int(user_data.get("rank_points", 0))
cur_theme = user_data.get("theme", "cosmic")

active_debt = sum(
    float(l.get("repayment", 0))
    for l in loans
    if l.get("status", "active") != "closed"
)

st.session_state.b = balance

account_tab, credits_tab = st.tabs(["👤 Профиль", "💳 Кредиты и Прогресс"])

with account_tab:
    col_hi, col_badge = st.columns([4, 1])
    with col_hi:
        st.subheader(f"Привет, {username}")
        st.caption(f"Текущее звание: **{current_rank['icon']} {current_rank['name']}**")
    with col_badge:
        st.markdown(render_rank_svg(current_rank["level"], current_rank.get("prestige", 0)), unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💰 Баланс", f"{balance:,.2f} ₽".replace(",", " "))
    c2.metric("🏅 Звание", f"{current_rank['icon']} {current_rank['name']}")
    c3.metric("💳 К возврату", f"{active_debt:,.2f} ₽".replace(",", " "))
    c4.metric("📉 Ставка", f"{current_rank['rate_mod']:+.2f}% / д")

    st.divider()

    unlocked_keys = [
        k for k, v in THEMES_CONFIG.items()
        if int(current_rank["level"]) in range(v["min_level"], 10)
    ]
    if not unlocked_keys:
        unlocked_keys = ["cosmic"]

    default_idx = unlocked_keys.index(cur_theme) if cur_theme in unlocked_keys else 0

    selected_theme = st.selectbox(
        f"🎨 Тема оформления (доступно {len(unlocked_keys)} из {len(THEMES_CONFIG)}):",
        options=unlocked_keys,
        index=default_idx,
        format_func=lambda k: THEMES_CONFIG[k]["name"].split(" (")[0],
        key="profile_theme_select"
    )

    if selected_theme != cur_theme:
        user_data["theme"] = selected_theme
        db[username] = user_data
        db.sync()
        st.rerun()

with credits_tab:
    st.subheader("📈 Прогресс по званию и Престижу")

    if next_rank:
        if next_rank.get("is_prestige_step"):
            prev_m = next_rank["min_points"] - 1000
            prog = max(0.0, min(1.0, (points - prev_m) / 1000))
            left_pts = max(0, next_rank["min_points"] - points)
            st.progress(prog, text=f"💎 {current_rank['name']}  ➔  {next_rank['name']}  ({points} / {next_rank['min_points']} очков)")
            st.info(
                f"💎 До следующего уровня **«{next_rank['name']}»** осталось **{left_pts} очков**.\n\n"
                f"⏳ Свободные очки сверх 1000 можно обменять в Рулетке на **купоны продления кредита (+2 дня)** за 500 очков!"
            )
        else:
            needed = next_rank["min_points"]
            prog = min(1.0, points / needed) if needed != 0 else 1.0
            left_pts = max(0, needed - points)
            st.progress(prog, text=f"{current_rank['icon']} {current_rank['name']}  ➔  {next_rank['icon']} {next_rank['name']}  ({points} / {needed} очков)")
            st.info(
                f"🎯 До звания **«{next_rank['icon']} {next_rank['name']}»** осталось набрать **{left_pts} очков** в рулетке.\n\n"
                f"🎁 **Бонус следующего звания:** {next_rank['desc']}"
            )

    st.divider()
    st.subheader("🏅 Нажмите на звание, чтобы узнать все бонусы")

    if "selected_rank_info" not in st.session_state:
        st.session_state.selected_rank_info = current_rank["level"]

    cols_ranks = st.columns(len(RANKS_CONFIG))
    for idx, r in enumerate(RANKS_CONFIG):
        with cols_ranks[idx]:
            is_cur = (r["level"] == current_rank["level"])
            b_type = "primary" if st.session_state.selected_rank_info == r["level"] else "secondary"
            lbl = f"{r['icon']} {r['name']}" + (" (Вы)" if is_cur else "")
            if st.button(lbl, key=f"rank_btn_{r['level']}", type=b_type, use_container_width=True):
                st.session_state.selected_rank_info = r["level"]
                st.rerun()

    chosen = RANKS_CONFIG[st.session_state.selected_rank_info]

    col_title, col_prev_svg = st.columns([4, 1])
    with col_title:
        st.markdown(f"### {chosen['icon']} Звание: {chosen['name']}")
        st.caption(chosen["desc"])
    with col_prev_svg:
        st.markdown(render_rank_svg(chosen["level"], 0), unsafe_allow_html=True)

    ic1, ic2, ic3 = st.columns(3)
    ic1.metric("⭐ Нужно очков", f"{chosen['min_points']} шт.")
    ic2.metric("📉 Влияние на ставку", f"{chosen['rate_mod']:+.2f}% / день")
    ic3.metric("〰️ Билеты Lines", "Открыты" if chosen["allow_lines"] else "Закрыты")

    st.divider()
    st.subheader("📋 Ваши кредиты")

    if loans:
        active_cnt = sum(1 for l in loans if l.get("status", "active") != "closed")
        st.write(f"Всего кредитов: **{len(loans)}** (активных: **{active_cnt}**)")

        for loan in loans:
            l_name = loan.get("name_kredite", loan.get("name kredite", "Кредит"))
            amt = float(loan.get("amount", 0))
            rep = float(loan.get("repayment", 0))
            stats = loan.get("stats", "")

            with st.expander(f"📌 {l_name} — {amt:,.2f} ₽".replace(",", " ")):
                st.write(f"**Сумма:** {amt:,.2f} ₽".replace(",", " "))
                st.write(f"**К возврату:** {rep:,.2f} ₽".replace(",", " "))
                st.caption(f"Срок до: {loan.get('date_end', 'не указано')}")
                if stats == "+":
                    st.success("Кредит погашен вовремя")
                elif stats == "-":
                    st.error("Есть просрочка")
                else:
                    st.info("Кредит активен")
    else:
        st.info("У вас пока нет кредитов.")

    st.divider()
    if st.button("💳 Оформить новый кредит", type="primary", use_container_width=True):
        st.switch_page("kredits.py")

st.divider()
st.caption("⚡ Быстрый переход по разделам банка")
n1, n2, n3, n4 = st.columns(4)
if n1.button("🏠 Главная", key="dock_home", use_container_width=True):
    st.rerun()
if n2.button("💳 Кредиты", key="dock_kredits", use_container_width=True):
    st.switch_page("kredits.py")
if n3.button("🎯 Рулетка", key="dock_roulette", use_container_width=True):
    st.switch_page("roulette.py")
if n4.button("〰️ Lines", key="dock_lines", use_container_width=True):
    st.switch_page("lines.py")

st.divider()
if st.button("🚪 Выйти из аккаунта", use_container_width=True):
    st.session_state.nickname = ""
    st.session_state.b = 1000.0
    st.session_state.n = 60000.0
    st.session_state.credit_taken = 0.0
    st.rerun()
