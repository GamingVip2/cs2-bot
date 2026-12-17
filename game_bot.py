import asyncio
import json
import logging
import os
import random
import time
from datetime import datetime, timezone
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
from aiogram.filters import CommandStart, Command, CommandObject

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "").strip()
PORT = int(os.getenv("PORT", "8080"))

# Хранилище: если смонтирован /data (persistent disk), пишем туда, иначе в ./data
DEFAULT_DATA_DIR = "/data" if os.path.isdir("/data") else os.path.join(os.getcwd(), "data")
DATA_DIR = os.getenv("DATA_DIR", DEFAULT_DATA_DIR).strip() or DEFAULT_DATA_DIR
os.makedirs(DATA_DIR, exist_ok=True)

DB_FILE = os.path.join(DATA_DIR, "game_db.json")
CACHE_FILE = os.path.join(DATA_DIR, "cs2_images_cache.json")
ACTIVITY_LOG_FILE = os.path.join(DATA_DIR, "activity_log.jsonl")

FREE_TOPUP_AMOUNT = 250.0
FREE_TOPUP_COOLDOWN = 1200  # 20 минут
REFERRAL_REWARD = 1000.0
STAR_RATE_RUB = 50.0
ADMIN_REPORT_INTERVAL = 20 * 3600  # каждые 20 часов
PROMO_TTL_SECONDS = 300  # 5 минут

DEFAULT_IMG = "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpot7H1far1wsLWYS4_4N27iIGCwvLwOq7cqWdQ-sJ02rDH89ytjFHg_hY5aj73ctOQe1c4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J"

BUILTIN_IMAGES = {
    "karambit | doppler": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "karambit | gamma doppler": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "butterfly knife | fade": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "m9 bayonet | lore": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "falchion knife | slaughter": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "flip knife | tiger tooth": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "sport gloves | vice": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
    "sport gloves | pandora's box": "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpovbkeKrFz2fRbbgJ95dWigYKbmvLLP7LWnn9u5MRj3eySpYnxiQ3h_hY5azj2c4fHdlM4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J",
}

if not BOT_TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN! Добавь её в переменные окружения хостинга.")

BOT_USERNAME: str = ""


def today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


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


