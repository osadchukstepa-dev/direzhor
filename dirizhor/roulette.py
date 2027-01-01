import streamlit as st
import shelve
import random
import time
from ranks import DB_FILE, RANKS_CONFIG, ensure_user_fields, get_user_rank, get_next_rank

EXTEND_COST = 500
st.title("🎯 Испытание: Банковская рулетка")

username = st.session_state.get("nickname", "").strip()
if not username:
    st.warning("Сначала войдите или зарегистрируйтесь во вкладке «Аккаунт».")
    st.stop()

def apply_penalty(user: dict) -> str:
    penalties = ["points_loss", "rate_penalty"]
    if any(not t.get("used", False) for t in user.get("lines_tickets", list())):
        penalties.append("burn_ticket")

    chosen = random.choice(penalties)
    if chosen == "burn_ticket":
        for t in user["lines_tickets"]:
            if not t.get("used", False):
                t["used"] = True
                return f"🔥 **Налоговая проверка!** Сгорел ваш билет Lines (−{float(t.get('value', 0)):.2f}%)."
    if chosen == "rate_penalty":
        user["next_loan_penalty"] = round(float(user.get("next_loan_penalty", 0.0)) + 0.20, 2)
        return "📈 **Штрафной тариф!** На следующий кредит добавлено **+0.20%** в день."

    pts = int(user.get("rank_points", 0))
    lost = min(pts, 30)
    user["rank_points"] = pts - lost
    if lost != 0:
        return f"📉 **Потеря репутации!** Списано **−{lost} очков**."
    user["next_loan_penalty"] = round(float(user.get("next_loan_penalty", 0.0)) + 0.15, 2)
    return "📈 **Штраф новичка!** Добавлено **+0.15%** на следующий займ."

def play_spin_animation(is_penalty: bool):
    box = st.empty()
    icons = ["🔄", "⚙️", "🎲", "⚡", "🎯", "💫"]
    phrases = ["Раскручиваем барабан...", "Щелчки слотов...", "Замедление...", "Момент истины..."]
    for tick in range(12):
        wheel = [f"**({icons[tick % 6]})**" if i == tick % 6 else "⚪" for i in range(6)]
        box.info(f"### {'  '.join(wheel)}\n\n*{phrases[min(3, tick // 3)]}*")
        time.sleep(0.06 + tick * 0.018)
    if is_penalty:
        box.error("### 💥 **БАХ! ШТРАФНОЙ ПАТРОН!** 💥")
    else:
        box.success("### 🍀 **ЩЁЛК! СЕЙВ!** 🍀")
    time.sleep(1.0)
    box.empty()

