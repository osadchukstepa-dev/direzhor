import streamlit as st
from datetime import date, datetime, timedelta
import shelve
from ranks import ensure_user_fields, get_user_rank

DB_FILE = "server_bank_db"
user_name = st.session_state.get("nickname", "").strip()
st.title("💳 Кредиты")

if not user_name:
    st.warning("Сначала войдите или зарегистрируйтесь.")
    if st.button("Перейти к регистрации"):
        st.switch_page("project.py")
    st.stop()

def money(value):
    return f"{float(value):,.2f} ₽".replace(",", " ")

db = shelve.open(DB_FILE, writeback=True)

try:
    if user_name not in db:
        db[user_name] = ensure_user_fields({})
    user = ensure_user_fields(db[user_name])

    user_rank = get_user_rank(user)
    rank_rate_mod = float(user_rank["rate_mod"])
    allow_lines = bool(user_rank["allow_lines"])
    penalty_rate = float(user.get("next_loan_penalty", 0.0))
    extend_coupons = int(user.get("extend_coupons", 0))

    loans_list = user.get("loans", list())
    active_loans = [l for l in loans_list if l.get("status", "active") != "closed"]
    closed_loans = [l for l in loans_list if l.get("status") == "closed"]

    balance = float(user.get("balance", 1000.0))
    credit_limit = float(user.get("credit_limit", 60000.0))
    credit_taken = sum(float(l.get("amount", 0)) for l in active_loans)

    st.session_state.b = balance
    st.session_state.n = credit_limit
    st.session_state.credit_taken = credit_taken

    st.info(
        f"🏅 Звание: **{user_rank['icon']} {user_rank['name']}** "
        f"(ставка: **{rank_rate_mod:+.2f}%**/день) | "
        f"⏳ Купоны продления: **{extend_coupons} шт.**"
    )

    if penalty_rate != 0:
        st.warning(f"⚠️ Активен штраф из рулетки: **+{penalty_rate:.2f}%** на этот кредит.")

    st.subheader("📋 Ваши активные кредиты")

    if active_loans:
        for index, loan in enumerate(active_loans):
            loan_name = loan.get("name_kredite", loan.get("name kredite", "Кредит"))
            amount = float(loan.get("amount", 0))
            repayment = float(loan.get("repayment", 0))
            date_end_str = str(loan.get("date_end", ""))

            with st.expander(f"📌 {loan_name} — {money(amount)}"):
                st.write(f"Сумма: **{money(amount)}** | К возврату: **{money(repayment)}**")
                st.write(f"Оформлен: {loan.get('date_start', '—')} | Срок до: **{date_end_str}**")

                if extend_coupons != 0 and date_end_str:
                    if st.button(f"⏳ Продлить на +2 дня (1 купон из {extend_coupons})", key=f"ext_{index}", use_container_width=True):
                        try:
                            old_end = datetime.strptime(date_end_str, "%Y-%m-%d").date()
                            new_end = old_end + timedelta(days=2)
                            loan["date_end"] = str(new_end)
                            user["extend_coupons"] = extend_coupons - 1
                            db[user_name] = user
                            db.sync()
                            st.success(f"✅ Срок продлен до **{new_end}**!")
                            st.rerun()
                        except ValueError:
                            st.error("Ошибка формата даты.")

                st.warning("🔒 Закрыть кредит может только администратор.")
    else:
        st.info("У вас нет активных кредитов.")

    st.divider()
    bank_balance = float(user.get("bank_balance", 60000.0))
    st.metric("🏦 Доступно в банке", money(bank_balance))

    st.subheader("〰️ Lines")
    tickets = user.get("lines_tickets", list())
    avail_tickets = [(i, t) for i, t in enumerate(tickets) if not t.get("used", False)]

    sel_ticket_idx = None
    lines_discount = 0.0

    if not allow_lines:
        st.error("🔒 В статусе **«Гость»** билеты Lines заблокированы. Получите звание **«Новичок»** в рулетке!")
    elif avail_tickets:
        opts = ["Не использовать билет"] + [f"Билет #{n} — −{float(t.get('value', 0)):.2f}%" for n, (_, t) in enumerate(avail_tickets, 1)]
        sel = st.selectbox("Выберите билет Lines", opts)
        if sel != "Не использовать билет":
            sel_ticket_idx, sel_data = avail_tickets[opts.index(sel) - 1]
            lines_discount = float(sel_data.get("value", 0))
            st.success(f"Выбран билет: **−{lines_discount:.2f}%**")
    else:
        st.info("У вас нет неиспользованных билетов Lines.")

    st.subheader("➕ Оформить кредит")
    kredit = st.number_input("Сумма кредита", min_value=300, max_value=int(credit_limit), value=1000, step=100)
    date_start = st.date_input("Дата начала кредита", value=date.today())
    date_end = st.date_input("Дата окончания кредита", value=date.today())

    loan_days = (date_end - date_start).days
    if loan_days in range(-99999, 0):
        st.error("Дата окончания не может быть раньше даты начала.")
        st.stop()

    base_rate = 2.0 if loan_days in range(0, 15) else (0.2 if loan_days in range(15, 91) else 0.08)
    final_rate = max(0.01, base_rate + rank_rate_mod + penalty_rate - lines_discount)

    st.caption(f"Ставка: база {base_rate:.2f}% {rank_rate_mod:+.2f}% (звание) + {penalty_rate:.2f}% (штраф) − {lines_discount:.2f}% (Lines) = **{final_rate:.2f}%/день**")

    repayment = kredit + (kredit * (final_rate / 100) * loan_days)
    st.write(f"💰 К возврату: **{money(repayment)}**")

    st.subheader("📄 Договор")
    a1 = st.checkbox("Я ознакомился с условиями кредита.")
    a2 = st.checkbox("Я согласен с суммой кредита.")
    a3 = st.checkbox("Я согласен со сроком кредита.")
    a4 = st.checkbox("Я понимаю сумму, которую нужно вернуть.")
    a5 = st.checkbox("Я согласен с условиями договора.")

    if st.button("💳 Оформить кредит", type="primary", disabled=not (a1 and a2 and a3 and a4 and a5), use_container_width=True):
        cur_taken = sum(float(l.get("amount", 0)) for l in user.get("loans", list()) if l.get("status", "active") != "closed")
        if int(cur_taken + kredit) not in range(0, int(credit_limit) + 1):
            st.error("❌ Превышен кредитный лимит.")
            st.stop()

        if sel_ticket_idx is not None:
            if user["lines_tickets"][sel_ticket_idx].get("used", False):
                st.error("❌ Этот билет уже использован.")
                st.stop()

        cur_bank = float(user.get("bank_balance", 60000.0))
        if int(cur_bank) in range(-999999, int(kredit)):
            st.error("❌ В банке недостаточно средств.")
            st.stop()

        new_loan = {
            "name_kredite": f"Кредит #{len(user.get('loans', list())) + 1}",
            "amount": float(kredit),
            "date_start": str(date_start),
            "date_end": str(date_end),
            "daily_rate": float(final_rate),
            "base_rate": float(base_rate),
            "lines_discount": float(lines_discount),
            "repayment": float(repayment),
            "status": "active",
            "stats": "",
            "closed_date": None,
            "reward": 0.0,
        }
        user["loans"].append(new_loan)
        if sel_ticket_idx is not None:
            user["lines_tickets"][sel_ticket_idx]["used"] = True

        user["next_loan_penalty"] = 0.0
        user["bank_balance"] = cur_bank - kredit
        db[user_name] = user
        db.sync()

        st.success(f"✅ Кредит на {money(kredit)} оформлен!")
        st.rerun()

    if closed_loans:
        st.divider()
        st.subheader("✅ Закрытые кредиты")
        for loan in closed_loans:
            with st.expander(f"✅ {loan.get('name_kredite', 'Кредит')} — {money(loan.get('amount', 0))}"):
                st.write(f"Дата закрытия: **{loan.get('closed_date', '—')}**")
                st.success(f"💰 Начислено: **+{money(loan.get('reward', 500))}**")

finally:
    db.close()