def append_activity_log(uid: str, nickname: str, action: str, details: str) -> None:
    entry = {
        "ts": int(time.time()),
        "uid": str(uid),
        "nickname": nickname,
        "action": action,
        "details": details,
    }
    try:
        with open(ACTIVITY_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:
        logging.warning("Ошибка записи activity_log: %s", e)


def read_recent_activity(since_ts: int) -> list[dict]:
    if not os.path.exists(ACTIVITY_LOG_FILE):
        return []
    rows = []
    try:
        with open(ACTIVITY_LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if int(obj.get("ts", 0)) >= since_ts:
                        rows.append(obj)
                except Exception:
                    continue
    except Exception as e:
        logging.warning("Ошибка чтения activity_log: %s", e)
    return rows


def normalize_db(raw: dict) -> dict:
    users = {}
    if isinstance(raw.get("users"), dict):
        for k, v in raw["users"].items():
            if isinstance(v, dict):
                users[str(k)] = v
    for k, v in raw.items():
        if k not in ("users", "_promo", "_live_feed", "_star_invoices", "_battles", "_meta") and isinstance(v, dict):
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
    key = name.strip().lower()
    img = IMAGE_CACHE.get(key)
    if isinstance(img, str) and img.startswith("http"):
        return img
    if key in BUILTIN_IMAGES:
        return BUILTIN_IMAGES[key]
    for k, v in IMAGE_CACHE.items():
        if "karambit" in key and "karambit" in k:
            return v
        if "butterfly" in key and "butterfly" in k:
            return v
        if "bayonet" in key and "bayonet" in k:
            return v
        if "gloves" in key and "gloves" in k:
            return v
    return DEFAULT_IMG


def generate_promo_code() -> str:
    length = random.randint(4, 5)
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choice(alphabet) for _ in range(length))


PROMO_STATE = RAW_DB.get("_promo") if isinstance(RAW_DB.get("_promo"), dict) else {}
if not PROMO_STATE.get("code") or int(PROMO_STATE.get("expires_at", 0)) <= int(time.time()):
    PROMO_STATE = {
        "code": generate_promo_code(),
        "bonus_pct": random.randint(5, 25),
        "expires_at": int(time.time()) + PROMO_TTL_SECONDS,
        "used_by": [],
    }


def ensure_promo_active() -> dict:
    global PROMO_STATE
    now = int(time.time())
    if not PROMO_STATE.get("code") or int(PROMO_STATE.get("expires_at", 0)) <= now:
        PROMO_STATE = {
            "code": generate_promo_code(),
            "bonus_pct": random.randint(5, 25),
            "expires_at": now + PROMO_TTL_SECONDS,
            "used_by": [],
        }
        persist_all()
    return PROMO_STATE


LIVE_FEED = RAW_DB.get("_live_feed") if isinstance(RAW_DB.get("_live_feed"), list) else []
PENDING_STAR_INVOICES = RAW_DB.get("_star_invoices") if isinstance(RAW_DB.get("_star_invoices"), dict) else {}
BATTLES: list[dict] = RAW_DB.get("_battles") if isinstance(RAW_DB.get("_battles"), list) else []
META_STATE: dict = RAW_DB.get("_meta") if isinstance(RAW_DB.get("_meta"), dict) else {}
META_STATE.setdefault("last_admin_report_ts", int(time.time()))


def persist_all() -> None:
    payload = dict(DB)
    payload["_promo"] = PROMO_STATE
    payload["_live_feed"] = LIVE_FEED[:40]
    payload["_star_invoices"] = PENDING_STAR_INVOICES
    payload["_battles"] = BATTLES[:30]
    payload["_meta"] = META_STATE
    save_json_atomic(DB_FILE, payload)


MODES_INFO = {
    "quest": {
        "title": "🏆 Ежедневный квест",
        "desc": "Открой 3 кейса сегодня и забери дополнительную награду.",
    },
    "high_risk": {
        "title": "⚡ Высокий риск",
        "desc": "Кейсы с экстремальным разбросом: дешёвый вход и шанс на топовый дроп.",
    },
}

HIGH_RISK_TRASH_SKINS = [
    ("P250 | Sand Dune", "consumer", 20),
    ("Glock-18 | Groundwater", "consumer", 45),
    ("MP9 | Sand Dashed", "consumer", 60),
    ("FAMAS | Colony", "consumer", 75),
    ("Galil AR | VariCamo", "consumer", 90),
    ("SG 553 | Waves Perforated", "consumer", 110),
    ("MAC-10 | Indigo", "consumer", 130),
    ("Nova | Predator", "consumer", 145),
    ("UMP-45 | Scorched", "consumer", 160),
    ("Five-SeveN | Forest Night", "consumer", 180),
]


def build_high_risk_items(expensive_items: list) -> list:
    exp_chance = 0.25
    total_exp_chance = exp_chance * len(expensive_items)
    rem_chance = max(1.0, 100.0 - total_exp_chance)
    per_trash = rem_chance / len(HIGH_RISK_TRASH_SKINS)

    items = []
    for name, rarity, price in HIGH_RISK_TRASH_SKINS:
        items.append({"name": name, "rarity": rarity, "price": price, "chance": round(per_trash, 4)})
    for it in expensive_items:
        items.append({**it, "chance": exp_chance})
    return items


# 14 кейсов в стиле Case-Battle с ценами в рублях и сбалансированными шансами
CASES = [
    {
        "id": "starter_scout",
        "name": "Разведка",
        "tag": "classic",
        "price": 220,
        "items": [
            {"name": "P250 | Sand Dune", "rarity": "consumer", "price": 20, "chance": 38.0},
            {"name": "Glock-18 | Groundwater", "rarity": "consumer", "price": 45, "chance": 29.0},
            {"name": "AK-47 | Safari Mesh", "rarity": "consumer", "price": 190, "chance": 17.5},
            {"name": "USP-S | Cortex", "rarity": "restricted", "price": 420, "chance": 9.5},
            {"name": "AK-47 | Slate", "rarity": "restricted", "price": 1450, "chance": 4.2},
            {"name": "AWP | Atheris", "rarity": "classified", "price": 1650, "chance": 1.8},
        ],
    },
    {
        "id": "battle_street",
        "name": "Уличный батл",
        "tag": "classic",
        "price": 550,
        "items": [
            {"name": "SSG 08 | Abyss", "rarity": "consumer", "price": 140, "chance": 35.0},
            {"name": "Glock-18 | Vogue", "rarity": "restricted", "price": 680, "chance": 28.0},
            {"name": "AK-47 | Slate", "rarity": "restricted", "price": 1450, "chance": 18.0},
            {"name": "AWP | Mortis", "rarity": "classified", "price": 1950, "chance": 11.0},
            {"name": "USP-S | Neo-Noir", "rarity": "classified", "price": 2400, "chance": 5.5},
            {"name": "AWP | Neo-Noir", "rarity": "classified", "price": 3800, "chance": 2.5},
        ],
    },
    {
        "id": "standard_ak",
        "name": "Калашников кейс",
        "tag": "classic",
        "price": 1250,
        "items": [
            {"name": "AK-47 | Safari Mesh", "rarity": "consumer", "price": 190, "chance": 33.0},
            {"name": "AK-47 | Slate", "rarity": "restricted", "price": 1450, "chance": 24.0},
            {"name": "AK-47 | Emerald Pinstripe", "rarity": "restricted", "price": 2300, "chance": 16.0},
            {"name": "AK-47 | Phantom Disruptor", "rarity": "classified", "price": 2900, "chance": 10.5},
            {"name": "AK-47 | Redline", "rarity": "classified", "price": 4600, "chance": 7.5},
            {"name": "AK-47 | Asiimov", "rarity": "covert", "price": 5400, "chance": 4.2},
            {"name": "AK-47 | Empress", "rarity": "covert", "price": 6900, "chance": 2.4},
            {"name": "AK-47 | Neon Rider", "rarity": "covert", "price": 8200, "chance": 1.4},
            {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 32000, "chance": 0.7},
            {"name": "AK-47 | Fire Serpent", "rarity": "covert", "price": 165000, "chance": 0.22},
            {"name": "AK-47 | Wild Lotus", "rarity": "covert", "price": 420000, "chance": 0.08},
        ],
    },
    {
        "id": "standard_awp",
        "name": "Снайперский кейс",
        "tag": "classic",
        "price": 1500,
        "items": [
            {"name": "SSG 08 | Abyss", "rarity": "consumer", "price": 140, "chance": 34.0},
            {"name": "SCAR-20 | Cyrex", "rarity": "restricted", "price": 520, "chance": 24.0},
            {"name": "AWP | Atheris", "rarity": "classified", "price": 1650, "chance": 17.0},
            {"name": "AWP | Mortis", "rarity": "classified", "price": 1950, "chance": 10.5},
            {"name": "AWP | Neo-Noir", "rarity": "classified", "price": 3800, "chance": 7.0},
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 8900, "chance": 4.2},
            {"name": "AWP | Wildfire", "rarity": "covert", "price": 11500, "chance": 2.0},
            {"name": "AWP | Lightning Strike", "rarity": "covert", "price": 48000, "chance": 0.9},
            {"name": "AWP | Desert Hydra", "rarity": "covert", "price": 190000, "chance": 0.3},
            {"name": "AWP | Dragon Lore", "rarity": "covert", "price": 780000, "chance": 0.1},
        ],
    },
    {
        "id": "standard_neon",
        "name": "Неоновый кейс",
        "tag": "classic",
        "price": 1150,
        "items": [
            {"name": "Glock-18 | Vogue", "rarity": "restricted", "price": 680, "chance": 37.0},
            {"name": "USP-S | Neo-Noir", "rarity": "classified", "price": 2400, "chance": 26.0},
            {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 4900, "chance": 18.0},
            {"name": "M4A4 | Temukau", "rarity": "covert", "price": 5600, "chance": 10.5},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500, "chance": 6.5},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 115000, "chance": 2.0},
        ],
    },
    {
        "id": "fifty_fifty_box",
        "name": "50/50 Контраст",
        "tag": "classic",
        "price": 1050,
        "items": [
            {"name": "P250 | Sand Dune", "rarity": "consumer", "price": 20, "chance": 48.0},
            {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 4900, "chance": 27.0},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500, "chance": 17.0},
            {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 155000, "chance": 8.0},
        ],
    },
    {
        "id": "cobalt_rush",
        "name": "Кобальт Раш",
        "tag": "classic",
        "price": 2400,
        "items": [
            {"name": "USP-S | Neo-Noir", "rarity": "classified", "price": 2400, "chance": 36.0},
            {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 4900, "chance": 26.0},
            {"name": "M4A4 | Temukau", "rarity": "covert", "price": 5600, "chance": 18.0},
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 8900, "chance": 11.0},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500, "chance": 6.5},
            {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 32000, "chance": 2.5},
        ],
    },
    {
        "id": "gold_syndicate",
        "name": "Золотой Синдикат",
        "tag": "classic",
        "price": 6800,
        "items": [
            {"name": "M4A4 | Temukau", "rarity": "covert", "price": 5600, "chance": 35.0},
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 8900, "chance": 27.0},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500, "chance": 17.0},
            {"name": "Falchion Knife | Slaughter", "rarity": "knife", "price": 24000, "chance": 10.5},
            {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 32000, "chance": 6.5},
            {"name": "Flip Knife | Tiger Tooth", "rarity": "knife", "price": 46000, "chance": 4.0},
        ],
    },
    {
        "id": "gloves_arena",
        "name": "Арена Перчаток",
        "tag": "classic",
        "price": 22000,
        "items": [
            {"name": "Falchion Knife | Slaughter", "rarity": "knife", "price": 24000, "chance": 34.0},
            {"name": "Flip Knife | Tiger Tooth", "rarity": "knife", "price": 46000, "chance": 26.0},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 115000, "chance": 18.0},
            {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 135000, "chance": 11.0},
            {"name": "Sport Gloves | Vice", "rarity": "knife", "price": 240000, "chance": 7.0},
            {"name": "Sport Gloves | Pandora's Box", "rarity": "knife", "price": 650000, "chance": 4.0},
        ],
    },
    {
        "id": "standard_knives",
        "name": "Ножевой вынос",
        "tag": "classic",
        "price": 18500,
        "items": [
            {"name": "Falchion Knife | Slaughter", "rarity": "knife", "price": 24000, "chance": 34.0},
            {"name": "Flip Knife | Tiger Tooth", "rarity": "knife", "price": 46000, "chance": 26.0},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 115000, "chance": 17.5},
            {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 135000, "chance": 11.0},
            {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 155000, "chance": 6.5},
            {"name": "Sport Gloves | Vice", "rarity": "knife", "price": 240000, "chance": 3.5},
            {"name": "Karambit | Gamma Doppler", "rarity": "knife", "price": 320000, "chance": 1.5},
        ],
    },
    {
        "id": "risk_500",
        "name": "Искра 500",
        "tag": "high_risk",
        "price": 500,
        "items": build_high_risk_items([
            {"name": "AWP | Atheris", "rarity": "classified", "price": 1650},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 115000},
        ]),
    },
    {
        "id": "risk_900",
        "name": "Импульс 900",
        "tag": "high_risk",
        "price": 900,
        "items": build_high_risk_items([
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 8900},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500},
            {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 155000},
        ]),
    },
    {
        "id": "risk_1500",
        "name": "Шторм 1500",
        "tag": "high_risk",
        "price": 1500,
        "items": build_high_risk_items([
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500},
            {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 32000},
            {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 135000},
        ]),
    },
    {
        "id": "risk_3000",
        "name": "Бездна 3000",
        "tag": "high_risk",
        "price": 3000,
        "items": build_high_risk_items([
            {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 32000},
            {"name": "Karambit | Gamma Doppler", "rarity": "knife", "price": 320000},
            {"name": "Sport Gloves | Pandora's Box", "rarity": "knife", "price": 650000},
        ]),
    },
]

