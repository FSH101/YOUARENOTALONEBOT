from __future__ import annotations

import asyncio
import logging
import os
from typing import Sequence

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message, ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder

import db


logging.basicConfig(level=logging.INFO)


class Buttons:
    TALK = "📝 Поговорить"
    HEAR = "👂 Услышать мысль"
    MY_THOUGHTS = "🗂 Мои мысли"
    SUPPORTS = "💬 Что мне сказали"
    MAIN_MENU = "🏠 Главное меню"
    BACK = "🔙 Назад"
    SORT_DATE = "🕓 По дате"
    SORT_TOPIC = "🔠 По теме"


TOPIC_CHOICES: tuple[str, ...] = (
    "💔 Любовь",
    "🌫 Потеря",
    "😔 Одиночество",
    "🌱 Надежда",
    "🌪 Тревога",
    "🕳 Депрессия",
)


def _build_reply_keyboard(
    rows: Sequence[Sequence[str]], *, one_time: bool = False
) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    for row in rows:
        builder.row(*(KeyboardButton(text=label) for label in row))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=one_time)


def _support_keyboard(thought_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❤️ Поддержать", callback_data=f"support:{thought_id}")]
        ]
    )


MAIN_MENU_KEYBOARD = _build_reply_keyboard(
    [
        [Buttons.TALK],
        [Buttons.HEAR],
        [Buttons.MY_THOUGHTS],
        [Buttons.SUPPORTS],
    ]
)
TOPICS_KEYBOARD = _build_reply_keyboard(
    [
        [TOPIC_CHOICES[0], TOPIC_CHOICES[1]],
        [TOPIC_CHOICES[2], TOPIC_CHOICES[3]],
        [TOPIC_CHOICES[4], TOPIC_CHOICES[5]],
    ],
    one_time=True,
)
CANCEL_KEYBOARD = _build_reply_keyboard([[Buttons.MAIN_MENU]])
SORT_KEYBOARD = _build_reply_keyboard(
    [
        [Buttons.SORT_DATE, Buttons.SORT_TOPIC],
        [Buttons.BACK],
    ],
    one_time=True,
)


class Form(StatesGroup):
    choosing_topic = State()
    writing_thought = State()
    writing_support = State()


class ManageThoughts(StatesGroup):
    choosing_sort = State()
    choosing_delete = State()


TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set.")

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


async def send_main_menu(message: Message, text: str) -> None:
    await message.answer(text, reply_markup=MAIN_MENU_KEYBOARD)


async def send_random_thought(
    message: Message,
    *,
    intro_text: str,
    exclude_user_id: int | None = None,
) -> bool:
    thought = await db.get_random_thought(exclude_user_id=exclude_user_id)
    if not thought:
        return False

    thought_id, thought_text = thought
    await message.answer(
        f"{intro_text}\n\n\"{thought_text}\"",
        reply_markup=_support_keyboard(thought_id),
    )
    return True


@dp.message(CommandStart())
async def command_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👋 Привет. Это бот *Ты не один*.\nЗдесь ты можешь делиться мыслями и читать чужие — абсолютно анонимно.",
        reply_markup=MAIN_MENU_KEYBOARD,
        parse_mode=ParseMode.MARKDOWN,
    )


@dp.message(F.text == Buttons.TALK)
async def button_talk(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Form.choosing_topic)
    await message.answer("О чём ты хочешь поговорить?", reply_markup=TOPICS_KEYBOARD)


@dp.message(Form.choosing_topic)
async def choose_topic(message: Message, state: FSMContext) -> None:
    if message.text == Buttons.MAIN_MENU:
        await state.clear()
        await send_main_menu(message, "Главное меню")
        return

    topic = (message.text or "").strip()
    if not topic:
        await message.answer("Пожалуйста, выбери тему из списка.")
        return

    await state.update_data(topic=topic)
    await state.set_state(Form.writing_thought)
    await message.answer("✍️ Напиши свою мысль:", reply_markup=CANCEL_KEYBOARD)


