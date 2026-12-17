import asyncio
import json
import logging
import os
import random
import time
import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import (
    Message,
    CallbackQuery,
    WebAppInfo,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    LabeledPrice,
    PreCheckoutQuery,
)
from aiogram.filters import CommandStart, CommandObject

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
PORT = int(os.getenv("PORT", "8080"))
DB_FILE = "game_db.json"
CACHE_FILE = "cs2_images_cache.json"
FREE_TOPUP_AMOUNT = 250.0
FREE_TOPUP_COOLDOWN = 1200  # 20 минут
REFERRAL_REWARD = 1000.0

DEFAULT_IMG = "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpot7H1far1wsLWYS4_4N27iIGCwvLwOq7cqWdQ-sJ02rDH89ytjFHg_hY5aj73ctOQe1c4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J"

if not BOT_TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN! Добавь её в переменные окружения хостинга.")

BOT_USERNAME: str = ""


def get_public_url() -> str:
    env_url = (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
    if env_url:
        return env_url
    return f"http://127.0.0.1:{PORT}"


def build_ref_link(uid: str) -> str:
    clean_uid = str(uid).strip()
    if BOT_USERNAME:
        return f"https://t.me/{BOT_USERNAME}?start=ref_{clean_uid}"
    return f"{get_public_url()}?ref={clean_uid}"


def load_json_safe(path: str, default: dict) -> dict:
    if not os.path.exists(path):
        return dict(default)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else dict(default)
    except Exception as e:
        logging.warning("Ошибка чтения %s: %s", path, e)
        return dict(default)


def save_json_atomic(path: str, data: dict) -> None:
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def normalize_db(raw: dict) -> dict:
    users = {}
    if isinstance(raw.get("users"), dict):
        for k, v in raw["users"].items():
            if isinstance(v, dict):
                users[str(k)] = v
    for k, v in raw.items():
        if k not in ("users", "_promo", "_live_feed", "_star_invoices") and isinstance(v, dict):
            users[str(k)] = v
    return users


RAW_DB = load_json_safe(DB_FILE, {})
DB = normalize_db(RAW_DB)
IMAGE_CACHE = {
    str(k).lower(): v
    for k, v in load_json_safe(CACHE_FILE, {}).items()
    if isinstance(v, str) and v.startswith("http")
}


def get_skin_image(name: str) -> str:
    if not name:
        return DEFAULT_IMG
    img = IMAGE_CACHE.get(name.strip().lower())
    return img if (isinstance(img, str) and img.startswith("http")) else DEFAULT_IMG


def generate_promo_code() -> str:
    length = random.randint(4, 5)
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choice(alphabet) for _ in range(length))


PROMO_STATE = RAW_DB.get("_promo") if isinstance(RAW_DB.get("_promo"), dict) else {}
if not PROMO_STATE.get("code") or int(PROMO_STATE.get("expires_at", 0)) <= int(time.time()):
    PROMO_STATE = {
        "code": generate_promo_code(),
        "bonus_pct": 15,
        "expires_at": int(time.time()) + 600,
        "used_by": [],
    }


def ensure_promo_active() -> dict:
    global PROMO_STATE
    now = int(time.time())
    if not PROMO_STATE.get("code") or int(PROMO_STATE.get("expires_at", 0)) <= now:
        PROMO_STATE = {
            "code": generate_promo_code(),
            "bonus_pct": random.choice([10, 15, 20, 25, 30]),
            "expires_at": now + 600,
            "used_by": [],
        }
        persist_all()
    return PROMO_STATE


LIVE_FEED = RAW_DB.get("_live_feed") if isinstance(RAW_DB.get("_live_feed"), list) else []
PENDING_STAR_INVOICES = RAW_DB.get("_star_invoices") if isinstance(RAW_DB.get("_star_invoices"), dict) else {}


def persist_all() -> None:
    payload = dict(DB)
    payload["_promo"] = PROMO_STATE
    payload["_live_feed"] = LIVE_FEED[:40]
    payload["_star_invoices"] = PENDING_STAR_INVOICES
    save_json_atomic(DB_FILE, payload)


MODES_INFO = {
    "quest": {
        "title": "🏆 Ежедневный квест",
        "desc": "Открой 3 кейса сегодня и забери дополнительную награду.",
    },
    "all_in": {
        "title": "🎲 Ва-банк",
        "desc": "Попытай удачу! Может именно ты окажешься самым везучим и выбьешь дорогой дроп",
    },
    "sandbox": {
        "title": "🧪 Песочница",
        "desc": "Тест механик без списания баланса и без добавления в инвентарь.",
    },
}

ALL_IN_TRASH_SKINS = [
    ("P250 | Sand Dune", "consumer", 1),
    ("Glock-18 | Groundwater", "consumer", 2),
    ("MP9 | Sand Dashed", "consumer", 3),
    ("FAMAS | Colony", "consumer", 4),
    ("Galil AR | VariCamo", "consumer", 5),
    ("SG 553 | Waves Perforated", "consumer", 6),
    ("MAC-10 | Indigo", "consumer", 7),
    ("Nova | Predator", "consumer", 8),
    ("UMP-45 | Scorched", "consumer", 9),
    ("Five-SeveN | Forest Night", "consumer", 10),
    ("P90 | Sand Spray", "consumer", 3),
    ("Sawed-Off | Forest DDPAT", "consumer", 6),
]


