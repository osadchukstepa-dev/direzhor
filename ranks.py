import os
import json
import base64
import shelve
import requests
import streamlit as st

DB_FILE = "server_bank_db"
JSON_DB_FILE = "bank_storage.json"
GH_REPO_PATH = "osadchukstepa-dev/direzhor/contents/bank_storage.json"
GH_BRANCH = "main"

RANKS_CONFIG = [
    {"level": 0, "name": "Гость", "icon": "👤", "min_points": 0, "rate_mod": 0.50, "allow_lines": False, "desc": "Повышенная ставка (+0.50%/день), билеты Lines недоступны."},
    {"level": 1, "name": "Новичок", "icon": "🥉", "min_points": 100, "rate_mod": 0.25, "allow_lines": True, "desc": "Повышенная ставка (+0.25%/день), открыт доступ к билетам Lines."},
    {"level": 2, "name": "Проверенный", "icon": "🥈", "min_points": 250, "rate_mod": 0.00, "allow_lines": True, "desc": "Стандартная базовая ставка + выбор из 2 тем оформления."},
    {"level": 3, "name": "Надежный", "icon": "🥇", "min_points": 500, "rate_mod": -0.05, "allow_lines": True, "desc": "Пониженная ставка (−0.05%/день) + выбор из 3 тем оформления."},
    {"level": 4, "name": "VIP", "icon": "👑", "min_points": 1000, "rate_mod": -0.10, "allow_lines": True, "desc": "Максимальная привилегия: −0.10%/день, Престиж, апелляция бана и все 4 темы оформления."}
]

THEMES_CONFIG = {
    "cosmic": {"name": "🌌 Неоновый космос (Базовая)", "min_level": 0, "css": ".stApp { background: radial-gradient(circle at 10% 10%, rgba(120, 80, 255, 0.35), transparent 30%), linear-gradient(135deg, #090914, #111329, #0b1022); background-attachment: fixed; } div[data-testid='stMetric'] { background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.12); border-radius: 20px; padding: 18px; }"},
    "emerald": {"name": "🌲 Изумрудный банк (от Проверенного)", "min_level": 2, "css": ".stApp { background: radial-gradient(circle at 15% 15%, rgba(16, 185, 129, 0.30), transparent 35%), linear-gradient(135deg, #04130d, #0a241b, #061812); background-attachment: fixed; } div[data-testid='stMetric'] { background: rgba(16, 185, 129, 0.09); border: 1px solid rgba(52, 211, 153, 0.25); border-radius: 20px; padding: 18px; }"},
    "crimson": {"name": "🌅 Закатный киберпанк (от Надежного)", "min_level": 3, "css": ".stApp { background: radial-gradient(circle at 15% 10%, rgba(244, 63, 94, 0.32), transparent 35%), linear-gradient(135deg, #16070d, #290d19, #180912); background-attachment: fixed; } div[data-testid='stMetric'] { background: rgba(244, 63, 94, 0.09); border: 1px solid rgba(251, 113, 133, 0.28); border-radius: 20px; padding: 18px; }"},
    "gold_vip": {"name": "👑 Золото Эльбруса (Эксклюзив VIP)", "min_level": 4, "css": ".stApp { background: radial-gradient(circle at 20% 15%, rgba(234, 179, 8, 0.28), transparent 35%), linear-gradient(135deg, #0d0b07, #1c170d, #120f08); background-attachment: fixed; } div[data-testid='stMetric'] { background: rgba(234, 179, 8, 0.10); border: 1px solid rgba(250, 204, 21, 0.40); border-radius: 20px; padding: 18px; }"}
}

def _get_gh_token():
    try:
        if "GITHUB_TOKEN" in st.secrets:
            return str(st.secrets["GITHUB_TOKEN"]).strip()
    except Exception:
        pass
    return os.environ.get("GITHUB_TOKEN", "").strip()

def _gh_url():
    return "https://" + ".".join(["api", "github", "com"]) + f"/repos/{GH_REPO_PATH}"

def _gh_pull():
    token = _get_gh_token()
    if not token:
        return None
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    try:
        resp = requests.get(f"{_gh_url()}?ref={GH_BRANCH}", headers=headers, timeout=6)
        if resp.status_code == 200:
            payload = resp.json()
            st.session_state["_gh_sha"] = payload.get("sha")
            return json.loads(base64.b64decode(payload["content"]).decode("utf-8"))
    except Exception:
        pass
    return None

