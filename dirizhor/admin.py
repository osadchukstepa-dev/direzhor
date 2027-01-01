import streamlit as st
import shelve
from datetime import date
from ranks import RANKS_CONFIG, ensure_user_fields, get_user_rank

DB_FILE = "server_bank_db"
CREDIT_REWARD = 500.0

st.title("🛡️ Админ-панель")

if not st.session_state.get("is_admin", False):
    st.error("⛔ Доступ запрещён.")
    st.stop()

def money(value):
    return f"{float(value):,.2f} ₽".replace(",", " ")

db = shelve.open(DB_FILE, writeback=True)

try:
    all_users = list()
    for key in db.keys():
        if key in ["bank_balance", "admin", "__admin__"]:
            continue
        try:
            if isinstance(db[key], dict):
                all_users.append(str(key))
        except Exception:
            pass

    all_users = sorted(set(all_users))

    # =========================================================
    # ВХОДЯЩИЕ АПЕЛЛЯЦИИ НА РАЗБАН ОТ VIP
    # =========================================================
    appeals = list()
    for uname in all_users:
        u_obj = ensure_user_fields(db[uname])
        if u_obj.get("is_banned", False) and u_obj.get("ban_appeal", False):
            appeals.append((uname, u_obj))

    if appeals:
        st.subheader(f"📩 Запросы на разбан от VIP ({len(appeals)})")
        for app_user, app_data in appeals:
            with st.container(border=True):
                st.error(f"👑 Пользователь **{app_user}** оспаривает бан!")
                st.write(f"**Причина бана:** {app_data.get('ban_reason', '—')}")
                st.info(f"**Сообщение от {app_user}:** {app_data.get('ban_appeal_text', '')}")

                ac1, ac2 = st.columns(2)
                if ac1.button(f"✅ Разбанить {app_user}", key=f"unban_app_{app_user}", type="primary", use_container_width=True):
                    app_data["is_banned"] = False
                    app_data["ban_reason"] = ""
                    app_data["ban_appeal"] = False
                    app_data["ban_appeal_text"] = ""
                    db[app_user] = app_data
                    db.sync()
                    st.success(f"Пользователь {app_user} разблокирован!")
                    st.rerun()

                if ac2.button(f"❌ Отклонить апелляцию", key=f"rej_app_{app_user}", use_container_width=True):
                    app_data["ban_appeal"] = False
                    db[app_user] = app_data
                    db.sync()
                    st.warning("Апелляция отклонена, бан оставлен в силе.")
                    st.rerun()
        st.divider()

    # =========================================================
    # ОБЩАЯ СТАТИСТИКА
    # =========================================================
    total_active = 0
    total_closed = 0
    for username in all_users:
        user = ensure_user_fields(db[username])
        for loan in user.get("loans", list()):
            if loan.get("status") == "closed":
                total_closed += 1
            else:
                total_active += 1

    c1, c2, c3 = st.columns(3)
    c1.metric("👥 Пользователей", len(all_users))
    c2.metric("💳 Активных кредитов", total_active)
    c3.metric("✅ Закрытых кредитов", total_closed)

    st.divider()

    if not all_users:
        st.warning("Пользователей пока нет в базе.")
        st.stop()

    selected_user = st.selectbox("Выберите пользователя для управления", all_users, key="admin_selected_user")
    user = ensure_user_fields(db[selected_user])
    db[selected_user] = user
    db.sync()

    balance = float(user.get("balance", 1000.0))
    loans = user.get("loans", list())
    active_loans = [l for l in loans if l.get("status", "active") != "closed"]
    closed_loans = [l for l in loans if l.get("status") == "closed"]
    credit_taken = sum(float(l.get("amount", 0)) for l in active_loans)

    st.subheader(f"👤 Профиль: {selected_user}")
    u1, u2, u3 = st.columns(3)
    u1.metric("💰 Баланс", money(balance))
    u2.metric("💳 Активных кредитов", len(active_loans))
    u3.metric("📊 Сумма кредитов", money(credit_taken))

    # =========================================================
    # УПРАВЛЕНИЕ ЛЮБЫМ ЗВАНИЕМ И ЖЕТОНАМИ
    # =========================================================
    st.divider()
    st.subheader("🏅 Управление званием и жетонами")

    u_rank = get_user_rank(user)
    r1, r2, r3 = st.columns(3)
    r1.metric("Текущее звание", f"{u_rank['icon']} {u_rank['name']}")
    r2.metric("Очки репутации", int(user.get("rank_points", 0)))
    r3.metric("Жетоны рулетки", int(user.get("roulette_tokens", 0)))

    rank_labels = [f"{r['icon']} {r['name']} (уровень {r['level']})" for r in RANKS_CONFIG]
    chosen_idx = st.selectbox("Выбрать звание для выдачи:", range(len(RANKS_CONFIG)), format_func=lambda i: rank_labels[i], key=f"sel_rank_{selected_user}")

    rc1, rc2, rc3 = st.columns(3)
    if rc1.button("✅ Выдать выбранное звание", key=f"set_rank_{selected_user}", type="primary", use_container_width=True):
        user["manual_rank"] = int(chosen_idx)
        user["manual_vip"] = (int(chosen_idx) == 4)
        db[selected_user] = user
        db.sync()
        st.success(f"Пользователю {selected_user} выдано звание: {rank_labels[chosen_idx]}!")
        st.rerun()

    if rc2.button("🔄 Сбросить ручное звание", key=f"rst_rank_{selected_user}", use_container_width=True):
        user["manual_rank"] = None
        user["manual_vip"] = False
        db[selected_user] = user
        db.sync()
        st.info("Ручное звание сброшено — теперь считается по очкам.")
        st.rerun()

    if rc3.button("🎟️ Выдать +1 жетон рулетки", key=f"give_tok_{selected_user}", use_container_width=True):
        user["roulette_tokens"] = int(user.get("roulette_tokens", 0)) + 1
        db[selected_user] = user
        db.sync()
        st.success("Начислен +1 жетон!")
        st.rerun()

    # =========================================================
    # БЛОКИРОВКА (БАН) ПОЛЬЗОВАТЕЛЯ
    # =========================================================
    st.divider()
    st.subheader("⛔ Блокировка аккаунта (Бан)")

    if user.get("is_banned", False):
        st.error(f"Аккаунт **{selected_user}** сейчас ЗАБАНЕН. Причина: {user.get('ban_reason', '—')}")
        if st.button("🔓 Разбанить пользователя", key=f"unban_btn_{selected_user}", type="primary"):
            user["is_banned"] = False
            user["ban_reason"] = ""
            user["ban_appeal"] = False
            user["ban_appeal_text"] = ""
            db[selected_user] = user
            db.sync()
            st.success("Пользователь разблокирован!")
            st.rerun()
    else:
        ban_reason_input = st.text_input("Причина бана", placeholder="Например: Просрочка возврата долга", key=f"ban_reason_{selected_user}")
        if st.button("🔨 Забанить пользователя", key=f"ban_btn_{selected_user}"):
            user["is_banned"] = True
            user["ban_reason"] = ban_reason_input.strip() or "Нарушение правил банка"
            user["ban_appeal"] = False
            db[selected_user] = user
            db.sync()
            st.error(f"Пользователь {selected_user} забанен!")
            st.rerun()

    # =========================================================
    # АКТИВНЫЕ КРЕДИТЫ
    # =========================================================
    st.divider()
    st.subheader("💳 Активные кредиты")

    if not active_loans:
        st.info("У пользователя нет активных кредитов.")
    else:
        for loan_index, loan in enumerate(active_loans):
            loan_name = loan.get("name_kredite", loan.get("name kredite", f"Кредит #{loan_index + 1}"))
            amount = float(loan.get("amount", 0))
            repayment = float(loan.get("repayment", 0))

            with st.expander(f"📌 {loan_name} — {money(amount)}"):
                st.write(f"**Сумма:** {money(amount)} | **К возврату:** {money(repayment)}")
                st.write(f"**Срок:** {loan.get('date_start', '—')} — {loan.get('date_end', '—')} | **Ставка:** {float(loan.get('daily_rate', 0)):.2f}%")

                if st.button("✅ Закрыть этот кредит", key=f"close_{selected_user}_{loan_index}", type="primary", use_container_width=True):
                    loan["status"] = "closed"
                    loan["stats"] = "+"
                    loan["closed_date"] = str(date.today())
                    loan["reward"] = CREDIT_REWARD

                    user["balance"] = float(user.get("balance", 1000.0)) + CREDIT_REWARD
                    user["roulette_tokens"] = int(user.get("roulette_tokens", 0)) + 1
                    db[selected_user] = user
                    db.sync()

                    st.success(f"✅ Кредит закрыт! Начислено +500 ₽ и +1 жетон рулетки.")
                    st.rerun()

    if closed_loans:
        st.divider()
        st.subheader("✅ Закрытые кредиты")
        for loan in closed_loans:
            with st.expander(f"✅ {loan.get('name_kredite', 'Кредит')} — {money(loan.get('amount', 0))}"):
                st.write(f"Закрыт: **{loan.get('closed_date', '—')}**")
                st.success(f"💰 Начислено: +{money(loan.get('reward', CREDIT_REWARD))}")

finally:
    try:
        db.close()
    except Exception:
        pass
