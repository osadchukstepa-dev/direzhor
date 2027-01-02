import streamlit as st
from ranks import open_safe_db, ensure_user_fields

if "nickname" not in st.session_state:
    st.session_state.nickname = ""
if "b" not in st.session_state:
    st.session_state.b = 1000
if "n" not in st.session_state:
    st.session_state.n = 60000
if "credit_taken" not in st.session_state:
    st.session_state.credit_taken = 0

if st.session_state.nickname:
    st.success(f"Вы вошли как: **{st.session_state.nickname}**")
    if st.button("Выйти"):
        st.session_state.nickname = ""
        st.session_state.b = 1000
        st.session_state.n = 60000
        st.session_state.credit_taken = 0
        st.rerun()
    st.stop()

st.title("📝 Вход или регистрация")

nickname = st.text_input("Введите имя пользователя").strip()
password = st.text_input("Введите пароль", type="password")

if st.button("Войти / Создать аккаунт", type="primary"):
    if not nickname:
        st.error("Введите имя пользователя!")
        st.stop()
    if not password:
        st.error("Введите пароль!")
        st.stop()

    db = open_safe_db()

    if nickname not in db:
        new_user = ensure_user_fields({
            "password": password,
            "balance": 1000.0,
            "credit_limit": 60000.0,
            "loans": list(),
            "lines_tickets": list()
        })
        db[nickname] = new_user
        db.sync()

        st.session_state.nickname = nickname
        st.session_state.b = 1000.0
        st.session_state.n = 60000.0
        st.session_state.credit_taken = 0

        st.success("Аккаунт создан! Баланс: 1000 ₽ (+1 жетон для испытания в рулетке)")
        st.rerun()
    else:
        user_data = db[nickname]
        if str(user_data.get("password", "")) != password:
            st.error("Неверный пароль!")
            st.stop()

        user_data = ensure_user_fields(user_data)
        db[nickname] = user_data
        db.sync()

        balance = float(user_data.get("balance", 1000.0))
        credit_limit = float(user_data.get("credit_limit", 60000.0))
        loans = user_data.get("loans", list())
        credit_taken = sum(float(loan.get("amount", 0)) for loan in loans)

        st.session_state.nickname = nickname
        st.session_state.b = balance
        st.session_state.n = credit_limit
        st.session_state.credit_taken = credit_taken

        st.success("Успешный вход!")
        st.rerun()