UPGRADE_POOL = [
    {"name": "P250 | Sand Dune", "rarity": "consumer", "price": 20},
    {"name": "Glock-18 | Groundwater", "rarity": "consumer", "price": 45},
    {"name": "SSG 08 | Abyss", "rarity": "consumer", "price": 140},
    {"name": "AK-47 | Safari Mesh", "rarity": "consumer", "price": 190},
    {"name": "USP-S | Cortex", "rarity": "restricted", "price": 420},
    {"name": "Glock-18 | Vogue", "rarity": "restricted", "price": 680},
    {"name": "AK-47 | Slate", "rarity": "restricted", "price": 1450},
    {"name": "AWP | Atheris", "rarity": "classified", "price": 1650},
    {"name": "AWP | Mortis", "rarity": "classified", "price": 1950},
    {"name": "USP-S | Neo-Noir", "rarity": "classified", "price": 2400},
    {"name": "AWP | Neo-Noir", "rarity": "classified", "price": 3800},
    {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 4900},
    {"name": "M4A4 | Temukau", "rarity": "covert", "price": 5600},
    {"name": "AWP | Asiimov", "rarity": "covert", "price": 8900},
    {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 14500},
    {"name": "Falchion Knife | Slaughter", "rarity": "knife", "price": 24000},
    {"name": "AK-47 | Vulcan", "rarity": "covert", "price": 32000},
    {"name": "Flip Knife | Tiger Tooth", "rarity": "knife", "price": 46000},
    {"name": "Karambit | Doppler", "rarity": "knife", "price": 115000},
    {"name": "M9 Bayonet | Lore", "rarity": "knife", "price": 135000},
    {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 155000},
    {"name": "Sport Gloves | Vice", "rarity": "knife", "price": 240000},
    {"name": "Karambit | Gamma Doppler", "rarity": "knife", "price": 320000},
    {"name": "Sport Gloves | Pandora's Box", "rarity": "knife", "price": 650000},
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
            "referred_by": "",
            "referrals_count": 0,
            "referral_earned": 0.0,
            "daily_best_drop": {},
            "stats": {
                "opened_cases": 0,
                "upgrades_count": 0,
                "contracts_count": 0,
                "battles_count": 0,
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
    u.setdefault("referred_by", "")
    u.setdefault("referrals_count", 0)
    u.setdefault("referral_earned", 0.0)
    u.setdefault("daily_best_drop", {})
    st = u.setdefault("stats", {})
    st.setdefault("opened_cases", 0)
    st.setdefault("upgrades_count", 0)
    st.setdefault("contracts_count", 0)
    st.setdefault("battles_count", 0)
    st.setdefault("best_drop", None)
    return u


def register_best_drop(user: dict, item: dict, source_label: str) -> None:
    st = user["stats"]
    price = float(item.get("price", 0))
    current_best = st.get("best_drop")
    if not current_best or price >= float(current_best.get("price", 0)):
        st["best_drop"] = {
            "name": item.get("name"),
            "rarity": item.get("rarity"),
            "price": round(price, 2),
            "image": get_skin_image(item.get("name", "")),
            "source": source_label,
        }

    day = today_key()
    dbd = user.setdefault("daily_best_drop", {})
    cur_day_best = dbd.get(day)
    if not cur_day_best or price >= float(cur_day_best.get("price", 0)):
        dbd[day] = {
            "name": item.get("name"),
            "price": round(price, 2),
            "source": source_label,
        }
        # Оставляем записи только за последние 3 дня
        for k in list(dbd.keys()):
            if k < day and len(dbd) > 3:
                dbd.pop(k, None)


def get_daily_best_leaderboard() -> list[dict]:
    day = today_key()
    board = []
    for uid, u in DB.items():
        if not isinstance(u, dict):
            continue
        dbd = u.get("daily_best_drop") if isinstance(u.get("daily_best_drop"), dict) else {}
        entry = dbd.get(day)
        if entry and float(entry.get("price", 0)) > 0:
            board.append({
                "uid": uid,
                "nickname": u.get("nickname") or f"User_{uid[-4:]}",
                "skin_name": entry.get("name", ""),
                "price": round(float(entry.get("price", 0)), 2),
                "source": entry.get("source", ""),
                "opened_cases": int((u.get("stats") or {}).get("opened_cases", 0)),
            })
    board.sort(key=lambda x: x["price"], reverse=True)
    return board[:10]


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
    append_activity_log(inv_key, invited_user["nickname"], "referral", f"Реф от {inviter_user['nickname']} (+{REFERRAL_REWARD:.0f} ₽)")
    persist_all()
    return True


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
            raw_name = (s.get("name") or "").strip()
            img = s.get("image")
            if raw_name and isinstance(img, str) and img.startswith("http"):
                clean_key = raw_name.replace("★ ", "").replace("StatTrak™ ", "").strip().lower()
                for k in (raw_name.lower(), clean_key):
                    if k and k not in IMAGE_CACHE:
                        IMAGE_CACHE[k] = img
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
    base_rub = round(float(stars * STAR_RATE_RUB), 2)
    bonus_pct = 0
    applied_code = ""
    clean_code = (code_input or "").strip().upper()
    if clean_code:
        if clean_code != str(promo["code"]).upper():
            raise ValueError("Неверный или просроченный промокод")
        if str(uid) in promo.get("used_by", []):
            raise ValueError("Этот промокод уже активирован")
        bonus_pct = int(promo.get("bonus_pct", 10))
        applied_code = clean_code
    added_rub = round(base_rub * (1.0 + bonus_pct / 100.0), 2)
    return base_rub, bonus_pct, added_rub, applied_code


def build_admin_report_text(since_ts: int) -> str:
    rows = read_recent_activity(since_ts)
    total_opened = sum(int((u.get("stats") or {}).get("opened_cases", 0)) for u in DB.values() if isinstance(u, dict))
    total_users = len(DB)
    lb = get_daily_best_leaderboard()

    lines = [
        "📊 <b>ОТЧЁТ CASERR (раз в 20 часов)</b>",
        f"👥 Игроков в базе: <b>{total_users}</b>",
        f"📦 Всего открыто кейсов: <b>{total_opened}</b>",
        f"📝 Действий за период: <b>{len(rows)}</b>",
        "",
        "🏆 <b>ТОП ЛУЧШЕГО ДРОПА ЗА ДЕНЬ:</b>",
    ]
    if lb:
        for idx, item in enumerate(lb, 1):
            lines.append(
                f"{idx}. <b>{item['nickname']}</b> — {item['skin_name']} (<b>{item['price']:.0f} ₽</b>, кейсов: {item['opened_cases']})"
            )
    else:
        lines.append("Пока нет дропов за сегодня.")

    lines.append("")
    lines.append("🕒 <b>ПОСЛЕДНИЕ ДЕЙСТВИЯ ИГРОКОВ:</b>")
    if rows:
        for r in rows[-35:]:
            dt = datetime.fromtimestamp(int(r.get("ts", 0)), tz=timezone.utc).strftime("%H:%M")
            lines.append(f"[{dt}] <b>{r.get('nickname')}</b> ({r.get('uid')}): {r.get('details')}")
    else:
        lines.append("Активности за период не зафиксировано.")

    text = "\n".join(lines)
    return text[:4000]


async def send_admin_report_now(force_all_today: bool = False) -> bool:
    if not ADMIN_CHAT_ID:
        return False
    try:
        target_id = int(ADMIN_CHAT_ID)
    except ValueError:
        return False

    now = int(time.time())
    last_ts = int(META_STATE.get("last_admin_report_ts") or (now - ADMIN_REPORT_INTERVAL))
    since_ts = 0 if force_all_today else last_ts
    report_text = build_admin_report_text(since_ts)
    try:
        await bot.send_message(target_id, report_text, parse_mode="HTML")
        META_STATE["last_admin_report_ts"] = now
        persist_all()
        return True
    except Exception as e:
        logging.warning("Не удалось отправить отчёт админу: %s", e)
        return False


async def admin_report_scheduler() -> None:
    while True:
        await asyncio.sleep(300)
        now = int(time.time())
        last_ts = int(META_STATE.get("last_admin_report_ts") or now)
        if now - last_ts >= ADMIN_REPORT_INTERVAL:
            await send_admin_report_now(force_all_today=False)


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
        "stats": user["stats"],
        "leaderboard": get_daily_best_leaderboard(),
        "battles": BATTLES[:20],
        "cases": get_enriched_cases(),
        "upgrade_pool": get_enriched_upgrade_pool(),
        "modes": MODES_INFO,
        "star_rate": STAR_RATE_RUB,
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


async def handle_battles_list(request: web.Request) -> web.Response:
    return web.json_response({"battles": BATTLES[:20]})


async def handle_battle_create(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    case_id = str(data.get("case_id") or "")
    try:
        max_players = int(data.get("max_players", 2))
    except (TypeError, ValueError):
        max_players = 2
    max_players = 4 if max_players == 4 else 2

    user = get_user(uid, tg_nick)
    case = next((c for c in CASES if c["id"] == case_id), None)
    if not case:
        return web.json_response({"error": "Кейс не найден"}, status=400)

    price = float(case["price"])
    if float(user["balance"]) < price:
        return web.json_response({"error": f"Недостаточно средств (нужно {price:.0f} ₽)"}, status=400)

    user["balance"] = round(float(user["balance"]) - price, 2)
    user["stats"]["battles_count"] = int(user["stats"].get("battles_count", 0)) + 1

    won = pick_weighted(case["items"])
    drop = make_item_instance(won["name"], won["rarity"], won["price"], case["id"], case["name"])

    battle = {
        "id": f"battle_{int(time.time() * 1000)}_{random.randint(100, 999)}",
        "case_id": case["id"],
        "case_name": case["name"],
        "case_image": get_skin_image(case["items"][0]["name"]),
        "price": price,
        "max_players": max_players,
        "status": "waiting",
        "winner_uid": None,
        "winner_nick": None,
        "created_at": int(time.time()),
        "players": [
            {
                "uid": uid,
                "nickname": user["nickname"],
                "is_bot": False,
                "drop": drop,
                "total": round(float(drop["price"]), 2),
            }
        ],
    }
    BATTLES.insert(0, battle)
    del BATTLES[30:]

    append_activity_log(uid, user["nickname"], "battle_create", f"Создал батл ({case['name']}, {price:.0f} ₽), выпало {drop['name']} ({drop['price']:.0f} ₽)")
    persist_all()

    return web.json_response({
        "ok": True,
        "balance": user["balance"],
        "battle": battle,
        "battles": BATTLES[:20],
        "stats": user["stats"],
    })


async def handle_battle_join(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    battle_id = str(data.get("battle_id") or "")
    fill_bots = bool(data.get("fill_bots", False))

    battle = next((b for b in BATTLES if str(b.get("id")) == battle_id), None)
    if not battle:
        return web.json_response({"error": "Батл не найден"}, status=404)
    if battle.get("status") == "finished":
        return web.json_response({"error": "Батл уже завершён"}, status=400)

    case = next((c for c in CASES if c["id"] == battle.get("case_id")), CASES[0])
    price = float(battle.get("price", case["price"]))
    max_players = int(battle.get("max_players", 2))
    players = battle.setdefault("players", [])

    if not fill_bots:
        user = get_user(uid, tg_nick)
        if any(str(p.get("uid")) == uid for p in players):
            return web.json_response({"error": "Ты уже участвуешь в этом батле"}, status=400)
        if len(players) >= max_players:
            return web.json_response({"error": "Места в батле заняты"}, status=400)
        if float(user["balance"]) < price:
            return web.json_response({"error": f"Недостаточно средств (нужно {price:.0f} ₽)"}, status=400)

        user["balance"] = round(float(user["balance"]) - price, 2)
        user["stats"]["battles_count"] = int(user["stats"].get("battles_count", 0)) + 1
        won = pick_weighted(case["items"])
        drop = make_item_instance(won["name"], won["rarity"], won["price"], case["id"], case["name"])
        players.append({
            "uid": uid,
            "nickname": user["nickname"],
            "is_bot": False,
            "drop": drop,
            "total": round(float(drop["price"]), 2),
        })
        append_activity_log(uid, user["nickname"], "battle_join", f"Вошёл в батл {case['name']}, выпало {drop['name']} ({drop['price']:.0f} ₽)")

    bot_names = ["SniperBot", "CaseHunter", "AwpMaster", "RushB_Pro"]
    while len(players) < max_players:
        b_idx = len(players) + 1
        b_won = pick_weighted(case["items"])
        b_drop = make_item_instance(b_won["name"], b_won["rarity"], b_won["price"], case["id"], case["name"])
        players.append({
            "uid": f"bot_{b_idx}_{random.randint(10, 99)}",
            "nickname": random.choice(bot_names),
            "is_bot": True,
            "drop": b_drop,
            "total": round(float(b_drop["price"]), 2),
        })

    winner = max(players, key=lambda p: float(p.get("total", 0)))
    battle["status"] = "finished"
    battle["winner_uid"] = winner["uid"]
    battle["winner_nick"] = winner["nickname"]

    # Победитель забирает все выбитые предметы участников
    won_balance_out = None
    won_inv_out = None
    for p in players:
        p_drop = p.get("drop")
        if p_drop:
            if not winner.get("is_bot") and str(winner.get("uid")) in DB:
                w_user = get_user(str(winner["uid"]))
                w_user["inventory"].append(dict(p_drop))
                register_best_drop(w_user, p_drop, f"Батл: {case['name']}")
            if not p.get("is_bot") and str(p.get("uid")) in DB:
                p_user = get_user(str(p["uid"]))
                register_best_drop(p_user, p_drop, f"Батл: {case['name']}")
                push_real_live_drop(p_user["nickname"], p_drop["name"], p_drop["rarity"], p_drop["price"], case["id"], f"Батл • {case['name']}")

    if not winner.get("is_bot") and str(winner.get("uid")) in DB:
        w_user = get_user(str(winner["uid"]))
        append_activity_log(str(winner["uid"]), w_user["nickname"], "battle_win", f"Победил в батле {case['name']}, забрал {len(players)} скинов")

    if uid in DB:
        cur_u = get_user(uid)
        won_balance_out = cur_u["balance"]
        won_inv_out = cur_u["inventory"]

    persist_all()
    return web.json_response({
        "ok": True,
        "battle": battle,
        "battles": BATTLES[:20],
        "balance": won_balance_out,
        "inventory": won_inv_out,
        "leaderboard": get_daily_best_leaderboard(),
    })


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
    append_activity_log(uid, user["nickname"], "free_topup", f"Бесплатное пополнение +{FREE_TOPUP_AMOUNT:.0f} ₽")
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
        "bonus_pct": int(promo.get("bonus_pct", 10)),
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

    if not uid.isdigit():
        return web.json_response({"error": "Оплата Telegram Stars доступна только при входе из аккаунта Telegram"}, status=400)

    numeric_chat_id = int(uid)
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
    desc_parts = [f"Оплата {stars} Telegram Stars (1 ★ = {STAR_RATE_RUB:.0f} ₽ = {base_rub:.0f} ₽)"]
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


async def handle_open(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    case_id = data.get("case_id")

    try:
        count = int(data.get("count", 1))
    except (TypeError, ValueError):
        count = 1
    count = max(1, min(10, count))

    user = get_user(uid, tg_nick)
    case = next((c for c in CASES if c["id"] == case_id), None)
    if not case:
        return web.json_response({"error": "Кейс не найден"}, status=400)

    total_cost = round(float(case["price"]) * count, 2)
    if float(user["balance"]) < total_cost:
        return web.json_response({"error": f"Недостаточно средств (нужно {total_cost:.0f} ₽)"}, status=400)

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

    drop_names = ", ".join(f"{d['name']} ({d['price']:.0f} ₽)" for d in drops[:5])
    append_activity_log(uid, user["nickname"], "open_case", f"Открыл {count}x «{case['name']}» за {total_cost:.0f} ₽ -> {drop_names}")
    persist_all()

    return web.json_response({
        "balance": user["balance"],
        "drop": drops[0],
        "drops": drops,
        "roulette": roulettes[0],
        "roulettes": roulettes,
        "inventory": user["inventory"],
        "stats": user["stats"],
        "leaderboard": get_daily_best_leaderboard(),
        "quest_opens": user["quest_opens"],
        "quest_claimed": user["quest_claimed"],
        "live_feed": LIVE_FEED[:25],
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
        return web.json_response({
            "error": "Предмет для апгрейда не найден",
            "code": "ITEM_NOT_FOUND",
            "inventory": user["inventory"],
            "balance": user["balance"],
        }, status=404)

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
    raw_chance = (input_value / target_price) * 0.82 * 100.0
    chance = round(max(0.5, min(80.0, raw_chance)), 1)

    roll = round(random.uniform(0.5, 99.5), 1)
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
        append_activity_log(uid, user["nickname"], "upgrade_win", f"Апгрейд УСПЕХ ({chance}%): {source_item['name']} -> {won_item['name']} ({won_item['price']:.0f} ₽)")
    else:
        append_activity_log(uid, user["nickname"], "upgrade_fail", f"Апгрейд НЕУДАЧА ({chance}%, ролл {roll}%): сгорел {source_item['name']}")

    persist_all()
    return web.json_response({
        "success": success,
        "chance": chance,
        "roll": roll,
        "won_item": won_item,
        "balance": user["balance"],
        "inventory": user["inventory"],
        "stats": user["stats"],
        "leaderboard": get_daily_best_leaderboard(),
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

    # Диапазон дропа 0.55x — 2.15x от суммы входа с частым шансом окупа
    min_out = max(1.0, round(total_in * 0.55, 2))
    max_out = max(min_out + 1.0, round(total_in * 2.15, 2))
    if random.random() < 0.52:
        out_price = round(random.uniform(min(max_out, total_in * 0.98), max_out), 2)
    else:
        out_price = round(random.uniform(min_out, max(min_out + 0.5, total_in * 1.15)), 2)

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
    append_activity_log(uid, user["nickname"], "contract", f"Контракт вход {total_in:.0f} ₽ -> {crafted['name']} ({crafted['price']:.0f} ₽)")
    persist_all()

    return web.json_response({
        "crafted": crafted,
        "total_in": round(total_in, 2),
        "range_min": min_out,
        "range_max": max_out,
        "balance": user["balance"],
        "inventory": user["inventory"],
        "stats": user["stats"],
        "leaderboard": get_daily_best_leaderboard(),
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
        return web.json_response({"balance": user["balance"], "inventory": user["inventory"]})
    sold = user["inventory"].pop(idx)
    sold_price = float(sold.get("price", 0))
    user["balance"] = round(float(user["balance"]) + sold_price, 2)
    append_activity_log(uid, user["nickname"], "sell", f"Продал {sold.get('name')} за {sold_price:.0f} ₽")
    persist_all()
    return web.json_response({"balance": user["balance"], "inventory": user["inventory"]})


async def handle_sell_all(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    tg_nick = str(data.get("username") or "")
    user = get_user(uid, tg_nick)
    cnt = len(user["inventory"])
    total = sum(float(it.get("price", 0)) for it in user["inventory"])
    user["inventory"] = []
    user["balance"] = round(float(user["balance"]) + total, 2)
    if cnt > 0:
        append_activity_log(uid, user["nickname"], "sell_all", f"Продал весь инвентарь ({cnt} шт.) на {total:.0f} ₽")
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
    append_activity_log(uid, user["nickname"], "bonus", "Получил бонус +200 ₽")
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
    app.router.add_get("/api/battles", handle_battles_list)
    app.router.add_post("/api/battle/create", handle_battle_create)
    app.router.add_post("/api/battle/join", handle_battle_join)
    app.router.add_post("/api/open", handle_open)
    app.router.add_post("/api/upgrade", handle_upgrade)
    app.router.add_post("/api/contract", handle_contract)
    app.router.add_post("/api/sell", handle_sell)
    app.router.add_post("/api/sell_all", handle_sell_all)
    app.router.add_post("/api/bonus", handle_bonus)
    app.router.add_post("/api/free_topup", handle_free_topup)
    app.router.add_post("/api/promo_check", handle_promo_check)
    app.router.add_post("/api/stars_invoice_link", handle_stars_invoice_link)
    return app


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)


START_TEXT = (
    "🔫 <b>CASERR</b>\n\n"
    "Крути кейсы, участвуй в батлах и забирай редкий лут в мини-приложении.\n\n"
    "🏆 <b>Ежедневный квест</b> — открой 3 кейса и забери бонус\n"
    "⚔️ <b>Батлы кейсов</b> — соревнуйся с игроками и забирай весь дроп\n"
    "⚡ <b>Высокий риск</b> — кейсы с шансом на крупный вынос\n"
    "🤝 <b>Рефералы</b> — +1000 ₽ за каждого приглашённого друга\n\n"
    "Погнали!"
)


def build_start_keyboard(selected_mode: str | None = None) -> InlineKeyboardMarkup:
    base_url = get_public_url()
    app_url = f"{base_url}?mode={selected_mode}" if selected_mode else base_url
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎰 Открыть CASERR", web_app=WebAppInfo(url=app_url))],
        [
            InlineKeyboardButton(text="🏆 Квест дня", callback_data="mode:quest"),
            InlineKeyboardButton(text="⚡ Высокий риск", callback_data="mode:high_risk"),
        ],
        [InlineKeyboardButton(text="💳 Пополнить за ★", callback_data="stars_menu")],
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

    desc = f"Оплата {stars} ★ (1 ★ = {STAR_RATE_RUB:.0f} ₽ = {base_rub:.0f} ₽)"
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


@router.message(Command("admin_report"))
async def cmd_admin_report(message: Message) -> None:
    if not ADMIN_CHAT_ID or str(message.from_user.id) != str(ADMIN_CHAT_ID):
        return
    await send_admin_report_now(force_all_today=True)


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject | None = None) -> None:
    uid = str(message.from_user.id)
    tg_nick = message.from_user.username or message.from_user.first_name or ""
    created_flag: list[bool] = []
    u = get_user(uid, tg_nick, created_flag)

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

    if created_flag and created_flag[0]:
        append_activity_log(uid, u["nickname"], "start", "Новый игрок запустил бота")
        persist_all()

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
        f"⭐ <b>Пополнение за Telegram Stars</b>\nКурс: <b>1 звезда = {STAR_RATE_RUB:.0f} ₽</b>. Выбери пакет:",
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

    if not inv or inv.get("paid"):
        await message.answer("⚠️ Этот платёж уже был учтён ранее.")
        return

    uid = str(message.from_user.id)
    if str(inv.get("uid")) != uid:
        await message.answer("⚠️ Счёт принадлежит другому аккаунту.")
        return

    tg_nick = message.from_user.username or message.from_user.first_name or ""
    user = get_user(uid, tg_nick)

    inv["paid"] = True
    inv["paid_at"] = int(time.time())
    added_rub = float(inv.get("added_rub", sp.total_amount * STAR_RATE_RUB))
    promo_code = inv.get("promo_code")
    if promo_code:
        promo = ensure_promo_active()
        if str(promo.get("code", "")).upper() == str(promo_code).upper() and uid not in promo.get("used_by", []):
            promo.setdefault("used_by", []).append(uid)

    user["balance"] = round(float(user["balance"]) + added_rub, 2)
    append_activity_log(uid, user["nickname"], "stars_pay", f"Оплатил {sp.total_amount} ★ -> +{added_rub:.0f} ₽")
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
    logging.info("HTTP-сервер запущен на 0.0.0.0:%s, DATA_DIR=%s, bot=@%s", PORT, DATA_DIR, BOT_USERNAME)

    asyncio.create_task(background_fetch_images())
    asyncio.create_task(admin_report_scheduler())

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
