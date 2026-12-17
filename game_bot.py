
import json
import os
import random
import time
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

SAVE_FILE = "caserr_save.json"
BONUS_AMOUNT = 200
BONUS_COOLDOWN_SEC = 24 * 60 * 60
FREE_TOPUP_AMOUNT = 250
FREE_TOPUP_COOLDOWN_SEC = 20 * 60


@dataclass
class Skin:
    id: str
    name: str
    price: int
    rarity: str
    weight: float = 1.0


@dataclass
class InventoryItem:
    uid: str
    id: str
    name: str
    price: int
    rarity: str


@dataclass
class Case:
    id: str
    name: str
    price: int
    description: str
    items: List[Skin]
    is_all_in: bool = False


TRASH_SKINS: List[Skin] = [
    Skin("p250_sand", "P250 | Sand Dune", 2, "Ширпотреб", 83.25),
    Skin("glock_ground", "Glock-18 | Groundwater", 4, "Ширпотреб", 83.25),
    Skin("sg_waves", "SG 553 | Waves Perforated", 6, "Ширпотреб", 83.25),
    Skin("mac10_indigo", "MAC-10 | Indigo", 8, "Ширпотреб", 83.25),
    Skin("mp9_sand", "MP9 | Sand Dashed", 5, "Ширпотреб", 83.25),
    Skin("galil_varicamo", "Galil AR | VariCamo", 9, "Ширпотреб", 83.25),
    Skin("famas_colony", "FAMAS | Colony", 7, "Ширпотреб", 83.25),
    Skin("nova_walnut", "Nova | Walnut", 6, "Ширпотреб", 83.25),
    Skin("cz75_tuxedo", "CZ75-Auto | Tuxedo", 11, "Ширпотреб", 83.25),
    Skin("ump_indigo", "UMP-45 | Indigo", 8, "Ширпотреб", 83.25),
    Skin("dual_briar", "Dual Berettas | Briar", 5, "Ширпотреб", 83.25),
    Skin("sawed_forest", "Sawed-Off | Forest DDPAT", 7, "Ширпотреб", 83.25),
]

ALL_AK_SKINS: List[Skin] = [
    Skin("ak_safari", "AK-47 | Safari Mesh", 45, "Ширпотреб", 34.0),
    Skin("ak_slate", "AK-47 | Slate", 320, "Армейское", 28.0),
    Skin("ak_ice_coaled", "AK-47 | Ice Coaled", 540, "Армейское", 22.0),
    Skin("ak_phantom", "AK-47 | Phantom Disruptor", 680, "Запрещённое", 18.0),
    Skin("ak_redline", "AK-47 | Redline", 750, "Запрещённое", 15.0),
    Skin("ak_asiimov", "AK-47 | Asiimov", 1450, "Засекреченное", 9.0),
    Skin("ak_neon_rider", "AK-47 | Neon Rider", 1890, "Засекреченное", 7.0),
    Skin("ak_bloodsport", "AK-47 | Bloodsport", 2400, "Тайное", 4.5),
    Skin("ak_vulcan", "AK-47 | Vulcan", 3100, "Тайное", 3.5),
    Skin("ak_inheritance", "AK-47 | Inheritance", 3900, "Тайное", 2.5),
    Skin("ak_wild_lotus", "AK-47 | Wild Lotus", 14500, "Редкое", 1.2),
]

ALL_SNIPER_SKINS: List[Skin] = [
    Skin("scar_grotto", "SCAR-20 | Grotto", 40, "Ширпотреб", 32.0),
    Skin("ssg_abyss", "SSG 08 | Abyss", 55, "Ширпотреб", 29.0),
    Skin("g3sg1_flux", "G3SG1 | Flux", 180, "Армейское", 24.0),
    Skin("awp_mortis", "AWP | Mortis", 490, "Армейское", 19.0),
    Skin("ssg_dragonfire", "SSG 08 | Dragonfire", 620, "Запрещённое", 15.0),
    Skin("ssg_bloodshot", "SSG 08 | Bloodshot", 790, "Запрещённое", 12.0),
    Skin("awp_neo_noir", "AWP | Neo-Noir", 1150, "Засекреченное", 8.0),
    Skin("awp_hyper_beast", "AWP | Hyper Beast", 1650, "Засекреченное", 6.0),
    Skin("awp_containment", "AWP | Containment Breach", 2950, "Тайное", 3.5),
    Skin("awp_asiimov", "AWP | Asiimov", 3600, "Тайное", 2.8),
    Skin("awp_gungnir", "AWP | Gungnir", 17200, "Редкое", 0.9),
    Skin("awp_dragon_lore", "AWP | Dragon Lore", 18500, "Редкое", 0.8),
]

