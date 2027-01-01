import shelve

DB_FILE = "server_bank_db"

RANKS_CONFIG = [
    {
        "level": 0,
        "name": "Гость",
        "icon": "👤",
        "min_points": 0,
        "rate_mod": 0.50,
        "allow_lines": False,
        "desc": "Повышенная ставка (+0.50%/день), билеты Lines недоступны."
    },
    {
        "level": 1,
        "name": "Новичок",
        "icon": "🥉",
        "min_points": 100,
        "rate_mod": 0.25,
        "allow_lines": True,
        "desc": "Повышенная ставка (+0.25%/день), открыт доступ к билетам Lines."
    },
    {
        "level": 2,
        "name": "Проверенный",
        "icon": "🥈",
        "min_points": 250,
        "rate_mod": 0.00,
        "allow_lines": True,
        "desc": "Стандартная базовая ставка без наценок."
    },
    {
        "level": 3,
        "name": "Надежный",
        "icon": "🥇",
        "min_points": 500,
        "rate_mod": -0.05,
        "allow_lines": True,
        "desc": "Пониженная ставка (−0.05%/день) на все кредиты."
    },
    {
        "level": 4,
        "name": "VIP",
        "icon": "👑",
        "min_points": 1000,
        "rate_mod": -0.10,
        "allow_lines": True,
        "desc": "Максимальная привилегия: −0.10%/день, бесконечный Престиж и право оспорить бан."
    }
]

def ensure_user_fields(user: dict) -> dict:
    if not isinstance(user, dict):
        user = {}

    user.setdefault("password", "")
    user.setdefault("balance", 1000.0)
    user.setdefault("credit_limit", 60000.0)
    user.setdefault("loans", list())

    if "lines_tickets" not in user:
        old_ticket = user.get("lines_ticket")
        user["lines_tickets"] = [old_ticket] if old_ticket else list()

    user.setdefault("rank_points", 0)
    user.setdefault("manual_rank", None)
    user.setdefault("roulette_tokens", 1)
    user.setdefault("next_loan_penalty", 0.0)
    user.setdefault("roulette_session", None)
    user.setdefault("extend_coupons", 0)
    user.setdefault("last_celebrated_rank", None)

    user.setdefault("is_banned", False)
    user.setdefault("ban_reason", "")
    user.setdefault("ban_appeal", False)
    user.setdefault("ban_appeal_text", "")

    return user

def get_user_rank(user: dict) -> dict:
    ensure_user_fields(user)
    points = int(user.get("rank_points", 0))
    manual_lvl = user.get("manual_rank", None)

    if manual_lvl is not None:
        final_lvl = int(manual_lvl)
        is_manual = True
    else:
        final_lvl = 0
        for r in RANKS_CONFIG:
            if points >= r["min_points"]:
                final_lvl = r["level"]
        is_manual = False

    base_rank = RANKS_CONFIG[min(max(0, final_lvl), 4)].copy()
    base_rank["is_manual"] = is_manual

    if final_lvl == 4:
        prestige_lvl = max(0, (points - 1000) // 1000)
        base_rank["prestige"] = prestige_lvl
        if prestige_lvl != 0:
            base_rank["name"] = f"VIP • Престиж {prestige_lvl}"
            base_rank["icon"] = "💎"
    else:
        base_rank["prestige"] = 0

    return base_rank

def get_next_rank(user: dict):
    current = get_user_rank(user)
    if current["level"] == 4:
        next_prestige = current.get("prestige", 0) + 1
        target_pts = 1000 + (next_prestige * 1000)
        return {
            "level": 4,
            "name": f"VIP • Престиж {next_prestige}",
            "icon": "💎",
            "min_points": target_pts,
            "rate_mod": -0.10,
            "allow_lines": True,
            "desc": "Новый уровень бесконечного престижа и запас очков на продление кредитов!",
            "is_prestige_step": True
        }

    next_level = current["level"] + 1
    if next_level in range(0, len(RANKS_CONFIG)):
        return RANKS_CONFIG[next_level]
    return None