@dp.message(Form.writing_thought)
async def handle_thought(message: Message, state: FSMContext) -> None:
    if message.text == Buttons.MAIN_MENU:
        await state.clear()
        await send_main_menu(message, "Главное меню")
        return

    text = (message.text or "").strip()
    if not text:
        await message.answer(
            "Сообщение пустое. Напиши, что чувствуешь, или нажми \"🏠 Главное меню\".",
            reply_markup=CANCEL_KEYBOARD,
        )
        return

    data = await state.get_data()
    topic = data.get("topic")

    try:
        await db.save_thought(message.from_user.id, text, topic)
    except Exception:
        logging.exception("Failed to save thought")
        await state.clear()
        await send_main_menu(message, "😔 Не получилось сохранить мысль. Попробуй позже.")
        return

    await message.answer("Спасибо, я записал твою мысль 🙏")

    has_other_thoughts = await send_random_thought(
        message,
        intro_text="🫂 Мысль другого человека:",
        exclude_user_id=message.from_user.id,
    )

    if not has_other_thoughts:
        await send_main_menu(message, "Пока мыслей нет. Ты стал первым 💬")
    else:
        await send_main_menu(message, "Если хочешь, возвращайся в главное меню.")

    await state.clear()


@dp.message(F.text == Buttons.HEAR)
async def button_hear(message: Message, state: FSMContext) -> None:
    await state.clear()
    has_thought = await send_random_thought(
        message,
        intro_text="🎧 Мысль кого-то:",
    )
    if not has_thought:
        await send_main_menu(message, "😔 Пока мыслей нет. Напиши свою первым!")