DIVERSE_SKINS: List[Skin] = [
    Skin("usp_cortex", "USP-S | Cortex", 190, "Армейское", 8.0),
    Skin("m4a1_decimator", "M4A1-S | Decimator", 420, "Армейское", 7.0),
    Skin("deagle_code_red", "Desert Eagle | Code Red", 980, "Засекреченное", 4.5),
    Skin("m4a4_temukau", "M4A4 | Temukau", 1380, "Засекреченное", 3.5),
    Skin("usp_kill_confirmed", "USP-S | Kill Confirmed", 2250, "Тайное", 2.5),
    Skin("m4a1_printstream", "M4A1-S | Printstream", 4200, "Тайное", 1.5),
    Skin("knife_karambit", "Karambit | Gamma Doppler", 9500, "Редкое", 0.6),
    Skin("knife_butterfly", "Butterfly Knife | Fade", 13800, "Редкое", 0.45),
    Skin("gloves_pandora", "Sport Gloves | Pandora's Box", 15500, "Редкое", 0.35),
]

ALL_CATALOG: List[Skin] = [
    *TRASH_SKINS,
    *ALL_AK_SKINS,
    *ALL_SNIPER_SKINS,
    *DIVERSE_SKINS,
]

CASES: List[Case] = [
    Case(
        id="ak_case",
        name="Калашников кейс",
        price=600,
        description="Все калаши из CS: от Safari Mesh до Wild Lotus",
        items=ALL_AK_SKINS,
    ),
    Case(
        id="sniper_case",
        name="Снайперский кейс",
        price=750,
        description="Все снайперские винтовки CS: AWP, SSG 08, SCAR-20, G3SG1",
        items=ALL_SNIPER_SKINS,
    ),
    Case(
        id="street_mix",
        name="Уличный микс",
        price=250,
        description="Разнообразный дроп: пистолеты, винтовки, мусор и редкие шансы",
        items=[
            Skin(s.id, s.name, s.price, s.rarity, 8.5) for s in TRASH_SKINS[:10]
        ] + [
            Skin("usp_cortex", "USP-S | Cortex", 190, "Армейское", 6.0),
            Skin("m4a1_decimator", "M4A1-S | Decimator", 420, "Армейское", 6.0),
            Skin("deagle_code_red", "Desert Eagle | Code Red", 980, "Засекреченное", 3.5),
            Skin("usp_kill_confirmed", "USP-S | Kill Confirmed", 2250, "Тайное", 2.0),
            Skin("knife_karambit", "Karambit | Gamma Doppler", 9500, "Редкое", 0.5),
        ],
    ),
    Case(
        id="elite_arsenal",
        name="Элитный арсенал",
        price=1200,
        description="Насыщенный пул скинов с шансом на топовые M4, USP и ножи",
        items=[
            Skin(s.id, s.name, s.price, s.rarity, 5.0) for s in TRASH_SKINS[:10]
        ] + [
            Skin("m4a1_decimator", "M4A1-S | Decimator", 420, "Армейское", 14.0),
            Skin("deagle_code_red", "Desert Eagle | Code Red", 980, "Засекреченное", 12.0),
            Skin("m4a4_temukau", "M4A4 | Temukau", 1380, "Засекреченное", 10.0),
            Skin("usp_kill_confirmed", "USP-S | Kill Confirmed", 2250, "Тайное", 7.0),
            Skin("m4a1_printstream", "M4A1-S | Printstream", 4200, "Тайное", 5.0),
            Skin("knife_karambit", "Karambit | Gamma Doppler", 9500, "Редкое", 2.2),
            Skin("knife_butterfly", "Butterfly Knife | Fade", 13800, "Редкое", 1.8),
            Skin("gloves_pandora", "Sport Gloves | Pandora's Box", 15500, "Редкое", 1.5),
        ],
    ),
    Case(
        id="all_in",
        name="Ва-банк",
        price=500,
        description="Попытай удачу! Может именно ты окажешься самым везучим и выбьешь дорогой дроп",
        items=TRASH_SKINS + [
            Skin("ak_slate", "AK-47 | Slate", 320, "Армейское", 0.35),
            Skin("usp_kill_confirmed", "USP-S | Kill Confirmed", 2250, "Тайное", 0.25),
            Skin("ak_vulcan", "AK-47 | Vulcan", 3100, "Тайное", 0.20),
            Skin("knife_karambit", "Karambit | Gamma Doppler", 9500, "Редкое", 0.12),
            Skin("gloves_pandora", "Sport Gloves | Pandora's Box", 15500, "Редкое", 0.05),
            Skin("awp_dragon_lore", "AWP | Dragon Lore", 18500, "Редкое", 0.03),
        ],
        is_all_in=True,
    ),
]


