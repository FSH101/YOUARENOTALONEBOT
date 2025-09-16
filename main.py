from __future__ import annotations

import asyncio
import os
import re
import textwrap
from html import escape
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

import db


TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Environment variable BOT_TOKEN is required")

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


class ThoughtFlow(StatesGroup):
    choosing_topic = State()
    writing_thought = State()
    writing_support = State()


class ThoughtManagement(StatesGroup):
    choosing_sort = State()
    choosing_delete = State()


MAIN_MENU_BUTTON = "🏠 Главное меню"
BACK_BUTTON = "🔙 Назад"
TOPIC_CHOICES = (
    "💔 Любовь",
    "🌫 Потеря",
    "😔 Одиночество",
    "🌱 Надежда",
    "🌪 Тревога",
    "🕳 Депрессия",
)
SUPPORT_MILESTONES = {3, 5, 10}
DELETE_PREFIX = "🗑 Удалить #"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="📝 Поговорить"))
    builder.row(KeyboardButton(text="👂 Услышать мысль"))
    builder.row(KeyboardButton(text="🗂 Мои мысли"))
    builder.row(KeyboardButton(text="💬 Что мне сказали"))
    return builder.as_markup(resize_keyboard=True)


def topic_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    for left, right in zip(TOPIC_CHOICES[::2], TOPIC_CHOICES[1::2]):
        builder.row(KeyboardButton(text=left), KeyboardButton(text=right))
    if len(TOPIC_CHOICES) % 2:
        builder.row(KeyboardButton(text=TOPIC_CHOICES[-1]))
    builder.row(KeyboardButton(text=BACK_BUTTON))
    return builder.as_markup(resize_keyboard=True)


def cancellation_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=MAIN_MENU_BUTTON))
    return builder.as_markup(resize_keyboard=True)


def sort_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="🕓 По дате"),
        KeyboardButton(text="🔠 По теме"),
    )
    builder.row(KeyboardButton(text=BACK_BUTTON))
    return builder.as_markup(resize_keyboard=True)


def build_delete_keyboard(thoughts: list[db.Thought]) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    for thought in thoughts:
        emoji = thought.topic or "💭"
        preview = textwrap.shorten(thought.text, width=30, placeholder="...")
        builder.row(
            KeyboardButton(text=f"{DELETE_PREFIX}{thought.id} — {emoji} {preview}")
        )
    builder.row(KeyboardButton(text=BACK_BUTTON))
    return builder.as_markup(resize_keyboard=True)


async def show_random_thought(
    message: Message,
    *,
    exclude_user: Optional[int] = None,
) -> None:
    random_thought = await db.pick_random_thought(exclude_user_id=exclude_user)
    if not random_thought:
        await message.answer(
            "😔 Пока чужих мыслей нет. Ты можешь поделиться своей.",
            reply_markup=main_menu_keyboard(),
        )
        return

    builder = InlineKeyboardBuilder()
    builder.button(text="❤️ Поддержать", callback_data=f"support:{random_thought.id}")
    await message.answer(
        "🫂 Мысль другого человека:\n\n"
        + (
            f"<i>{escape(random_thought.topic)}</i>\n\n"
            if random_thought.topic
            else ""
        )
        + f"«{escape(random_thought.text)}»",
        reply_markup=builder.as_markup(),
    )


def parse_sort_choice(choice: str) -> Optional[str]:
    mapping = {
        "🕓 По дате": "date_desc",
        "🔠 По теме": "topic",
    }
    return mapping.get(choice)


def extract_thought_id_from_button(text: str) -> Optional[int]:
    match = re.match(rf"{re.escape(DELETE_PREFIX)}(\d+)", text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


@dp.message(CommandStart())
async def on_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👋 Привет. Это бот <b>Ты не один</b>.\n"
        "Здесь можно анонимно делиться переживаниями и находить поддержку.",
        reply_markup=main_menu_keyboard(),
    )


@dp.message(F.text == "📝 Поговорить")
async def start_talk(message: Message, state: FSMContext) -> None:
    await state.set_state(ThoughtFlow.choosing_topic)
    await message.answer(
        "О чём хочется поговорить? Выбери тему или вернись назад.",
        reply_markup=topic_keyboard(),
    )