def build_all_in_items(expensive_items: list) -> list:
    # Шанс на дорогие предметы (> 500 ₽) выставлен на 0.1 (1 к 1000)
    exp_chance = 0.1
    total_exp_chance = exp_chance * len(expensive_items)
    rem_chance = max(1.0, 100.0 - total_exp_chance)
    per_trash = rem_chance / len(ALL_IN_TRASH_SKINS)

    items = []
    for name, rarity, price in ALL_IN_TRASH_SKINS:
        items.append({"name": name, "rarity": rarity, "price": price, "chance": round(per_trash, 4)})
    for it in expensive_items:
        items.append({**it, "chance": exp_chance})
    return items


CASES = [
    {
        "id": "allin_500",
        "name": "Ва-банк: Старт 500",
        "tag": "all_in",
        "price": 500,
        "items": build_all_in_items([
            {"name": "AWP | Atheris", "rarity": "classified", "price": 650},
            {"name": "AK-47 | Inheritance", "rarity": "covert", "price": 1450},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 4200},
        ]),
    },
    {
        "id": "allin_900",
        "name": "Ва-банк: Риск 900",
        "tag": "all_in",
        "price": 900,
        "items": build_all_in_items([
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 1200},
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 2300},
            {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 6800},
        ]),
    },
    {
        "id": "allin_1500",
        "name": "Ва-банк: Вынос 1500",
        "tag": "all_in",
        "price": 1500,
        "items": build_all_in_items([
            {"name": "AWP | Neo-Noir", "rarity": "classified", "price": 1800},
            {"name": "AK-47 | Wild Lotus", "rarity": "covert", "price": 4500},
            {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 9200},
        ]),
    },
    {
        "id": "allin_3000",
        "name": "Ва-банк: Бездна 3000",
        "tag": "all_in",
        "price": 3000,
        "items": build_all_in_items([
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 3600},
            {"name": "Karambit | Gamma Doppler", "rarity": "knife", "price": 8500},
            {"name": "Sport Gloves | Pandora's Box", "rarity": "knife", "price": 15500},
        ]),
    },
    {
        "id": "standard_ak",
        "name": "Калашников кейс",
        "tag": "classic",
        "price": 650,
        "items": [
            {"name": "AK-47 | Safari Mesh", "rarity": "consumer", "price": 120, "chance": 10},
            {"name": "AK-47 | Slate", "rarity": "restricted", "price": 320, "chance": 11},
            {"name": "AK-47 | Emerald Pinstripe", "rarity": "restricted", "price": 390, "chance": 10},
            {"name": "AK-47 | Phantom Disruptor", "rarity": "classified", "price": 540, "chance": 9},
            {"name": "AK-47 | Redline", "rarity": "classified", "price": 750, "chance": 9},
            {"name": "AK-47 | Neon Rider", "rarity": "covert", "price": 1150, "chance": 8},
            {"name": "AK-47 | Empress", "rarity": "covert", "price": 1350, "chance": 7},
            {"name": "AK-47 | Asiimov", "rarity": "covert", "price": 1480, "chance": 7},
            {"name": "AK-47 | Inheritance", "rarity": "covert", "price": 1650, "chance": 6},
            {"name": "AK-47 | Bloodsport", "rarity": "covert", "price": 1950, "chance": 6},
            {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 2600, "chance": 5},
            {"name": "AK-47 | Fuel Injector", "rarity": "covert", "price": 2900, "chance": 4},
            {"name": "AK-47 | Fire Serpent", "rarity": "covert", "price": 4200, "chance": 3},
            {"name": "AK-47 | Wild Lotus", "rarity": "covert", "price": 4800, "chance": 2.5},
            {"name": "AK-47 | Gold Arabesque", "rarity": "covert", "price": 5900, "chance": 1.5},
        ],
    },
    {
        "id": "standard_awp",
        "name": "Снайперский кейс",
        "tag": "classic",
        "price": 750,
        "items": [
            {"name": "SSG 08 | Abyss", "rarity": "consumer", "price": 110, "chance": 12},
            {"name": "SCAR-20 | Cyrex", "rarity": "restricted", "price": 240, "chance": 11},
            {"name": "G3SG1 | Flux", "rarity": "classified", "price": 360, "chance": 10},
            {"name": "SSG 08 | Blood in the Water", "rarity": "covert", "price": 920, "chance": 10},
            {"name": "AWP | Atheris", "rarity": "classified", "price": 450, "chance": 11},
            {"name": "AWP | Mortis", "rarity": "classified", "price": 580, "chance": 9},
            {"name": "AWP | Neo-Noir", "rarity": "classified", "price": 820, "chance": 8},
            {"name": "AWP | Wildfire", "rarity": "covert", "price": 1450, "chance": 7},
            {"name": "AWP | Containment Breach", "rarity": "covert", "price": 1750, "chance": 5},
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 2100, "chance": 4},
            {"name": "AWP | Chrome Cannon", "rarity": "covert", "price": 2400, "chance": 3},
            {"name": "AWP | Lightning Strike", "rarity": "covert", "price": 3200, "chance": 2.5},
            {"name": "AWP | The Prince", "rarity": "covert", "price": 4900, "chance": 2},
            {"name": "AWP | Desert Hydra", "rarity": "covert", "price": 5800, "chance": 1.5},
            {"name": "AWP | Dragon Lore", "rarity": "covert", "price": 8900, "chance": 1},
            {"name": "AWP | Gungnir", "rarity": "covert", "price": 6400, "chance": 1},
        ],
    },
    {
        "id": "standard_neon",
        "name": "Неоновый кейс",
        "tag": "classic",
        "price": 650,
        "items": [
            {"name": "USP-S | Neo-Noir", "rarity": "classified", "price": 380, "chance": 24},
            {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 520, "chance": 22},
            {"name": "Glock-18 | Vogue", "rarity": "restricted", "price": 290, "chance": 18},
            {"name": "M4A4 | Temukau", "rarity": "covert", "price": 1280, "chance": 14},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 1550, "chance": 13},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 4400, "chance": 9},
        ],
    },
    {
        "id": "standard_knives",
        "name": "Ножевой вынос",
        "tag": "classic",
        "price": 2000,
        "items": [
            {"name": "Falchion Knife | Slaughter", "rarity": "knife", "price": 2400, "chance": 22},
            {"name": "Flip Knife | Tiger Tooth", "rarity": "knife", "price": 3300, "chance": 18},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 4400, "chance": 18},
            {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 6200, "chance": 15},
            {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 7500, "chance": 12},
            {"name": "Karambit | Gamma Doppler", "rarity": "knife", "price": 9800, "chance": 9},
            {"name": "Sport Gloves | Vice", "rarity": "knife", "price": 12400, "chance": 6},
        ],
    },
    {
        "id": "standard_rifles_mix",
        "name": "Штурмовой арсенал",
        "tag": "classic",
        "price": 800,
        "items": [
            {"name": "M4A4 | Desolate Space", "rarity": "classified", "price": 460, "chance": 25},
            {"name": "AUG | Chameleon", "rarity": "restricted", "price": 280, "chance": 22},
            {"name": "SG 553 | Integrale", "rarity": "classified", "price": 690, "chance": 18},
            {"name": "M4A1-S | Nightmare", "rarity": "classified", "price": 880, "chance": 16},
            {"name": "M4A4 | Howl", "rarity": "covert", "price": 7800, "chance": 5},
            {"name": "M4A1-S | Welcome to the Jungle", "rarity": "covert", "price": 5400, "chance": 14},
        ],
    },
]