db = shelve.open(DB_FILE, writeback=True)
try:
    if username not in db:
        db[username] = ensure_user_fields({})
    user = ensure_user_fields(db[username])
    db[username] = user
    db.sync()

    cur_rank = get_user_rank(user)
    nxt_rank = get_next_rank(user)
    points = int(user.get("rank_points", 0))
    tokens = int(user.get("roulette_tokens", 0))
    coupons = int(user.get("extend_coupons", 0))
    session = user.get("roulette_session")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🏅 Ранг", f"{cur_rank['icon']} {cur_rank['name']}")
    c2.metric("⭐ Очки", f"{points} шт.")
    c3.metric("🎟️ Жетоны", f"{tokens} шт.")
    c4.metric("⏳ Продления", f"{coupons} шт.")

    if nxt_rank:
        base_m = nxt_rank["min_points"] - 1000 if nxt_rank.get("is_prestige_step") else 0
        span = max(1, nxt_rank["min_points"] - base_m)
        prog = max(0.0, min(1.0, (points - base_m) / span))
        st.progress(prog, text=f"До «{nxt_rank['icon']} {nxt_rank['name']}»: {points} / {nxt_rank['min_points']} очков")

    if int(cur_rank["level"]) == 4:
        st.divider()
        st.subheader("💎 VIP-обменник: Продление кредита")
        min_keep = 0 if cur_rank.get("is_manual", False) else 1000
        spendable = max(0, points - min_keep)
        st.write(f"Свободных очков сверх {min_keep}: **{spendable}** | Цена продления (+2 дня): **{EXTEND_COST} очков**")
        if spendable in range(EXTEND_COST, 9999999):
            if st.button(f"⏳ Купить купон продления за {EXTEND_COST} очков", type="primary"):
                user["rank_points"] = points - EXTEND_COST
                user["extend_coupons"] = coupons + 1
                db[username] = user
                db.sync()
                st.success("✅ Купон продления (+2 дня) куплен!")
                st.rerun()
        else:
            st.info(f"Накопите еще **{EXTEND_COST - spendable} очков** для обмена (без потери VIP).")

    st.divider()
    if session is None:
        if st.session_state.get("last_roulette_msg"):
            m_type, m_txt = st.session_state.pop("last_roulette_msg")
            if m_type == "error":
                st.error(m_txt)
            else:
                st.success(m_txt)

        if tokens in range(-100, 1):
            st.warning("Жетоны закончились. Закройте кредит вовремя, чтобы получить новый жетон!")
        else:
            bullets = st.radio(
                "Уровень риска (штрафы в барабане из 6 слотов):",
                options=[1, 2, 3],
                format_func=lambda x: {1: "🟢 1 штраф (+25 очк.)", 2: "🟡 2 штрафа (+50 очк.)", 3: "🔴 3 штрафа (+100 очк.)"}[x]
            )
            if st.button("🔫 Зарядить барабан (1 жетон)", type="primary", use_container_width=True):
                chamber = [True] * bullets + [False] * (6 - bullets)
                random.shuffle(chamber)
                user["roulette_tokens"] = tokens - 1
                user["roulette_session"] = {"chamber": chamber, "step": 0, "pot": 0, "reward": {1: 25, 2: 50, 3: 100}[bullets], "bullets": bullets}
                db[username] = user
                db.sync()
                st.rerun()
    else:
        chamber, step, pot, rew, bullets = session["chamber"], session["step"], session["pot"], session["reward"], session["bullets"]
        st.subheader(f"🔫 Выстрел #{step + 1} из 6 | В банке: {pot} очков")
        slots = ["🟩 Сейв" if i in range(0, step) else ("🎯 Выстрел" if i == step else "⬛ ???") for i in range(6)]
        st.write(" | ".join(slots))

        b1, b2 = st.columns(2)
        if b1.button("💥 Крутануть и выстрелить!", type="primary", use_container_width=True):
            is_pen = chamber[step]
            play_spin_animation(is_pen)
            if is_pen:
                p_txt = apply_penalty(user)
                user["roulette_session"] = None
                db[username] = user
                db.sync()
                st.session_state.last_roulette_msg = ("error", f"💥 **БАХ!** Сгорели **{pot} очков**.\n\n{p_txt}")
                st.rerun()
            else:
                new_pot, new_step = pot + rew, step + 1
                if chamber[new_step:].count(False) == 0:
                    user["rank_points"] = points + new_pot
                    user["roulette_session"] = None
                    db[username] = user
                    db.sync()
                    st.session_state.last_roulette_msg = ("success", f"🏆 **Победа!** Забрано **+{new_pot} очков**!")
                    st.rerun()
                else:
                    session["pot"], session["step"] = new_pot, new_step
                    user["roulette_session"] = session
                    db[username] = user
                    db.sync()
                    st.rerun()

        if b2.button(f"💰 Забрать {pot} очков", disabled=(pot == 0), use_container_width=True):
            user["rank_points"] = points + pot
            user["roulette_session"] = None
            db[username] = user
            db.sync()
            st.session_state.last_roulette_msg = ("success", f"✅ Забрано **+{pot} очков** в копилку!")
            st.rerun()

    st.divider()
    for r in RANKS_CONFIG:
        mark = "👉 **(ВЫ)** " if r["level"] == cur_rank["level"] else ""
        st.write(f"{mark}{r['icon']} **{r['name']}** ({r['min_points']} очк.) — {r['desc']}")
finally:
    db.close()