@dp.message(ThoughtFlow.choosing_topic)
async def choose_topic(message: Message, state: FSMContext) -> None:
    if message.text == BACK_BUTTON:
        await state.clear()
        await message.answer(
            "Главное меню",
            reply_markup=main_menu_keyboard(),
        )
        return

    topic = message.text.strip()
    if topic not in TOPIC_CHOICES:
        await message.answer(
            "Пожалуйста, выбери тему с клавиатуры.",
            reply_markup=topic_keyboard(),
        )
        return

    await state.update_data(topic=topic)
    await state.set_state(ThoughtFlow.writing_thought)
    await message.answer(
        "✍️ Напиши свою мысль. Когда будешь готов — просто отправь сообщение.",
        reply_markup=cancellation_keyboard(),
    )


@dp.message(ThoughtFlow.writing_thought)
async def store_thought(message: Message, state: FSMContext) -> None:
    if message.text == MAIN_MENU_BUTTON:
        await state.clear()
        await message.answer("Главное меню", reply_markup=main_menu_keyboard())
        return

    content = message.text.strip()
    if not content:
        await message.answer("Сообщение не должно быть пустым. Попробуй ещё раз.")
        return

    data = await state.get_data()
    topic = data.get("topic")

    await db.add_thought(message.from_user.id, content, topic)
    await message.answer(
        "Спасибо, что поделился. Твоя мысль уже анонимно добавлена в базу.",
        reply_markup=main_menu_keyboard(),
    )
    await state.clear()

    await show_random_thought(message, exclude_user=message.from_user.id)


@dp.message(F.text == "👂 Услышать мысль")
async def hear_thought(message: Message, state: FSMContext) -> None:
    await state.clear()
    await show_random_thought(message, exclude_user=message.from_user.id)


@dp.message(F.text == "🗂 Мои мысли")
async def manage_thoughts(message: Message, state: FSMContext) -> None:
    await state.set_state(ThoughtManagement.choosing_sort)
    await message.answer(
        "Как показать твои мысли?",
        reply_markup=sort_keyboard(),
    )


@dp.message(ThoughtManagement.choosing_sort)
async def list_thoughts(message: Message, state: FSMContext) -> None:
    if message.text == BACK_BUTTON:
        await state.clear()
        await message.answer("Главное меню", reply_markup=main_menu_keyboard())
        return

    sort_key = parse_sort_choice(message.text or "")
    if not sort_key:
        await message.answer("Выбери вариант сортировки с клавиатуры.", reply_markup=sort_keyboard())
        return

    thoughts = await db.list_user_thoughts(message.from_user.id, sort_key)
    if not thoughts:
        await state.clear()
        await message.answer(
            "😶 Ты пока ничего не писал. Это нормально — когда появится желание, бот будет ждать.",
            reply_markup=main_menu_keyboard(),
        )
        return

    visible_thoughts = thoughts[:10]
    await state.update_data(available_thought_ids=[t.id for t in visible_thoughts])
    await state.set_state(ThoughtManagement.choosing_delete)

    reply_lines = ["🧾 Вот твои последние мысли:"]
    for idx, thought in enumerate(visible_thoughts, start=1):
        topic_hint = f"[{escape(thought.topic)}] " if thought.topic else ""
        preview = escape(textwrap.shorten(thought.text, width=100, placeholder="..."))
        reply_lines.append(f"{idx}. {topic_hint}{preview}")
    reply_lines.append("\nНажми на кнопку, если хочешь что-то удалить.")

    await message.answer(
        "\n".join(reply_lines),
        reply_markup=build_delete_keyboard(visible_thoughts),
    )