UPGRADE_POOL = [
    {"name": "P250 | Sand Dune", "rarity": "consumer", "price": 1},
    {"name": "Glock-18 | Groundwater", "rarity": "consumer", "price": 2},
    {"name": "MP9 | Sand Dashed", "rarity": "consumer", "price": 3},
    {"name": "MAC-10 | Indigo", "rarity": "consumer", "price": 7},
    {"name": "AK-47 | Safari Mesh", "rarity": "consumer", "price": 120},
    {"name": "AK-47 | Slate", "rarity": "restricted", "price": 320},
    {"name": "USP-S | Neo-Noir", "rarity": "classified", "price": 380},
    {"name": "AWP | Atheris", "rarity": "classified", "price": 450},
    {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 520},
    {"name": "AK-47 | Redline", "rarity": "classified", "price": 750},
    {"name": "AWP | Neo-Noir", "rarity": "classified", "price": 820},
    {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 1550},
    {"name": "AK-47 | Inheritance", "rarity": "covert", "price": 1650},
    {"name": "AWP | Asiimov", "rarity": "covert", "price": 2100},
    {"name": "Karambit | Doppler", "rarity": "knife", "price": 4400},
    {"name": "AK-47 | Wild Lotus", "rarity": "covert", "price": 4800},
    {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 6200},
    {"name": "AWP | Gungnir", "rarity": "covert", "price": 6400},
    {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 7500},
    {"name": "Karambit | Gamma Doppler", "rarity": "knife", "price": 9800},
    {"name": "Sport Gloves | Pandora's Box", "rarity": "knife", "price": 15500},
]


def push_real_live_drop(player_label: str, name: str, rarity: str, price: float, case_id: str, case_name: str) -> None:
    LIVE_FEED.insert(0, {
        "id": f"real_{int(time.time() * 1000)}_{random.randint(100, 999)}",
        "player": player_label,
        "name": name,
        "rarity": rarity,
        "price": round(float(price), 2),
        "image": get_skin_image(name),
        "case_id": case_id,
        "case_name": case_name,
        "ts": int(time.time()),
    })
    del LIVE_FEED[40:]


def get_user(uid, tg_username: str = "", is_new_out: list | None = None) -> dict:
    key = str(uid)
    clean_nick = tg_username.lstrip("@").strip()[:32] if tg_username else ""
    created_now = False
    if key not in DB:
        DB[key] = {
            "nickname": clean_nick or (f"User_{key[-4:]}" if len(key) >= 4 else f"User_{key}"),
            "balance": 1000.0,
            "inventory": [],
            "last_bonus": 0,
            "last_free_topup": 0,
            "quest_opens": 0,
            "quest_claimed": False,
            "trade_url": "",
            "email": "",
            "referred_by": "",
            "referrals_count": 0,
            "referral_earned": 0.0,
            "stats": {
                "opened_cases": 0,
                "upgrades_count": 0,
                "contracts_count": 0,
                "best_drop": None,
            },
        }
        created_now = True
        persist_all()
    if is_new_out is not None:
        is_new_out.append(created_now)
    u = DB[key]
    if clean_nick:
        u["nickname"] = clean_nick
    u.setdefault("nickname", f"User_{key[-4:]}" if len(key) >= 4 else f"User_{key}")
    u.setdefault("balance", 1000.0)
    u.setdefault("inventory", [])
    u.setdefault("last_bonus", 0)
    u.setdefault("last_free_topup", 0)
    u.setdefault("quest_opens", 0)
    u.setdefault("quest_claimed", False)
    u.setdefault("trade_url", "")
    u.setdefault("email", "")
    u.setdefault("referred_by", "")
    u.setdefault("referrals_count", 0)
    u.setdefault("referral_earned", 0.0)
    st = u.setdefault("stats", {})
    st.setdefault("opened_cases", 0)
    st.setdefault("upgrades_count", 0)
    st.setdefault("contracts_count", 0)
    st.setdefault("best_drop", None)
    return u


