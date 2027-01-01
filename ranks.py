import os
import json
import base64
import shelve
import requests
import streamlit as st

DB_FILE = "server_bank_db"
JSON_DB_FILE = "bank_storage.json"

GH_OWNER = "osadchukstepa-dev"
GH_REPO = "direzhor"
GH_PATH = "bank_storage.json"
GH_BRANCH = "main"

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

def _get_gh_token():
    try:
        if "GITHUB_TOKEN" in st.secrets:
            return str(st.secrets["GITHUB_TOKEN"]).strip()
    except Exception:
        pass
    return os.environ.get("GITHUB_TOKEN", "").strip()

def _gh_pull():
    token = _get_gh_token()
    if not token:
        return None
    url = f"https://github.com{GH_OWNER}/{GH_REPO}/contents/{GH_PATH}?ref={GH_BRANCH}"
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    try:
        resp = requests.get(url, headers=headers, timeout=6)
        if resp.status_code == 200:
            payload = resp.json()
            st.session_state["_gh_sha"] = payload.get("sha")
            raw_content = base64.b64decode(payload["content"]).decode("utf-8")
            return json.loads(raw_content)
    except Exception:
        pass
    return None

def _gh_push(data_dict: dict):
    token = _get_gh_token()
    if not token:
        return
    url = f"https://github.com{GH_OWNER}/{GH_REPO}/contents/{GH_PATH}"
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}

    sha = st.session_state.get("_gh_sha")
    if not sha:
        try:
            r_get = requests.get(f"{url}?ref={GH_BRANCH}", headers=headers, timeout=5)
            if r_get.status_code == 200:
                sha = r_get.json().get("sha")
        except Exception:
            pass

    json_str = json.dumps(data_dict, ensure_ascii=False, indent=2)
    b64_content = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")

    body = {
        "message": "Auto-save bank database",
        "content": b64_content,
        "branch": GH_BRANCH
    }
    if sha:
        body["sha"] = sha

    try:
        r_put = requests.put(url, headers=headers, json=body, timeout=8)
        if r_put.status_code in (200, 201):
            new_sha = r_put.json().get("content", {}).get("sha")
            if new_sha:
                st.session_state["_gh_sha"] = new_sha
    except Exception:
        pass

class GitHubPersistentDB(dict):
    def __init__(self):
        super().__init__()
        self._load()

    def _load(self):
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
                    data = json.load(f)
                    if isinstance(data, dict):
                        self.update(data)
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
        tmp_file = JSON_DB_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(dict(self), f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, JSON_DB_FILE)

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