@dp.message(ThoughtManagement.choosing_delete)
async def delete_thought(message: Message, state: FSMContext) -> None:
    if message.text == BACK_BUTTON:
        await state.clear()
        await message.answer("Главное меню", reply_markup=main_menu_keyboard())
        return

    thought_id = extract_thought_id_from_button(message.text or "")
    if not thought_id:
        await message.answer("Не удалось распознать выбор. Нажми на кнопку удаления или вернись назад.")
        return

    data = await state.get_data()
    allowed = set(data.get("available_thought_ids", []))
    if thought_id not in allowed:
        await message.answer("Эта мысль отсутствует в списке. Выбери кнопку из предложенных вариантов.")
        return

    success = await db.remove_thought(message.from_user.id, thought_id)
    await state.clear()
    if success:
        await message.answer("✅ Мысль удалена", reply_markup=main_menu_keyboard())
    else:
        await message.answer(
            "❌ Не получилось удалить мысль. Возможно, она уже была удалена.",
            reply_markup=main_menu_keyboard(),
        )


@dp.message(F.text == "💬 Что мне сказали")
async def show_supports(message: Message, state: FSMContext) -> None:
    await state.clear()
    supports = await db.fetch_support_messages_for_author(message.from_user.id)
    if not supports:
        await message.answer(
            "😶 Пока нет ответов. Но их обязательно кто-нибудь оставит.",
            reply_markup=main_menu_keyboard(),
        )
        return

    lines = ["🗣 Вот что тебе написали:"]
    for idx, support in enumerate(supports, start=1):
        preview = escape(textwrap.shorten(support.text, width=120, placeholder="..."))
        lines.append(f"{idx}. {preview}")

    await message.answer("\n".join(lines), reply_markup=main_menu_keyboard())


@dp.callback_query(F.data.startswith("support:"))
async def request_support(callback: CallbackQuery, state: FSMContext) -> None:
    try:
        thought_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("Не удалось обработать запрос", show_alert=True)
        return

    author_id = await db.fetch_thought_author(thought_id)
    if author_id is None:
        await callback.answer("Эта мысль больше недоступна", show_alert=True)
        return

    if author_id == callback.from_user.id:
        await callback.answer("Это твоя мысль. Ты уже рядом с самим собой 😊", show_alert=True)
        return

    await state.set_state(ThoughtFlow.writing_support)
    await state.update_data(current_thought_id=thought_id)
    await bot.send_message(
        callback.from_user.id,
        "💌 Напиши слова поддержки. Они анонимно придут автору мысли.",
        reply_markup=cancellation_keyboard(),
    )
    await callback.answer()


@dp.message(ThoughtFlow.writing_support)
async def deliver_support(message: Message, state: FSMContext) -> None:
    if message.text == MAIN_MENU_BUTTON:
        await state.clear()
        await message.answer("Главное меню", reply_markup=main_menu_keyboard())
        return

    content = message.text.strip()
    if not content:
        await message.answer("Сообщение не должно быть пустым. Попробуй ещё раз.")
        return

    data = await state.get_data()
    thought_id = data.get("current_thought_id")
    if not thought_id:
        await state.clear()
        await message.answer("Что-то пошло не так. Попробуй ещё раз позже.", reply_markup=main_menu_keyboard())
        return

    author_id = await db.fetch_thought_author(thought_id)
    if not author_id:
        await state.clear()
        await message.answer("Мысль больше недоступна.", reply_markup=main_menu_keyboard())
        return

    if author_id == message.from_user.id:
        await state.clear()
        await message.answer("Ты не можешь отправить поддержку самому себе.", reply_markup=main_menu_keyboard())
        return

    await db.add_support(thought_id, message.from_user.id, content)
    total_supports = await db.count_supports(thought_id)

    await message.answer("✅ Поддержка отправлена!", reply_markup=main_menu_keyboard())
    await state.clear()

    try:
        await bot.send_message(
            author_id,
            f"🌟 Кто-то поддержал твою мысль:\n\n«{escape(content)}»",
            reply_markup=main_menu_keyboard(),
        )
        if total_supports in SUPPORT_MILESTONES:
            await bot.send_message(
                author_id,
                f"🧡 Твою мысль уже поддержали {total_supports} раз(а). Ты точно не один.",
                reply_markup=main_menu_keyboard(),
            )
    except Exception:
        # Пользователь мог заблокировать бота или быть недоступен — игнорируем ошибку.
        pass


@dp.message()
async def fallback(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🤔 Я тебя не понял. Пожалуйста, воспользуйся кнопками меню ниже.",
        reply_markup=main_menu_keyboard(),
    )


async def main() -> None:
    await db.init_db()
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