def apply_referral_if_eligible(invited_uid: str, inviter_uid: str, is_new_user: bool) -> bool:
    inv_key = str(invited_uid).strip()
    ref_key = str(inviter_uid).strip()
    if not inv_key or not ref_key or inv_key == ref_key or not is_new_user:
        return False
    if ref_key not in DB:
        return False
    invited_user = get_user(inv_key)
    if invited_user.get("referred_by"):
        return False
    inviter_user = get_user(ref_key)
    invited_user["referred_by"] = ref_key
    inviter_user["referrals_count"] = int(inviter_user.get("referrals_count", 0)) + 1
    inviter_user["referral_earned"] = round(float(inviter_user.get("referral_earned", 0.0)) + REFERRAL_REWARD, 2)
    inviter_user["balance"] = round(float(inviter_user.get("balance", 0.0)) + REFERRAL_REWARD, 2)
    persist_all()
    return True


def register_best_drop(user: dict, item: dict, source_label: str) -> None:
    st = user["stats"]
    current_best = st.get("best_drop")
    price = float(item.get("price", 0))
    if not current_best or price >= float(current_best.get("price", 0)):
        st["best_drop"] = {
            "name": item.get("name"),
            "rarity": item.get("rarity"),
            "price": round(price, 2),
            "image": get_skin_image(item.get("name", "")),
            "source": source_label,
        }


def get_enriched_cases() -> list:
    result = []
    for case in CASES:
        items = []
        for it in case["items"]:
            item_copy = dict(it)
            item_copy["image"] = get_skin_image(it["name"])
            items.append(item_copy)
        result.append({**case, "items": items})
    return result


def get_enriched_upgrade_pool() -> list:
    return [{**it, "image": get_skin_image(it["name"])} for it in UPGRADE_POOL]


async def background_fetch_images() -> None:
    url = "https://raw.githubusercontent.com/ByMykel/CSGO-API/main/public/api/en/skins.json"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=20) as resp:
                if resp.status != 200:
                    return
                skins = await resp.json(content_type=None)
        updated = 0
        for s in skins:
            name = (s.get("name") or "").strip().lower()
            img = s.get("image")
            if name and isinstance(img, str) and img.startswith("http") and name not in IMAGE_CACHE:
                IMAGE_CACHE[name] = img
                updated += 1
        if updated:
            save_json_atomic(CACHE_FILE, IMAGE_CACHE)
            for entry in LIVE_FEED:
                entry["image"] = get_skin_image(entry.get("name", ""))
            persist_all()
            logging.info("Добавлено картинок в кэш: %s", updated)
    except Exception as e:
        logging.warning("Не удалось обновить кэш картинок: %s", e)


def pick_weighted(items: list) -> dict:
    total = sum(max(0.0, float(i.get("chance", 1))) for i in items)
    r = random.uniform(0, total or 1)
    upto = 0.0
    for item in items:
        upto += max(0.0, float(item.get("chance", 1)))
        if upto >= r:
            return item
    return items[-1]


def make_item_instance(name: str, rarity: str, price: float, source_case_id: str = "", source_case_name: str = "", salt: int = 0) -> dict:
    return {
        "id": f"{int(time.time() * 1000)}_{salt}_{random.randint(1000, 9999)}",
        "name": name,
        "rarity": rarity,
        "price": round(float(price), 2),
        "image": get_skin_image(name),
        "case_id": source_case_id,
        "case_name": source_case_name,
    }


def compute_stars_bonus_and_rub(uid: str, stars: int, code_input: str) -> tuple[float, int, float, str]:
    promo = ensure_promo_active()
    base_rub = round(float(stars * 50), 2)
    bonus_pct = 0
    applied_code = ""
    clean_code = (code_input or "").strip().upper()
    if clean_code:
        if clean_code != str(promo["code"]).upper():
            raise ValueError("Неверный или просроченный промокод")
        if str(uid) in promo.get("used_by", []):
            raise ValueError("Этот промокод уже активирован")
        bonus_pct = int(promo.get("bonus_pct", 15))
        applied_code = clean_code
    added_rub = round(base_rub * (1.0 + bonus_pct / 100.0), 2)
    return base_rub, bonus_pct, added_rub, applied_code


async def handle_index(request: web.Request) -> web.Response:
    if os.path.exists("index.html"):
        return web.FileResponse("index.html")
    return web.Response(text="index.html not found", status=404)


async def handle_state(request: web.Request) -> web.Response:
    uid = request.query.get("uid", "guest")
    tg_nick = request.query.get("username", "")
    ref_param = str(request.query.get("ref") or "").strip()
    created_flag: list[bool] = []
    user = get_user(uid, tg_nick, created_flag)
    if ref_param.startswith("ref_"):
        ref_param = ref_param[4:]
    if ref_param and created_flag and created_flag[0]:
        apply_referral_if_eligible(uid, ref_param, True)
    promo = ensure_promo_active()
    return web.json_response({
        "uid": str(uid),
        "nickname": user["nickname"],
        "balance": round(float(user["balance"]), 2),
        "inventory": user["inventory"],
        "last_bonus": user["last_bonus"],
        "last_free_topup": user["last_free_topup"],
        "free_topup_cooldown": FREE_TOPUP_COOLDOWN,
        "free_topup_amount": FREE_TOPUP_AMOUNT,
        "referral_reward": REFERRAL_REWARD,
        "ref_link": build_ref_link(uid),
        "referrals_count": int(user.get("referrals_count", 0)),
        "referral_earned": round(float(user.get("referral_earned", 0.0)), 2),
        "quest_opens": user["quest_opens"],
        "quest_claimed": user["quest_claimed"],
        "trade_url": user["trade_url"],
        "email": user["email"],
        "stats": user["stats"],
        "cases": get_enriched_cases(),
        "upgrade_pool": get_enriched_upgrade_pool(),
        "modes": MODES_INFO,
        "star_rate": 50,
        "promo": {
            "code": promo["code"],
            "bonus_pct": promo["bonus_pct"],
            "expires_at": promo["expires_at"],
            "already_used": str(uid) in promo.get("used_by", []),
        },
        "live_feed": LIVE_FEED[:25],
    })