@dp.message(F.text == Buttons.MY_THOUGHTS)
async def choose_sorting(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(ManageThoughts.choosing_sort)
    await message.answer("Как отсортировать твои мысли?", reply_markup=SORT_KEYBOARD)


@dp.message(ManageThoughts.choosing_sort)
async def show_thoughts(message: Message, state: FSMContext) -> None:
    if message.text in {Buttons.BACK, Buttons.MAIN_MENU}:
        await state.clear()
        await send_main_menu(message, "Главное меню")
        return

    sort = "date_desc"
    if message.text == Buttons.SORT_TOPIC:
        sort = "topic"
    elif message.text == Buttons.SORT_DATE:
        sort = "date_desc"

    thoughts = await db.get_user_thoughts(message.from_user.id, sort)
    if not thoughts:
        await state.clear()
        await send_main_menu(message, "😶 Ты пока ничего не писал.")
        return

    builder = ReplyKeyboardBuilder()
    for thought_id, text, topic, _ in thoughts[:10]:
        short = (text[:40] + "…") if len(text) > 40 else text
        topic_label = topic if topic else "💭"
        builder.row(
            KeyboardButton(text=f"🗑 Удалить {thought_id} — {topic_label} {short}")
        )
    builder.row(KeyboardButton(text=Buttons.BACK))

    reply_lines = ["🧾 Вот твои мысли:\n"]
    for index, (_, text, topic, _) in enumerate(thoughts[:10], start=1):
        topic_text = f" [{topic}]" if topic else ""
        preview = f"{text[:100]}…" if len(text) > 100 else text
        reply_lines.append(f"{index}.{topic_text} {preview}")
    reply_lines.append("\nМожешь удалить любую.")

    await state.update_data(thoughts=thoughts)
    await message.answer(
        "\n".join(reply_lines),
        reply_markup=builder.as_markup(resize_keyboard=True),
    )
    await state.set_state(ManageThoughts.choosing_delete)


@dp.message(ManageThoughts.choosing_delete)
async def delete_selected(message: Message, state: FSMContext) -> None:
    if message.text in {Buttons.BACK, Buttons.MAIN_MENU}:
        await state.clear()
        await send_main_menu(message, "Главное меню")
        return

    text = message.text or ""
    if not text.startswith("🗑 Удалить "):
        await message.answer("Пожалуйста, выбери мысль для удаления или нажми 'Назад'.")
        return

    parts = text.split()
    try:
        thought_id = int(parts[2])
    except (ValueError, IndexError):
        await message.answer("Не получилось понять, какую мысль удалить. Попробуй снова.")
        return

    try:
        deleted = await db.delete_thought(message.from_user.id, thought_id)
    except Exception:
        logging.exception("Failed to delete thought")
        await state.clear()
        await send_main_menu(message, "Не удалось удалить мысль. Попробуй позже.")
        return

    await state.clear()
    if deleted:
        await send_main_menu(message, "✅ Мысль удалена")
    else:
        await send_main_menu(message, "Не нашёл такую мысль.")


@dp.message(F.text == Buttons.SUPPORTS)
async def show_support_replies(message: Message, state: FSMContext) -> None:
    await state.clear()
    replies = await db.get_support_replies(message.from_user.id)
    if not replies:
        await send_main_menu(message, "😶 Ты ещё не получил ответов.")
        return

    lines = ["🗣 Вот что тебе сказали:\n"]
    for index, reply in enumerate(replies[:10], start=1):
        preview = f"{reply[:100]}…" if len(reply) > 100 else reply
        lines.append(f"{index}. {preview}")

    await message.answer("\n".join(lines), reply_markup=MAIN_MENU_KEYBOARD)


@dp.callback_query(F.data.startswith("support:"))
async def support_thought(callback: CallbackQuery, state: FSMContext) -> None:
    try:
        thought_id = int(callback.data.split(":", maxsplit=1)[1])
    except (ValueError, IndexError):
        await callback.answer("Не получилось обработать запрос.", show_alert=True)
        return

    author_id = await db.get_thought_author(thought_id)
    if not author_id:
        await callback.answer("Мысль уже удалена.", show_alert=True)
        return

    await state.set_state(Form.writing_support)
    await state.update_data(current_thought_id=thought_id, current_author_id=author_id)
    await bot.send_message(
        callback.from_user.id,
        "💌 Напиши слова поддержки. Я передам автору мысли.",
        reply_markup=CANCEL_KEYBOARD,
    )
    await callback.answer()


@dp.message(Form.writing_support)
async def receive_support(message: Message, state: FSMContext) -> None:
    if message.text == Buttons.MAIN_MENU:
        await state.clear()
        await send_main_menu(message, "Главное меню")
        return

    text = (message.text or "").strip()
    if not text:
        await message.answer(
            "Сообщение пустое. Напиши, что хочешь сказать автору, или нажми 'Главное меню'.",
            reply_markup=CANCEL_KEYBOARD,
        )
        return

    data = await state.get_data()
    thought_id = data.get("current_thought_id")
    author_id = data.get("current_author_id")

    if not thought_id or not author_id:
        await state.clear()
        await send_main_menu(message, "Мысль не найдена. Попробуй ещё раз.")
        return

    try:
        await db.save_support(thought_id, message.from_user.id, text)
        support_count = await db.count_supports(thought_id)
    except Exception:
        logging.exception("Failed to save support")
        await state.clear()
        await send_main_menu(message, "Не удалось отправить поддержку. Попробуй позже.")
        return

    try:
        await bot.send_message(
            author_id,
            f"🌟 Кто-то поддержал твою мысль:\n\n\"{text}\"",
        )
        if support_count in {3, 5, 10}:
            await bot.send_message(
                author_id,
                f"🧡 Твою мысль уже поддержали {support_count} раз(а).\nТы точно не один.",
            )
    except Exception:
        logging.exception("Failed to notify author about support")

    await state.clear()
    await send_main_menu(message, "✅ Поддержка отправлена!")


@dp.message()
async def fallback(message: Message) -> None:
    await send_main_menu(
        message,
        "🤔 Я тебя не понял. Нажми на одну из кнопок ниже:",
    )


async def main() -> None:
    await db.init_db()
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
