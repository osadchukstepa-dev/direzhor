import streamlit as st
import random
from ranks import open_safe_db, ensure_user_fields

TICKET_PRICE = 1000
TICKET_CHANCES = [
    (0.02, 50),
    (0.05, 35),
]

def format_money(value):
    return f"{float(value):,.2f} ₽".replace(",", " ")

def generate_ticket():
    values = [item[0] for item in TICKET_CHANCES]
    weights = [item[1] for item in TICKET_CHANCES]
    return random.choices(values, weights=weights, k=1)[0]

username = st.session_state.get("nickname", "").strip()
st.title("〰️ Lines")

if not username:
    st.warning("Сначала войдите или зарегистрируйтесь во вкладке «Аккаунт».")
    st.stop()

db = open_safe_db()

if username not in db:
    db[username] = ensure_user_fields({})
    db.sync()

user = ensure_user_fields(db[username])
balance = float(user.get("balance", 1000.0))
tickets = user.get("lines_tickets", list())

st.subheader(f"Привет, {username} 👋")

col1, col2 = st.columns(2)
with col1:
    st.metric("💰 Ваш баланс", format_money(balance))
with col2:
    unused_count = sum(1 for ticket in tickets if not ticket.get("used", False))
    st.metric("🎟️ Билетов", unused_count)

st.divider()
st.subheader("🎟️ Билеты Lines")
st.write("Каждый билет стоит **1000 ₽** и снижает ставку при оформлении кредита.")
st.info("🎲 Возможный бонус: **0.02%** (шанс 50%) или **0.05%** (шанс 35%)")

st.divider()
st.subheader("🛒 Купить билет")

if balance < TICKET_PRICE:
    st.error("❌ Недостаточно денег для покупки билета.")
else:
    if st.button("🎟️ Купить билет за 1000 ₽", type="primary", use_container_width=True):
        db = open_safe_db()
        user = ensure_user_fields(db[username])
        current_balance = float(user.get("balance", 1000.0))

        if current_balance < TICKET_PRICE:
            st.error("❌ Недостаточно средств.")
        else:
            ticket_value = generate_ticket()
            user["lines_tickets"].append({"value": ticket_value, "used": False})
            user["balance"] = current_balance - TICKET_PRICE
            db[username] = user
            db.sync()

            st.session_state.b = user["balance"]
            st.success(f"🎉 Билет куплен! Ваш бонус: **{ticket_value:.2f}%**")
            st.rerun()

st.divider()
st.subheader("🎟️ Мои билеты")

if not tickets:
    st.info("У вас пока нет билетов.")
else:
    unused_tickets = [(i, t) for i, t in enumerate(tickets) if not t.get("used", False)]
    used_tickets = [(i, t) for i, t in enumerate(tickets) if t.get("used", False)]

    if unused_tickets:
        st.write(f"**Активные билеты: {len(unused_tickets)}**")
        for number, (_, ticket) in enumerate(unused_tickets, start=1):
            value = float(ticket.get("value", 0))
            st.success(f"🎟️ Билет #{number} → **−{value:.2f}%**")
    else:
        st.info("У вас нет неиспользованных билетов.")

    if used_tickets:
        st.divider()
        st.write(f"Использованные билеты: **{len(used_tickets)}**")
        for _, ticket in used_tickets:
            st.caption(f"✓ Билет использован — бонус −{float(ticket.get('value', 0)):.2f}%")