async def handle_live_feed(request: web.Request) -> web.Response:
    return web.json_response({"live_feed": LIVE_FEED[:25]})


async def handle_free_topup(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    user = get_user(uid, tg_nick)
    now = int(time.time())
    last_ft = int(user.get("last_free_topup", 0))
    left = FREE_TOPUP_COOLDOWN - (now - last_ft)
    if left > 0:
        mins = left // 60
        secs = left % 60
        return web.json_response({
            "error": f"Бесплатное пополнение доступно раз в 20 минут! Осталось {mins}м {secs:02d}с",
            "left": left,
            "last_free_topup": last_ft,
        }, status=400)
    user["last_free_topup"] = now
    user["balance"] = round(float(user["balance"]) + FREE_TOPUP_AMOUNT, 2)
    persist_all()
    return web.json_response({
        "ok": True,
        "added_rub": FREE_TOPUP_AMOUNT,
        "balance": user["balance"],
        "last_free_topup": user["last_free_topup"],
    })


async def handle_promo_check(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    code_input = str(data.get("code") or "").strip().upper()
    promo = ensure_promo_active()

    if not code_input:
        return web.json_response({"error": "Введи промокод"}, status=400)
    if code_input != str(promo["code"]).upper():
        return web.json_response({"error": "Неверный или просроченный промокод"}, status=400)
    if uid in promo.get("used_by", []):
        return web.json_response({"error": "Ты уже использовал этот промокод"}, status=400)

    return web.json_response({
        "ok": True,
        "code": promo["code"],
        "bonus_pct": int(promo.get("bonus_pct", 15)),
    })


async def handle_stars_invoice_link(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    code_input = str(data.get("code") or "").strip().upper()
    try:
        stars = int(data.get("stars", 0))
    except (TypeError, ValueError):
        stars = 0

    if stars <= 0 or stars > 10000:
        return web.json_response({"error": "Укажи количество звёзд от 1 до 10000"}, status=400)

    try:
        numeric_chat_id = int(uid)
    except ValueError:
        return web.json_response({"error": "Оплата через Telegram Stars доступна при открытии из Telegram-аккаунта"}, status=400)

    get_user(uid, tg_nick)
    try:
        base_rub, bonus_pct, added_rub, applied_code = compute_stars_bonus_and_rub(uid, stars, code_input)
    except ValueError as e:
        return web.json_response({"error": str(e)}, status=400)

    payload_id = f"star_{numeric_chat_id}_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"
    PENDING_STAR_INVOICES[payload_id] = {
        "uid": str(numeric_chat_id),
        "stars": stars,
        "base_rub": base_rub,
        "bonus_pct": bonus_pct,
        "added_rub": added_rub,
        "promo_code": applied_code,
        "created_at": int(time.time()),
        "paid": False,
    }
    persist_all()

    title = f"Пополнение баланса: {added_rub:.0f} ₽"
    desc_parts = [f"Оплата {stars} Telegram Stars (1 ★ = 50 ₽ = {base_rub:.0f} ₽)"]
    if bonus_pct > 0:
        desc_parts.append(f"Промокод {applied_code}: +{bonus_pct}% -> Итого {added_rub:.0f} ₽")

    invoice_link = await bot.create_invoice_link(
        title=title,
        description=" • ".join(desc_parts),
        payload=payload_id,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"{stars} ★ ({added_rub:.0f} ₽)", amount=stars)],
    )

    return web.json_response({
        "ok": True,
        "invoice_link": invoice_link,
        "payload": payload_id,
        "stars": stars,
        "base_rub": base_rub,
        "bonus_pct": bonus_pct,
        "added_rub": added_rub,
    })


async def handle_stars_topup(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    code_input = str(data.get("code") or "").strip().upper()
    try:
        stars = int(data.get("stars", 0))
    except (TypeError, ValueError):
        stars = 0

    if stars <= 0 or stars > 10000:
        return web.json_response({"error": "Укажи количество звёзд от 1 до 10000"}, status=400)

    user = get_user(uid, tg_nick)
    promo = ensure_promo_active()
    try:
        base_rub, bonus_pct, added_rub, applied_code = compute_stars_bonus_and_rub(uid, stars, code_input)
    except ValueError as e:
        return web.json_response({"error": str(e)}, status=400)

    if applied_code:
        promo.setdefault("used_by", []).append(uid)

    user["balance"] = round(float(user["balance"]) + added_rub, 2)
    persist_all()

    return web.json_response({
        "ok": True,
        "stars": stars,
        "base_rub": base_rub,
        "bonus_pct": bonus_pct,
        "added_rub": added_rub,
        "balance": user["balance"],
        "promo": {
            "code": promo["code"],
            "bonus_pct": promo["bonus_pct"],
            "expires_at": promo["expires_at"],
            "already_used": uid in promo.get("used_by", []),
        },
    })


async def handle_profile(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    user = get_user(uid, tg_nick)
    if "trade_url" in data:
        user["trade_url"] = str(data.get("trade_url") or "").strip()[:240]
    if "email" in data:
        user["email"] = str(data.get("email") or "").strip()[:120]
    persist_all()
    return web.json_response({
        "ok": True,
        "nickname": user["nickname"],
        "trade_url": user["trade_url"],
        "email": user["email"],
        "stats": user["stats"],
    })


async def handle_open(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    case_id = data.get("case_id")
    mode = str(data.get("mode") or "default").strip().lower()
    is_sandbox = mode == "sandbox"

    try:
        count = int(data.get("count", 1))
    except (TypeError, ValueError):
        count = 1
    count = max(1, min(10, count))

    user = get_user(uid, tg_nick)
    case = next((c for c in CASES if c["id"] == case_id), None)
    if not case:
        return web.json_response({"error": "Кейс не найден"}, status=400)

    total_cost = 0.0 if is_sandbox else round(float(case["price"]) * count, 2)
    if not is_sandbox and float(user["balance"]) < total_cost:
        return web.json_response({"error": f"Недостаточно средств (нужно {total_cost:.0f} ₽)"}, status=400)

    if not is_sandbox:
        user["balance"] = round(float(user["balance"]) - total_cost, 2)
        user["stats"]["opened_cases"] = int(user["stats"].get("opened_cases", 0)) + count
        user["quest_opens"] = int(user.get("quest_opens", 0)) + count
        if user["quest_opens"] >= 3 and not user.get("quest_claimed"):
            user["quest_claimed"] = True
            user["balance"] = round(float(user["balance"]) + 350.0, 2)

    drops = []
    roulettes = []
    for idx in range(count):
        won = pick_weighted(case["items"])
        drop = make_item_instance(
            won["name"],
            won["rarity"],
            won["price"],
            source_case_id=case["id"],
            source_case_name=case["name"],
            salt=idx,
        )
        drops.append(drop)
        if not is_sandbox:
            user["inventory"].append(drop)
            register_best_drop(user, drop, case["name"])
            push_real_live_drop(user["nickname"], drop["name"], drop["rarity"], drop["price"], case["id"], case["name"])

        reel = []
        for _ in range(30):
            it = pick_weighted(case["items"])
            reel.append({
                "name": it["name"],
                "rarity": it["rarity"],
                "price": it["price"],
                "image": get_skin_image(it["name"]),
            })
        reel[24] = dict(drop)
        roulettes.append(reel)

    if not is_sandbox:
        persist_all()

    return web.json_response({
        "balance": user["balance"],
        "drop": drops[0],
        "drops": drops,
        "roulette": roulettes[0],
        "roulettes": roulettes,
        "inventory": user["inventory"],
        "stats": user["stats"],
        "quest_opens": user["quest_opens"],
        "quest_claimed": user["quest_claimed"],
        "live_feed": LIVE_FEED[:25],
        "sandbox": is_sandbox,
        "count": count,
        "total_cost": total_cost,
    })


async def handle_upgrade(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    item_id = str(data.get("item_id") or "")
    target_name = str(data.get("target_name") or "")
    extra_cash = max(0.0, float(data.get("extra_cash", 0) or 0))

    user = get_user(uid, tg_nick)
    idx = next((i for i, it in enumerate(user["inventory"]) if str(it.get("id")) == item_id), None)
    if idx is None:
        return web.json_response({"error": "Предмет для апгрейда не найден"}, status=404)

    target = next((t for t in UPGRADE_POOL if t["name"] == target_name), None)
    if not target:
        return web.json_response({"error": "Целевой предмет не найден"}, status=400)

    if float(user["balance"]) < extra_cash:
        return web.json_response({"error": "Недостаточно баланса для доплаты"}, status=400)

    source_item = user["inventory"].pop(idx)
    user["balance"] = round(float(user["balance"]) - extra_cash, 2)
    user["stats"]["upgrades_count"] = int(user["stats"].get("upgrades_count", 0)) + 1

    input_value = float(source_item.get("price", 0)) + extra_cash
    target_price = max(1.0, float(target["price"]))
    raw_chance = (input_value / target_price) * 0.85 * 100.0
    chance = round(max(5.0, min(80.0, raw_chance)), 1)

    roll = round(random.uniform(0, 100.0), 1)
    success = roll <= chance

    won_item = None
    if success:
        won_item = make_item_instance(
            target["name"],
            target["rarity"],
            target["price"],
            source_case_id=source_item.get("case_id") or "standard_ak",
            source_case_name=source_item.get("case_name") or "Апгрейд",
        )
        user["inventory"].append(won_item)
        register_best_drop(user, won_item, "Апгрейд")
        push_real_live_drop(
            user["nickname"],
            won_item["name"],
            won_item["rarity"],
            won_item["price"],
            won_item["case_id"] or "standard_ak",
            "Апгрейд",
        )

    persist_all()
    return web.json_response({
        "success": success,
        "chance": chance,
        "roll": roll,
        "won_item": won_item,
        "balance": user["balance"],
        "inventory": user["inventory"],
        "stats": user["stats"],
        "live_feed": LIVE_FEED[:25],
    })


async def handle_contract(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    item_ids = data.get("item_ids") or []
    if not isinstance(item_ids, list) or not (3 <= len(item_ids) <= 10):
        return web.json_response({"error": "Выбери от 3 до 10 предметов"}, status=400)

    user = get_user(uid, tg_nick)
    id_to_indices = {}
    for idx, it in enumerate(user["inventory"]):
        id_to_indices.setdefault(str(it.get("id")), []).append(idx)

    chosen_indices = []
    for iid in item_ids:
        key_id = str(iid)
        if not id_to_indices.get(key_id):
            return web.json_response({"error": "Один из предметов не найден в инвентаре"}, status=400)
        chosen_indices.append(id_to_indices[key_id].pop(0))

    chosen_set = set(chosen_indices)
    total_in = 0.0
    new_inv = []
    for idx, it in enumerate(user["inventory"]):
        if idx in chosen_set:
            total_in += float(it.get("price", 0))
        else:
            new_inv.append(it)

    user["inventory"] = new_inv
    user["stats"]["contracts_count"] = int(user["stats"].get("contracts_count", 0)) + 1

    min_out = max(1.0, round(total_in * 0.5, 2))
    max_out = max(min_out + 1.0, round(total_in * 2.2, 2))
    out_price = round(random.uniform(min_out, max_out), 2)

    closest = min(UPGRADE_POOL, key=lambda x: abs(float(x["price"]) - out_price))
    crafted = make_item_instance(
        closest["name"],
        closest["rarity"],
        out_price,
        source_case_id="standard_ak",
        source_case_name="Контракт",
    )
    user["inventory"].append(crafted)
    register_best_drop(user, crafted, "Контракт")
    push_real_live_drop(
        user["nickname"],
        crafted["name"],
        crafted["rarity"],
        crafted["price"],
        "standard_ak",
        "Контракт",
    )
    persist_all()

    return web.json_response({
        "crafted": crafted,
        "total_in": round(total_in, 2),
        "range_min": min_out,
        "range_max": max_out,
        "balance": user["balance"],
        "inventory": user["inventory"],
        "stats": user["stats"],
        "live_feed": LIVE_FEED[:25],
    })


async def handle_sell(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    item_id = str(data.get("item_id") or "")
    user = get_user(uid, tg_nick)
    idx = next((i for i, it in enumerate(user["inventory"]) if str(it.get("id")) == item_id), None)
    if idx is None:
        return web.json_response({"error": "Предмет не найден"}, status=404)
    sold = user["inventory"].pop(idx)
    user["balance"] = round(float(user["balance"]) + float(sold.get("price", 0)), 2)
    persist_all()
    return web.json_response({"balance": user["balance"], "inventory": user["inventory"]})


async def handle_sell_all(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    user = get_user(uid, tg_nick)
    total = sum(float(it.get("price", 0)) for it in user["inventory"])
    user["inventory"] = []
    user["balance"] = round(float(user["balance"]) + total, 2)
    persist_all()
    return web.json_response({"balance": user["balance"], "inventory": user["inventory"], "sold_sum": round(total, 2)})


async def handle_bonus(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    user = get_user(uid, tg_nick)
    now = int(time.time())
    cooldown = 86400
    last_b = int(user.get("last_bonus", 0))
    left = cooldown - (now - last_b)
    if left > 0:
        return web.json_response({
            "error": "Бонус уже получен",
            "left": left,
            "last_bonus": last_b,
        }, status=400)
    user["last_bonus"] = now
    user["balance"] = round(float(user["balance"]) + 200.0, 2)
    persist_all()
    return web.json_response({"balance": user["balance"], "last_bonus": user["last_bonus"]})


@web.middleware
async def cors_middleware(request: web.Request, handler):
    if request.method == "OPTIONS":
        resp = web.Response(status=200)
    else:
        resp = await handler(request)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp


def create_web_app() -> web.Application:
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/state", handle_state)
    app.router.add_get("/api/live_feed", handle_live_feed)
    app.router.add_post("/api/open", handle_open)
    app.router.add_post("/api/upgrade", handle_upgrade)
    app.router.add_post("/api/contract", handle_contract)
    app.router.add_post("/api/sell", handle_sell)
    app.router.add_post("/api/sell_all", handle_sell_all)
    app.router.add_post("/api/bonus", handle_bonus)
    app.router.add_post("/api/free_topup", handle_free_topup)
    app.router.add_post("/api/promo_check", handle_promo_check)
    app.router.add_post("/api/stars_invoice_link", handle_stars_invoice_link)
    app.router.add_post("/api/stars_topup", handle_stars_topup)
    app.router.add_post("/api/profile", handle_profile)
    return app


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)


START_TEXT = (
    "🔫 <b>CASERR</b>\n\n"
    "Крути кейсы и забирай редкий лут в мини-приложении.\n\n"
    "🏆 <b>Ежедневный квест</b> — зашёл, выполнил условие, забрал бонус\n"
    "⏱ <b>Турбо-спин</b> — быстрые прокруты без лишних пауз (внутри кейса)\n"
    "🎲 <b>Ва-банк</b> — Попытай удачу! Может именно ты окажешься самым везучим и выбьешь дорогой дроп\n"
    "🧪 <b>Песочница</b> — покрутить и прицениться без лишнего риска\n"
    "🤝 <b>Рефералы</b> — +1000 ₽ за каждого приглашённого друга\n\n"
    "Качай баланс, копи редкости и держи серию побед. Погнали!"
)


def build_start_keyboard(selected_mode: str | None = None) -> InlineKeyboardMarkup:
    base_url = get_public_url()
    app_url = f"{base_url}?mode={selected_mode}" if selected_mode else base_url
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎰 Открыть CASERR", web_app=WebAppInfo(url=app_url))],
        [
            InlineKeyboardButton(text="🏆 Квест дня", callback_data="mode:quest"),
            InlineKeyboardButton(text="🎲 Ва-банк", callback_data="mode:all_in"),
        ],
        [
            InlineKeyboardButton(text="💳 Пополнить", callback_data="stars_menu"),
            InlineKeyboardButton(text="🧪 Песочница", callback_data="mode:sandbox"),
        ],
    ])


async def send_stars_invoice_message(chat_id: int, stars: int, code_input: str = "") -> None:
    try:
        base_rub, bonus_pct, added_rub, applied_code = compute_stars_bonus_and_rub(str(chat_id), stars, code_input)
    except ValueError as e:
        await bot.send_message(chat_id, f"❌ Ошибка промокода: {e}")
        return

    payload_id = f"star_{chat_id}_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"
    PENDING_STAR_INVOICES[payload_id] = {
        "uid": str(chat_id),
        "stars": stars,
        "base_rub": base_rub,
        "bonus_pct": bonus_pct,
        "added_rub": added_rub,
        "promo_code": applied_code,
        "created_at": int(time.time()),
        "paid": False,
    }
    persist_all()

    desc = f"Оплата {stars} ★ (1 ★ = 50 ₽ = {base_rub:.0f} ₽)"
    if bonus_pct > 0:
        desc += f" + промокод {applied_code} (+{bonus_pct}%) = {added_rub:.0f} ₽"

    await bot.send_invoice(
        chat_id=chat_id,
        title=f"Пополнение баланса: {added_rub:.0f} ₽",
        description=desc,
        payload=payload_id,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"{stars} ★ ({added_rub:.0f} ₽)", amount=stars)],
    )


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject | None = None) -> None:
    uid = str(message.from_user.id)
    tg_nick = message.from_user.username or message.from_user.first_name or ""
    created_flag: list[bool] = []
    get_user(uid, tg_nick, created_flag)

    args = (command.args or "").strip() if command else ""
    if args.startswith("ref_"):
        inviter_uid = args[4:].strip()
        awarded = apply_referral_if_eligible(uid, inviter_uid, bool(created_flag and created_flag[0]))
        if awarded:
            try:
                await bot.send_message(
                    int(inviter_uid),
                    f"🎉 По твоей реферальной ссылке зарегистрировался новый игрок! Тебе начислено <b>+{REFERRAL_REWARD:.0f} ₽</b>.",
                    parse_mode="HTML",
                )
            except Exception:
                pass

    await message.answer(
        START_TEXT,
        reply_markup=build_start_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("mode:"))
async def on_mode_callback(callback: CallbackQuery) -> None:
    mode_key = callback.data.split(":", 1)[1]
    info = MODES_INFO.get(mode_key)
    if not info:
        await callback.answer("Неизвестный режим", show_alert=True)
        return

    text = (
        f"{info['title']}\n\n"
        f"{info['desc']}\n\n"
        "Жми кнопку ниже, чтобы запустить режим:"
    )
    await callback.message.answer(
        text,
        reply_markup=build_start_keyboard(selected_mode=mode_key),
    )
    await callback.answer()


@router.callback_query(F.data == "stars_menu")
async def on_stars_menu(callback: CallbackQuery) -> None:
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="10 ★ (500 ₽)", callback_data="buy_stars:10"),
            InlineKeyboardButton(text="25 ★ (1250 ₽)", callback_data="buy_stars:25"),
        ],
        [
            InlineKeyboardButton(text="50 ★ (2500 ₽)", callback_data="buy_stars:50"),
            InlineKeyboardButton(text="100 ★ (5000 ₽)", callback_data="buy_stars:100"),
        ],
    ])
    await callback.message.answer(
        "⭐ <b>Пополнение за Telegram Stars</b>\nКурс: <b>1 звезда = 50 ₽</b>. Выбери пакет:",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("buy_stars:"))
