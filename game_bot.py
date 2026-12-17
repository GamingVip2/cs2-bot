import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from caserr_core import CASES, CaserrGame

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()
game = CaserrGame()


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Кейсы", callback_data="menu_cases"),
                InlineKeyboardButton(text="Инвентарь", callback_data="menu_inv"),
            ],
            [
                InlineKeyboardButton(text="Бонус +200 ₽", callback_data="claim_bonus"),
                InlineKeyboardButton(text="Пополнить +250 ₽", callback_data="topup_free"),
            ],
        ]
    )


def cases_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"{c.name} — {c.price} ₽", callback_data=f"open_case:{c.id}")]
        for c in CASES
    ]
    rows.append([InlineKeyboardButton(text="Назад", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def status_text() -> str:
    inv_sum = sum(i.price for i in game.inventory)
    return (
        f"<b>CASERR</b>\n"
        f"Баланс: <b>{game.balance} ₽</b>\n"
        f"Инвентарь: <b>{len(game.inventory)} шт.</b> (сумма: {inv_sum} ₽)"
    )


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(status_text(), reply_markup=main_menu_keyboard(), parse_mode="HTML")


@dp.callback_query(F.data == "back_main")
async def cb_back_main(callback: CallbackQuery) -> None:
    await callback.message.edit_text(status_text(), reply_markup=main_menu_keyboard(), parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data == "menu_cases")
async def cb_menu_cases(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "Выберите кейс для открытия:",
        reply_markup=cases_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("open_case:"))
async def cb_open_case(callback: CallbackQuery) -> None:
    case_id = callback.data.split(":", 1)[1]
    selected = next((c for c in CASES if c.id == case_id), None)
    if not selected:
        await callback.answer("Кейс не найден", show_alert=True)
        return

    ok, msg, dropped = game.open_case(selected, count=1, turbo=True)
    if not ok or not dropped:
        await callback.answer(msg, show_alert=True)
        return

    item = dropped[0]
    text = (
        f"{msg}\n"
        f"Выпало: <b>{item.name}</b> ({item.price} ₽, {item.rarity})\n\n"
        f"{status_text()}"
    )
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard(), parse_mode="HTML")
    await callback.answer("Дроп добавлен в инвентарь!")


@dp.callback_query(F.data == "menu_inv")
async def cb_menu_inv(callback: CallbackQuery) -> None:
    if not game.inventory:
        lines = ["Инвентарь пуст."]
    else:
        lines = [f"{i}. {item.name} — {item.price} ₽" for i, item in enumerate(game.inventory[:25], 1)]
        if len(game.inventory) > 25:
            lines.append(f"...и ещё {len(game.inventory) - 25} шт.")

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Продать всё", callback_data="sell_all")],
            [InlineKeyboardButton(text="Назад", callback_data="back_main")],
        ]
    )
    await callback.message.edit_text("\n".join(lines), reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "sell_all")
async def cb_sell_all(callback: CallbackQuery) -> None:
    _, msg = game.sell_all()
    await callback.message.edit_text(f"{msg}\n\n{status_text()}", reply_markup=main_menu_keyboard(), parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data == "claim_bonus")
async def cb_claim_bonus(callback: CallbackQuery) -> None:
    _, msg = game.claim_bonus()
    await callback.answer(msg, show_alert=True)
    await callback.message.edit_text(status_text(), reply_markup=main_menu_keyboard(), parse_mode="HTML")


@dp.callback_query(F.data == "topup_free")
async def cb_topup_free(callback: CallbackQuery) -> None:
    _, msg = game.topup_free()
    await callback.answer(msg, show_alert=True)
    await callback.message.edit_text(status_text(), reply_markup=main_menu_keyboard(), parse_mode="HTML")


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