def _gh_push(data_dict: dict):
    token = _get_gh_token()
    if not token:
        return
    url = _gh_url()
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    sha = st.session_state.get("_gh_sha")
    if not sha:
        r_get = requests.get(f"{url}?ref={GH_BRANCH}", headers=headers, timeout=5)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
    b64 = base64.b64encode(json.dumps(data_dict, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
    body = {"message": "Auto-save bank db", "content": b64, "branch": GH_BRANCH}
    if sha:
        body["sha"] = sha
    try:
        r_put = requests.put(url, headers=headers, json=body, timeout=8)
        if r_put.status_code == 409:
            r_get = requests.get(f"{url}?ref={GH_BRANCH}", headers=headers, timeout=5)
            if r_get.status_code == 200:
                body["sha"] = r_get.json().get("sha")
                r_put = requests.put(url, headers=headers, json=body, timeout=8)
        if r_put.status_code in (200, 201):
            st.session_state["_gh_sha"] = r_put.json().get("content", {}).get("sha")
    except Exception:
        pass

class GitHubPersistentDB(dict):
    def __init__(self):
        super().__init__()
        if not st.session_state.get("_gh_synced_once", False):
            gh_data = _gh_pull()
            if isinstance(gh_data, dict):
                self.update(gh_data)
                st.session_state["_gh_synced_once"] = True
                self._save_local()
                return
        if os.path.exists(JSON_DB_FILE):
            try:
                with open(JSON_DB_FILE, "r", encoding="utf-8") as f:
                    self.update(json.load(f))
            except Exception:
                pass
        if len(self) == 0:
            try:
                with shelve.open(DB_FILE) as old_db:
                    for k in old_db.keys():
                        self[str(k)] = old_db[k]
                if len(self) != 0:
                    self.sync()
            except Exception:
                pass

    def _save_local(self):
        tmp = JSON_DB_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(self), f, ensure_ascii=False, indent=2)
        os.replace(tmp, JSON_DB_FILE)

    def sync(self):
        self._save_local()
        _gh_push(dict(self))

    def close(self):
        self.sync()

def open_safe_db():
    return GitHubPersistentDB()

def ensure_user_fields(user: dict) -> dict:
    if not isinstance(user, dict):
        user = {}
    defaults = {"password": "", "balance": 1000.0, "credit_limit": 60000.0, "loans": list(), "rank_points": 0, "manual_rank": None, "roulette_tokens": 1, "next_loan_penalty": 0.0, "roulette_session": None, "extend_coupons": 0, "last_celebrated_rank": None, "theme": "cosmic", "is_banned": False, "ban_reason": "", "ban_appeal": False, "ban_appeal_text": ""}
    for k, v in defaults.items():
        user.setdefault(k, v)
    if "lines_tickets" not in user:
        old_t = user.get("lines_ticket")
        user["lines_tickets"] = [old_t] if old_t else list()
    return user

def get_user_rank(user: dict) -> dict:
    ensure_user_fields(user)
    points, manual_lvl = int(user.get("rank_points", 0)), user.get("manual_rank", None)
    final_lvl = int(manual_lvl) if manual_lvl is not None else max([0] + [r["level"] for r in RANKS_CONFIG if points >= r["min_points"]])
    base = RANKS_CONFIG[min(max(0, final_lvl), 4)].copy()
    base["is_manual"] = (manual_lvl is not None)
    base["prestige"] = max(0, (points - 1000) // 1000) if final_lvl == 4 else 0
    if base["prestige"] != 0:
        base["name"], base["icon"] = f"VIP • Престиж {base['prestige']}", "💎"
    return base

def get_next_rank(user: dict):
    cur = get_user_rank(user)
    if cur["level"] == 4:
        nxt_p = cur.get("prestige", 0) + 1
        return {"level": 4, "name": f"VIP • Престиж {nxt_p}", "icon": "💎", "min_points": 1000 + nxt_p * 1000, "rate_mod": -0.10, "allow_lines": True, "desc": "Новый уровень бесконечного престижа!", "is_prestige_step": True}
    nxt_lvl = cur["level"] + 1
    return RANKS_CONFIG[nxt_lvl] if nxt_lvl in range(0, len(RANKS_CONFIG)) else None

def render_rank_svg(level: int, prestige: int = 0) -> str:
    lvl = min(max(0, int(level)), 4)
    icons = ["👤", "🥉", "🥈", "🥇", "💎" if int(prestige) != 0 else "👑"]
    colors = ["#94a3b8", "#f59e0b", "#38bdf8", "#10b981", "#38bdf8" if int(prestige) != 0 else "#facc15"]
    c, ic = colors[lvl], icons[lvl]
    return f"<style>@keyframes spinR{{100%{{transform:rotate(360deg)}}}}@keyframes pulseB{{0%,100%{{transform:scale(1)}}50%{{transform:scale(1.08)}}}}.r-orb{{width:78px;height:78px;border-radius:50%;border:3px dashed {c};display:flex;align-items:center;justify-content:center;margin:0 auto;animation:spinR 12s linear infinite;box-shadow:0 0 18px {c}55}}.r-in{{font-size:34px;animation:spinR 12s linear infinite reverse,pulseB 2.4s ease-in-out infinite}}</style><div class='r-orb'><div class='r-in'>{ic}</div></div>"
