import os
import re

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise SystemExit(
        "Ошибка: не задан BOT_TOKEN. Создайте файл .env на основе .env.example "
        "и укажите токен бота от @BotFather."
    )

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

MENU_TEXT = (
    "Карманный помощник технического переводчика (Нефтегаз и КИП).\n\n"
    "Выберите раздел кнопкой на клавиатуре:"
)

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Конвертер давления")],
        [KeyboardButton(text="Расчёт страниц и стоимости")],
        [KeyboardButton(text="Мини-глоссарий (КИП / Бурение)")],
        [KeyboardButton(text="Помощь")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Выберите раздел…",
)

GLOSSARY = [
    ("valve", "клапан / задвижка (в зависимости от типа)"),
    ("gate valve", "задвижка (клиновая)"),
    ("globe valve", "запорный клапан (игольчатого типа)"),
    ("check valve", "обратный клапан"),
    ("relief valve", "предохранительный клапан"),
    ("actuator", "привод (клапана / арматуры)"),
    ("transmitter", "датчик с унифицированным сигналом (преобразователь)"),
    ("calibration", "калибровка / поверка"),
    ("impulse line", "импульсная линия"),
    ("manifold", "клапанный блок ( manifold ) / коллектор"),
    ("triplex pump", "тройной насос (триплекс)"),
    ("drawworks", "лебёдка буровая (главная)"),
    ("blowout preventer", "превентор (BOP)"),
    ("standpipe", "стояк (буровой)"),
    ("mud pump", "буровой растворный насос (насос для промывки)"),
    ("casing", "обсадная колонна"),
    ("drill string", "бурильная колонна"),
    ("doghouse", " будка бурильщика / инструментарная будка"),
    ("shale shaker", "вибросито"),
    ("deadline anchor", "анкер мёртвого конца каната"),
]

GLOSSARY_HELP = (
    "Мини-глоссарий (20 терминов).\n\n"
    "Отправьте слово или часть термина на английском или русском, например: "
    "valve, превентор, casing.\n\n"
    "Команды:\n"
    "/all — показать все 20 терминов\n"
    "/menu — вернуться в главное меню"
)


class Convert(StatesGroup):
    waiting_bar = State()


class Calc(StatesGroup):
    waiting_chars = State()


def parse_number(text: str):
    t = text.strip().replace(" ", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def convert_pressure(bar: float):
    psi = bar * 14.5038
    mpa = bar * 0.1
    kgf = bar * 1.01972

    def fmt(v):
        s = f"{v:.4f}".rstrip("0").rstrip(".")
        return s if s else "0"

    return (
        f"{fmt(bar)} bar =\n"
        f"• {fmt(psi)} psi\n"
        f"• {fmt(mpa)} МПа\n"
        f"• {fmt(kgf)} кгс/см²"
    )


def calc_pages(chars: float):
    pages = chars / 1800
    trans = pages * 600
    proof = pages * 300

    def fmt_rub(v):
        return f"{v:,.2f}".replace(",", " ").rstrip("0").rstrip(".")

    pages_txt = f"{pages:.2f}".rstrip("0").rstrip(".")
    return (
        f"Знаков с пробелами: {int(chars) if chars.is_integer() else fmt_rub(chars)}\n\n"
        f"Условные страницы (1800 зн.): {pages_txt}\n"
        f"Перевод (600 руб./стр.): {fmt_rub(trans)} руб.\n"
        f"Вычитка (300 руб./стр.): {fmt_rub(proof)} руб.\n"
        f"Итого (перевод + вычитка): {fmt_rub(trans + proof)} руб."
    )


def search_glossary(query: str):
    q = query.strip().lower()
    if not q:
        return None
    results = []
    for en, ru in GLOSSARY:
        if q in en.lower() or q in ru.lower():
            results.append((en, ru))
    return results


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(MENU_TEXT, reply_markup=MAIN_KEYBOARD)


@dp.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Разделы бота:\n\n"
        "1. Конвертер давления — bar → psi / МПа / кгс/см².\n"
        "2. Расчёт страниц и стоимости — знаки с пробелами → "
        "условные страницы (1800 зн.), перевод (600 руб./стр.), вычитка (300 руб./стр.).\n"
        "3. Мини-глоссарий (КИП / Бурение) — 20 терминов EN ↔ RU, поиск по слову.\n\n"
        "/start — главное меню",
        reply_markup=MAIN_KEYBOARD,
    )


@dp.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(MENU_TEXT, reply_markup=MAIN_KEYBOARD)


@dp.message(Command("all"))
async def cmd_all(message: Message, state: FSMContext):
    await state.clear()
    lines = [f"{i}. {en} — {ru}" for i, (en, ru) in enumerate(GLOSSARY, 1)]
    await message.answer("Мини-глоссарий (20 терминов):\n\n" + "\n".join(lines))


@dp.message(F.text == "Конвертер давления")
async def pressure_start(message: Message, state: FSMContext):
    await state.set_state(Convert.waiting_bar)
    await message.answer(
        "Конвертер давления\n\n"
        "Введите значение в барах (bar), например: 10 или 3,5",
    )


@dp.message(Convert.waiting_bar, F.text)
async def pressure_convert(message: Message, state: FSMContext):
    if message.text == "Конвертер давления":
        return
    value = parse_number(message.text or "")
    if value is None:
        await message.answer("Не удалось распознать число. Введите, например: 10 или 3,5")
        return
    if value < 0:
        await message.answer("Давление не может быть отрицательным. Введите число ≥ 0.")
        return
    await message.answer(convert_pressure(value))


@dp.message(F.text == "Расчёт страниц и стоимости")
async def calc_start(message: Message, state: FSMContext):
    await state.set_state(Calc.waiting_chars)
    await message.answer(
        "Расчёт страниц и стоимости\n\n"
        "Введите количество знаков с пробелами, например: 5400"
    )


@dp.message(Calc.waiting_chars, F.text)
async def calc_run(message: Message, state: FSMContext):
    if message.text == "Расчёт страниц и стоимости":
        return
    raw = re.sub(r"[\s\u00A0]", "", message.text or "")
    if not raw.isdigit():
        await message.answer(
            "Введите целое число знаков с пробелами, например: 5400"
        )
        return
    chars = float(raw)
    if chars <= 0:
        await message.answer("Количество знаков должно быть больше нуля.")
        return
    await message.answer(calc_pages(chars))


@dp.message(F.text == "Мини-глоссарий (КИП / Бурение)")
async def glossary_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(GLOSSARY_HELP)


@dp.message(F.text == "Помощь")
async def help_button(message: Message, state: FSMContext):
    await cmd_help(message, state)


@dp.message(F.text)
async def fallback(message: Message, state: FSMContext):
    current = await state.get_state()
    if current == Convert.waiting_bar.state:
        await pressure_convert(message, state)
        return
    if current == Calc.waiting_chars.state:
        await calc_run(message, state)
        return
    results = search_glossary(message.text or "")
    if results:
        lines = [f"• {en} — {ru}" for en, ru in results]
        await message.answer("Найдено в глоссарии:\n\n" + "\n".join(lines))
    else:
        await message.answer(
            "Не понял сообщение. Выберите раздел кнопкой или отправьте термин "
            "для поиска по глоссарию.\n\n/start — главное меню"
        )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