async def on_buy_stars_callback(callback: CallbackQuery) -> None:
    stars_str = callback.data.split(":", 1)[1]
    try:
        stars = int(stars_str)
    except ValueError:
        await callback.answer("Некорректное число звёзд", show_alert=True)
        return
    await send_stars_invoice_message(callback.from_user.id, stars)
    await callback.answer("Счёт на оплату звёздами отправлен")


@router.pre_checkout_query()
async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery) -> None:
    payload = pre_checkout_query.invoice_payload or ""
    inv = PENDING_STAR_INVOICES.get(payload)
    if not inv or inv.get("paid"):
        await pre_checkout_query.answer(ok=False, error_message="Счёт не найден или уже оплачен.")
        return
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_payment(message: Message) -> None:
    sp = message.successful_payment
    payload = sp.invoice_payload or ""
    inv = PENDING_STAR_INVOICES.get(payload)

    uid = str(message.from_user.id)
    tg_nick = message.from_user.username or message.from_user.first_name or ""
    user = get_user(uid, tg_nick)

    if inv and not inv.get("paid"):
        inv["paid"] = True
        added_rub = float(inv.get("added_rub", sp.total_amount * 50))
        promo_code = inv.get("promo_code")
        if promo_code:
            promo = ensure_promo_active()
            if str(promo.get("code", "")).upper() == str(promo_code).upper() and uid not in promo.get("used_by", []):
                promo.setdefault("used_by", []).append(uid)
    else:
        added_rub = float(sp.total_amount * 50)

    user["balance"] = round(float(user["balance"]) + added_rub, 2)
    persist_all()

    await message.answer(
        f"✅ Оплата прошла! Зачислено <b>{added_rub:.0f} ₽</b> (списано {sp.total_amount} ★).\n"
        f"Текущий баланс: <b>{user['balance']:.0f} ₽</b>",
        parse_mode="HTML",
    )


async def main() -> None:
    global BOT_USERNAME
    me = await bot.get_me()
    BOT_USERNAME = (me.username or "").strip()

    app = create_web_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info("HTTP-сервер запущен на 0.0.0.0:%s, URL=%s, bot=@%s", PORT, get_public_url(), BOT_USERNAME)

    asyncio.create_task(background_fetch_images())

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