def format_duration(seconds: float) -> str:
    sec = max(0, int(seconds))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h}ч {m:02d}м {s:02d}с"
    return f"{m:02d}м {s:02d}с"


class CaserrGame:
    def __init__(self):
        self.balance: int = 1000
        self.inventory: List[InventoryItem] = [
            InventoryItem("init_1", TRASH_SKINS[0].id, TRASH_SKINS[0].name, TRASH_SKINS[0].price, TRASH_SKINS[0].rarity),
            InventoryItem("init_2", TRASH_SKINS[1].id, TRASH_SKINS[1].name, TRASH_SKINS[1].price, TRASH_SKINS[1].rarity),
            InventoryItem("init_3", TRASH_SKINS[2].id, TRASH_SKINS[2].name, TRASH_SKINS[2].price, TRASH_SKINS[2].rarity),
            InventoryItem("init_4", ALL_AK_SKINS[1].id, ALL_AK_SKINS[1].name, ALL_AK_SKINS[1].price, ALL_AK_SKINS[1].rarity),
        ]
        self.last_bonus_at: float = 0.0
        self.last_free_topup_at: float = 0.0
        self._counter: int = 0
        self.load_game()

    def _next_uid(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{int(time.time() * 1000)}_{self._counter}_{random.randint(100, 999)}"

    def save_game(self) -> None:
        payload = {
            "balance": self.balance,
            "inventory": [asdict(item) for item in self.inventory],
            "last_bonus_at": self.last_bonus_at,
            "last_free_topup_at": self.last_free_topup_at,
        }
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def load_game(self) -> None:
        if not os.path.exists(SAVE_FILE):
            return
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.balance = int(data.get("balance", 1000))
            self.inventory = [InventoryItem(**raw) for raw in data.get("inventory", [])]
            self.last_bonus_at = float(data.get("last_bonus_at", 0.0))
            self.last_free_topup_at = float(data.get("last_free_topup_at", 0.0))
        except Exception:
            pass

    def claim_bonus(self) -> Tuple[bool, str]:
        now = time.time()
        elapsed = now - self.last_bonus_at
        if elapsed < BONUS_COOLDOWN_SEC:
            rem = BONUS_COOLDOWN_SEC - elapsed
            return False, f"[ВСПЛЫВАЮЩЕЕ ОКНО] Бонус недоступен! Таймер до следующего получения: {format_duration(rem)}"
        self.last_bonus_at = now
        self.balance += BONUS_AMOUNT
        self.save_game()
        rem = BONUS_COOLDOWN_SEC
        return True, f"[ВСПЛЫВАЮЩЕЕ ОКНО] Начислено +{BONUS_AMOUNT} ₽! Следующий бонус через: {format_duration(rem)}"

    def topup_free(self) -> Tuple[bool, str]:
        now = time.time()
        elapsed = now - self.last_free_topup_at
        if elapsed < FREE_TOPUP_COOLDOWN_SEC:
            rem = FREE_TOPUP_COOLDOWN_SEC - elapsed
            return False, f"[ПОВЕРХ ВСЕХ ОКОН] Бесплатное пополнение доступно раз в 20 минут. Осталось: {format_duration(rem)}"
        self.last_free_topup_at = now
        self.balance += FREE_TOPUP_AMOUNT
        self.save_game()
        return True, f"[ПОВЕРХ ВСЕХ ОКОН] Баланс пополнен на +{FREE_TOPUP_AMOUNT} ₽ без доната!"

    def topup_stars(self, stars: int) -> Tuple[bool, str]:
        packages: Dict[int, int] = {
            50: 500,
            100: 1200,
            250: 3200,
            500: 7000,
        }
        if stars not in packages:
            return False, "Неверный пакет звёзд (доступно: 50, 100, 250, 500)."
        rub = packages[stars]
        self.balance += rub
        self.save_game()
        return True, f"[ПОВЕРХ ВСЕХ ОКОН] Оплачено {stars} звёзд — начислено +{rub} ₽!"

    @staticmethod
    def pick_weighted(items: List[Skin]) -> Skin:
        total_weight = sum(item.weight for item in items)
        roll = random.uniform(0, total_weight)
        upto = 0.0
        for item in items:
            upto += item.weight
            if roll <= upto:
                return item
        return items[-1]

    def open_case(self, case: Case, count: int = 1, turbo: bool = False) -> Tuple[bool, str, List[InventoryItem]]:
        if count < 1 or count > 10:
            return False, "Количество открытий должно быть от 1 до 10.", []
        total_cost = case.price * count
        if self.balance < total_cost:
            return False, f"Недостаточно средств! Нужно {total_cost} ₽, на балансе {self.balance} ₽.", []

        self.balance -= total_cost
        dropped: List[InventoryItem] = []

        delay = 0.04 if turbo else 0.14
        for idx in range(1, count + 1):
            won_skin = self.pick_weighted(case.items)
            inv_item = InventoryItem(
                uid=self._next_uid("drop"),
                id=won_skin.id,
                name=won_skin.name,
                price=won_skin.price,
                rarity=won_skin.rarity,
            )
            self.inventory.append(inv_item)
            dropped.append(inv_item)
            if not turbo:
                print(f"  Крутка {idx}/{count}: ... [{won_skin.name} — {won_skin.price} ₽]")
                time.sleep(delay)

        self.save_game()
        msg = f"Анимация завершена! Выпало {len(dropped)} шт. — дроп сложен в инвентарь."
        return True, msg, dropped

    def sell_item_by_index(self, index_1_based: int) -> Tuple[bool, str]:
        idx = index_1_based - 1
        if idx < 0 or idx >= len(self.inventory):
            return False, "Предмет с таким номером не найден."
        item = self.inventory.pop(idx)
        self.balance += item.price
        self.save_game()
        return True, f"Продан {item.name} за {item.price} ₽."

    def sell_all(self) -> Tuple[bool, str]:
        if not self.inventory:
            return False, "Инвентарь пуст, продавать нечего."
        total = sum(item.price for item in self.inventory)
        count = len(self.inventory)
        self.inventory.clear()
        self.balance += total
        self.save_game()
        return True, f"Продано предметов ({count} шт.) на общую сумму {total} ₽!"

    def calc_upgrade_chance(self, item: InventoryItem, target: Skin, extra_rub: int = 0) -> float:
        if target.price <= 0:
            return 0.0
        total_in = item.price + max(0, extra_rub)
        raw = (total_in / target.price) * 85.0
        return round(max(5.0, min(80.0, raw)), 1)

    def run_upgrade_slider(self, inv_index_1_based: int, target_id: str, extra_rub: int = 0) -> Tuple[bool, str]:
        idx = inv_index_1_based - 1
        if idx < 0 or idx >= len(self.inventory):
            return False, "Ошибка: предмет для апгрейда не найден в инвентаре."
        target = next((s for s in ALL_CATALOG if s.id == target_id), None)
        if not target:
            return False, "Ошибка: целевой предмет не найден."
        if extra_rub < 0 or self.balance < extra_rub:
            return False, "Недостаточно баланса для доплаты."

        source_item = self.inventory[idx]
        chance = self.calc_upgrade_chance(source_item, target, extra_rub)

        self.balance -= extra_rub
        self.inventory.pop(idx)

        # Running slider simulation (0..100%)
        win_zone_end = chance
        roll_pos = round(random.uniform(0.0, 100.0), 1)
        print("
--- Анимация ползунка апгрейда ---")
        bar_len = 30
        for step in range(8):
            pos_preview = int(((step + 1) / 8) * roll_pos)
            cursor_idx = min(bar_len - 1, int((pos_preview / 100.0) * bar_len))
            bar = ["."] * bar_len
            win_cols = max(1, int((win_zone_end / 100.0) * bar_len))
            for c in range(win_cols):
                bar[c] = "#"
            bar[cursor_idx] = "|"
            print(f"Ползунок [{"".join(bar)}] {pos_preview}% (зона успеха: 0-{chance}%)")
            time.sleep(0.09)

        success = roll_pos <= chance
        if success:
            upgraded = InventoryItem(
                uid=self._next_uid("upg"),
                id=target.id,
                name=target.name,
                price=target.price,
                rarity=target.rarity,
            )
            self.inventory.append(upgraded)
            self.save_game()
            return True, f"Ползунок остановился на {roll_pos}% (в зоне 0-{chance}%)! Успех: получен {target.name} ({target.price} ₽)."

        self.save_game()
        return False, f"Ползунок остановился на {roll_pos}% (мимо зоны 0-{chance}%). Апгрейд не удался."

    @staticmethod
    def get_contract_range(total_sum: int) -> Tuple[int, int]:
        min_val = max(1, round(total_sum * 0.45))
        max_val = max(min_val + 10, round(total_sum * 2.15))
        return min_val, max_val

    def execute_contract(self, indices_1_based: List[int]) -> Tuple[bool, str]:
        unique_indices = sorted(set(indices_1_based))
        if len(unique_indices) < 3 or len(unique_indices) > 10:
            return False, "Для контракта нужно выбрать от 3 до 10 уникальных предметов."

        for i in unique_indices:
            if i < 1 or i > len(self.inventory):
                return False, f"Неверный номер предмета: {i}."

        picked = [self.inventory[i - 1] for i in unique_indices]
        total_sum = sum(item.price for item in picked)
        min_val, max_val = self.get_contract_range(total_sum)

        # Remove selected items in reverse index order
        for i in sorted(unique_indices, reverse=True):
            self.inventory.pop(i - 1)

        pool = [s for s in ALL_CATALOG if min_val <= s.price <= max_val]
        if not pool:
            pool = sorted(ALL_CATALOG, key=lambda s: abs(s.price - total_sum))[:5]

        reward = random.choice(pool)
        new_item = InventoryItem(
            uid=self._next_uid("ctr"),
            id=reward.id,
            name=reward.name,
            price=reward.price,
            rarity=reward.rarity,
        )
        self.inventory.append(new_item)
        self.save_game()
        return (
            True,
            f"Контракт выполнен! Сумма: {total_sum} ₽ | Диапазон: {min_val}–{max_val} ₽ -> Выпал {reward.name} ({reward.price} ₽).",
        )


def print_header(game: CaserrGame) -> None:
    now = time.time()
    bonus_rem = max(0.0, BONUS_COOLDOWN_SEC - (now - game.last_bonus_at))
    bonus_status = f"+{BONUS_AMOUNT} ₽ бонус" if bonus_rem == 0 else f"Бонус через {format_duration(bonus_rem)}"
    print("
" + "=" * 62)
    print(f"CASERR | Баланс: {game.balance} ₽ | Инвентарь: {len(game.inventory)} шт. | {bonus_status}")
    print("=" * 62)


def menu_topup(game: CaserrGame) -> None:
    now = time.time()
    free_rem = max(0.0, FREE_TOPUP_COOLDOWN_SEC - (now - game.last_free_topup_at))
    print("
--- [ПОВЕРХ ВСЕХ ОКОН] Пополнение баланса ---")
    if free_rem == 0:
        print(f"1. Просто пополнить (без доната): +{FREE_TOPUP_AMOUNT} ₽ (доступно сейчас)")
    else:
        print(f"1. Просто пополнить (без доната): недоступно (таймер: {format_duration(free_rem)})")
    print("2. Пополнить за звёзды (50 ⭐ -> +500 ₽ | 100 ⭐ -> +1200 ₽ | 250 ⭐ -> +3200 ₽ | 500 ⭐ -> +7000 ₽)")
    print("0. Закрыть окно пополнения")

    choice = input("Выберите действие: ").strip()
    if choice == "1":
        _, msg = game.topup_free()
        print(msg)
    elif choice == "2":
        stars_raw = input("Введите пакет звёзд (50 / 100 / 250 / 500): ").strip()
        if stars_raw.isdigit():
            _, msg = game.topup_stars(int(stars_raw))
            print(msg)
        else:
            print("Введите корректное число звёзд.")


def menu_cases(game: CaserrGame) -> None:
    standard = [c for c in CASES if not c.is_all_in]
    all_in_list = [c for c in CASES if c.is_all_in]

    print("
--- Основные кейсы ---")
    for idx, c in enumerate(standard, 1):
        print(f"{idx}. {c.name} — {c.price} ₽ ({c.description})")

    print("
--- Ва-банк ---")
    for offset, c in enumerate(all_in_list, len(standard) + 1):
        print(f"{offset}. {c.name} — {c.price} ₽ ({c.description})")

    print("0. Назад")
    sel = input("Выберите номер кейса: ").strip()
    if not sel.isdigit() or int(sel) == 0:
        return
    c_idx = int(sel) - 1
    if c_idx < 0 or c_idx >= len(CASES):
        print("Неверный выбор кейса.")
        return

    case = CASES[c_idx]
    print(f"
Кейс: {case.name} (Цена: {case.price} ₽)")
    print("Содержимое кейса:")
    total_w = sum(i.weight for i in case.items)
    for item in case.items:
        pct = (item.weight / total_w) * 100
        print(f"  - {item.name} | {item.price} ₽ | [{item.rarity}] | Шанс: {pct:.2f}%")

    cnt_raw = input("Сколько открыть (1-10, по умолчанию 1): ").strip()
    count = int(cnt_raw) if cnt_raw.isdigit() else 1
    turbo = input("Турбо-спин? (y/н): ").strip().lower() in ("y", "д", "yes", "да", "1")

    ok, msg, dropped = game.open_case(case, count=count, turbo=turbo)
    print("
" + msg)
    if ok and dropped:
        print("Выпало:")
        for d in dropped:
            print(f"  * {d.name} ({d.price} ₽)")


def menu_inventory(game: CaserrGame) -> None:
    while True:
        total_val = sum(i.price for i in game.inventory)
        print(f"
--- Инвентарь (Предметов: {len(game.inventory)} | Сумма: {total_val} ₽) ---")
        if not game.inventory:
            print("Инвентарь пуст.")
            return
        for idx, item in enumerate(game.inventory, 1):
            print(f"{idx}. {item.name} — {item.price} ₽ [{item.rarity}]")

        print(f"
[s <номер>] Продать предмет по номеру | [all] Продать всё ({total_val} ₽) | [0] Назад")
        cmd = input("Команда: ").strip().lower()
        if cmd == "0":
            return
        if cmd == "all":
            _, msg = game.sell_all()
            print(msg)
        elif cmd.startswith("s "):
            num_part = cmd.split()[1]
            if num_part.isdigit():
                _, msg = game.sell_item_by_index(int(num_part))
                print(msg)
            else:
                print("Укажите номер предмета, например: s 1")
        else:
            print("Неизвестная команда.")


def menu_upgrade(game: CaserrGame) -> None:
    if not game.inventory:
        print("
Инвентарь пуст — нет предмета для апгрейда.")
        return

    print("
--- Апгрейд (бегунок) ---")
    for idx, item in enumerate(game.inventory, 1):
        print(f"{idx}. {item.name} ({item.price} ₽)")

    src_raw = input("Номер предмета из инвентаря: ").strip()
    if not src_raw.isdigit():
        print("Неверный ввод.")
        return
    src_idx = int(src_raw)
    if src_idx < 1 or src_idx > len(game.inventory):
        print("Предмет не найден.")
        return

    print("
Доступные цели для апгрейда:")
    for idx, skin in enumerate(ALL_CATALOG, 1):
        print(f"{idx}. {skin.name} ({skin.price} ₽)")

    tgt_raw = input("Номер желаемого предмета: ").strip()
    if not tgt_raw.isdigit():
        print("Неверный ввод.")
        return
    tgt_idx = int(tgt_raw) - 1
    if tgt_idx < 0 or tgt_idx >= len(ALL_CATALOG):
        print("Цель не найдена.")
        return

    extra_raw = input("Доплата балансом в ₽ (по умолчанию 0): ").strip()
    extra_rub = int(extra_raw) if extra_raw.isdigit() else 0

    target = ALL_CATALOG[tgt_idx]
    chance = game.calc_upgrade_chance(game.inventory[src_idx - 1], target, extra_rub)
    print(f"Шанс успеха: {chance}% | Цель: {target.name} ({target.price} ₽)")

    confirm = input("Запустить бегунок? (y/н): ").strip().lower()
    if confirm in ("y", "д", "yes", "да", "1", ""):
        _, msg = game.run_upgrade_slider(src_idx, target.id, extra_rub)
        print(msg)


def menu_contract(game: CaserrGame) -> None:
    if len(game.inventory) < 3:
        print("
Для контракта нужно минимум 3 предмета в инвентаре.")
        return

    print("
--- Контракты обмена (от 3 до 10 предметов) ---")
    for idx, item in enumerate(game.inventory, 1):
        print(f"{idx}. {item.name} — {item.price} ₽")

    raw = input("Введите номера предметов через пробел (например: 1 2 3): ").strip()
    parts = raw.split()
    if not parts or not all(p.isdigit() for p in parts):
        print("Введите номера через пробел.")
        return

    indices = [int(p) for p in parts]
    valid_sum = sum(game.inventory[i - 1].price for i in set(indices) if 1 <= i <= len(game.inventory))
    min_v, max_v = game.get_contract_range(valid_sum)
    print(f"Общая сумма выбранных предметов: {valid_sum} ₽ | Диапазон дропа: {min_v} ₽ — {max_v} ₽")

    _, msg = game.execute_contract(indices)
    print(msg)


def run_cli() -> None:
    game = CaserrGame()
    while True:
        print_header(game)
        print("1. Кейсы (включая Ва-банк внизу)")
        print("2. Инвентарь (продать 1 / продать всё)")
        print("3. Апгрейд (ползунок)")
        print("4. Контракты")
        print("5. +200 ₽ бонус (с таймером)")
        print("6. Пополнить (за звёзды или бесплатно раз в 20 мин)")
        print("0. Выход")

        choice = input("Выберите пункт: ").strip()
        if choice == "1":
            menu_cases(game)
        elif choice == "2":
            menu_inventory(game)
        elif choice == "3":
            menu_upgrade(game)
        elif choice == "4":
            menu_contract(game)
        elif choice == "5":
            _, msg = game.claim_bonus()
            print(msg)
        elif choice == "6":
            menu_topup(game)
        elif choice == "0":
            game.save_game()
            print("Сохранение выполнено. До встречи в CASERR!")
            break
        else:
            print("Неизвестный пункт меню.")


if __name__ == "__main__":
    run_cli()


