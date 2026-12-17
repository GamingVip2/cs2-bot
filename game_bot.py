import asyncio
import json
import logging
import os
import random
import time
import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
PORT = int(os.getenv("PORT", "8080"))
DB_FILE = "game_db.json"
CACHE_FILE = "cs2_images_cache.json"

DEFAULT_IMG = "https://community.cloudflare.steamstatic.com/economy/image/-9a81dlWLwJ2UUGcVs_nsVtzdOEdtWwKGZZLQHTxDZ7I56KU0Zwwo4NUX4oFJZEHLbXH5ApeO4YmlhxYQknCRvCo04DEVlxkKgpot7H1far1wsLWYS4_4N27iIGCwvLwOq7cqWdQ-sJ02rDH89ytjFHg_hY5aj73ctOQe1c4Zl6F-wK9w-3rg5Dp7ZvKyiFi7yEl5n_fzRaxnElSLrsx0q6J"

if not BOT_TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN! Добавь её в переменные окружения хостинга.")


def get_public_url() -> str:
    env_url = (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
    if env_url:
        return env_url
    return f"http://127.0.0.1:{PORT}"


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
        if k != "users" and isinstance(v, dict):
            users[str(k)] = v
    return users


DB = normalize_db(load_json_safe(DB_FILE, {}))
IMAGE_CACHE = {str(k).lower(): v for k, v in load_json_safe(CACHE_FILE, {}).items() if isinstance(v, str)}


def get_user(uid) -> dict:
    key = str(uid)
    if key not in DB:
        DB[key] = {
            "balance": 500.0,
            "inventory": [],
            "last_bonus": 0,
        }
        save_json_atomic(DB_FILE, DB)
    u = DB[key]
    u.setdefault("balance", 500.0)
    u.setdefault("inventory", [])
    u.setdefault("last_bonus", 0)
    return u


def get_skin_image(name: str) -> str:
    if not name:
        return DEFAULT_IMG
    return IMAGE_CACHE.get(name.strip().lower(), DEFAULT_IMG)


CASES = [
    {
        "id": "starter",
        "name": "Стартовый кейс",
        "price": 100,
        "items": [
            {"name": "P250 | Sand Dune", "rarity": "consumer", "price": 15, "chance": 45},
            {"name": "AK-47 | Slate", "rarity": "restricted", "price": 140, "chance": 30},
            {"name": "AWP | Atheris", "rarity": "classified", "price": 260, "chance": 17},
            {"name": "AK-47 | Inheritance", "rarity": "covert", "price": 950, "chance": 7},
            {"name": "Karambit | Doppler", "rarity": "knife", "price": 3200, "chance": 1},
        ],
    },
    {
        "id": "danger",
        "name": "Опасный кейс",
        "price": 350,
        "items": [
            {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 220, "chance": 40},
            {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 820, "chance": 30},
            {"name": "AWP | Asiimov", "rarity": "covert", "price": 1150, "chance": 19},
            {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 4500, "chance": 11},
        ],
    },
]

UPGRADE_POOL = [
    {"name": "AK-47 | Slate", "rarity": "restricted", "price": 140},
    {"name": "MP9 | Starlight Protector", "rarity": "classified", "price": 220},
    {"name": "AWP | Atheris", "rarity": "classified", "price": 260},
    {"name": "M4A1-S | Printstream", "rarity": "covert", "price": 820},
    {"name": "AK-47 | Inheritance", "rarity": "covert", "price": 950},
    {"name": "AWP | Asiimov", "rarity": "covert", "price": 1150},
    {"name": "Karambit | Doppler", "rarity": "knife", "price": 3200},
    {"name": "Butterfly Knife | Fade", "rarity": "knife", "price": 4500},
]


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
            if name and img and name not in IMAGE_CACHE:
                IMAGE_CACHE[name] = img
                updated += 1
        if updated:
            save_json_atomic(CACHE_FILE, IMAGE_CACHE)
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


def make_item_instance(name: str, rarity: str, price: float) -> dict:
    return {
        "id": f"{int(time.time() * 1000)}_{random.randint(100, 999)}",
        "name": name,
        "rarity": rarity,
        "price": round(float(price), 2),
        "image": get_skin_image(name),
    }


async def handle_index(request: web.Request) -> web.Response:
    if os.path.exists("index.html"):
        return web.FileResponse("index.html")
    return web.Response(text="index.html not found", status=404)


async def handle_state(request: web.Request) -> web.Response:
    uid = request.query.get("uid", "guest")
    user = get_user(uid)
    return web.json_response({
        "uid": str(uid),
        "balance": round(float(user["balance"]), 2),
        "inventory": user["inventory"],
        "last_bonus": user["last_bonus"],
        "cases": get_enriched_cases(),
        "upgrade_pool": get_enriched_upgrade_pool(),
    })


async def handle_open(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    case_id = data.get("case_id")
    user = get_user(uid)
    case = next((c for c in CASES if c["id"] == case_id), None)
    if not case:
        return web.json_response({"error": "Кейс не найден"}, status=400)
    if user["balance"] < case["price"]:
        return web.json_response({"error": "Недостаточно средств"}, status=400)

    user["balance"] = round(float(user["balance"]) - case["price"], 2)
    won = pick_weighted(case["items"])
    drop = make_item_instance(won["name"], won["rarity"], won["price"])
    user["inventory"].append(drop)
    save_json_atomic(DB_FILE, DB)

    roulette = []
    for _ in range(30):
        it = pick_weighted(case["items"])
        roulette.append({
            "name": it["name"],
            "rarity": it["rarity"],
            "price": it["price"],
            "image": get_skin_image(it["name"]),
        })
    roulette[24] = dict(drop)

    return web.json_response({
        "balance": user["balance"],
        "drop": drop,
        "roulette": roulette,
        "inventory": user["inventory"],
    })


async def handle_upgrade(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    item_id = data.get("item_id")
    target_name = data.get("target_name")
    extra_cash = max(0.0, float(data.get("extra_cash", 0) or 0))

    user = get_user(uid)
    idx = next((i for i, it in enumerate(user["inventory"]) if it.get("id") == item_id), None)
    if idx is None:
        return web.json_response({"error": "Предмет для апгрейда не найден"}, status=404)

    target = next((t for t in UPGRADE_POOL if t["name"] == target_name), None)
    if not target:
        return web.json_response({"error": "Целевой предмет не найден"}, status=400)

    if user["balance"] < extra_cash:
        return web.json_response({"error": "Недостаточно баланса для доплаты"}, status=400)

    source_item = user["inventory"].pop(idx)
    user["balance"] = round(float(user["balance"]) - extra_cash, 2)

    input_value = float(source_item.get("price", 0)) + extra_cash
    target_price = max(1.0, float(target["price"]))
    raw_chance = (input_value / target_price) * 0.85 * 100.0
    chance = round(max(5.0, min(80.0, raw_chance)), 1)

    roll = random.uniform(0, 100.0)
    success = roll <= chance

    won_item = None
    if success:
        won_item = make_item_instance(target["name"], target["rarity"], target["price"])
        user["inventory"].append(won_item)

    save_json_atomic(DB_FILE, DB)
    return web.json_response({
        "success": success,
        "chance": chance,
        "roll": round(roll, 1),
        "won_item": won_item,
        "balance": user["balance"],
        "inventory": user["inventory"],
    })


async def handle_contract(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    item_ids = data.get("item_ids") or []
    if not isinstance(item_ids, list) or not (3 <= len(item_ids) <= 10):
        return web.json_response({"error": "Выбери от 3 до 10 предметов"}, status=400)

    user = get_user(uid)
    id_to_indices = {}
    for idx, it in enumerate(user["inventory"]):
        id_to_indices.setdefault(it.get("id"), []).append(idx)

    chosen_indices = []
    for iid in item_ids:
        if not id_to_indices.get(iid):
            return web.json_response({"error": "Один из предметов не найден в инвентаре"}, status=400)
        chosen_indices.append(id_to_indices[iid].pop(0))

    chosen_set = set(chosen_indices)
    total_in = 0.0
    new_inv = []
    for idx, it in enumerate(user["inventory"]):
        if idx in chosen_set:
            total_in += float(it.get("price", 0))
        else:
            new_inv.append(it)

    user["inventory"] = new_inv
    multiplier = random.uniform(0.5, 2.2)
    out_price = max(10.0, round(total_in * multiplier, 2))

    closest = min(UPGRADE_POOL, key=lambda x: abs(float(x["price"]) - out_price))
    crafted = make_item_instance(closest["name"], closest["rarity"], out_price)
    user["inventory"].append(crafted)
    save_json_atomic(DB_FILE, DB)

    return web.json_response({
        "crafted": crafted,
        "total_in": round(total_in, 2),
        "balance": user["balance"],
        "inventory": user["inventory"],
    })


async def handle_sell(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    item_id = data.get("item_id")
    user = get_user(uid)
    idx = next((i for i, it in enumerate(user["inventory"]) if it.get("id") == item_id), None)
    if idx is None:
        return web.json_response({"error": "Предмет не найден"}, status=404)
    sold = user["inventory"].pop(idx)
    user["balance"] = round(float(user["balance"]) + float(sold.get("price", 0)), 2)
    save_json_atomic(DB_FILE, DB)
    return web.json_response({"balance": user["balance"], "inventory": user["inventory"]})


async def handle_sell_all(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    user = get_user(uid)
    total = sum(float(it.get("price", 0)) for it in user["inventory"])
    user["inventory"] = []
    user["balance"] = round(float(user["balance"]) + total, 2)
    save_json_atomic(DB_FILE, DB)
    return web.json_response({"balance": user["balance"], "inventory": user["inventory"], "sold_sum": round(total, 2)})


async def handle_bonus(request: web.Request) -> web.Response:
    data = await request.json()
    uid = str(data.get("uid", "guest"))
    user = get_user(uid)
    now = int(time.time())
    cooldown = 86400
    left = cooldown - (now - int(user.get("last_bonus", 0)))
    if left > 0:
        return web.json_response({"error": "Бонус ещё не готов", "left": left}, status=400)
    user["last_bonus"] = now
    user["balance"] = round(float(user["balance"]) + 200.0, 2)
    save_json_atomic(DB_FILE, DB)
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
    app.router.add_post("/api/open", handle_open)
    app.router.add_post("/api/upgrade", handle_upgrade)
    app.router.add_post("/api/contract", handle_contract)
    app.router.add_post("/api/sell", handle_sell)
    app.router.add_post("/api/sell_all", handle_sell_all)
    app.router.add_post("/api/bonus", handle_bonus)
    return app


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    url = get_public_url()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть кейсы", web_app=WebAppInfo(url=url))]
    ])
    await message.answer(
        "Привет! Запускай мини-приложение и крути кейсы:",
        reply_markup=kb,
    )


async def main() -> None:
    app = create_web_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info("HTTP-сервер запущен на 0.0.0.0:%s, URL=%s", PORT, get_public_url())

    asyncio.create_task(background_fetch_images())

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
