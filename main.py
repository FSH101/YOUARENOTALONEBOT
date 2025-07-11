from aiogram import Bot, Dispatcher, executor, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
import asyncio
import os
import db

TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# === FSM состояния ===
class Form(StatesGroup):
    writing_thought = State()
    writing_support = State()
    current_thought_id = State()


# === Главное меню ===
def main_menu():
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(
        types.KeyboardButton("📝 Поговорить"),
        types.KeyboardButton("👂 Услышать мысль")
    )
    return keyboard


@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    await message.answer(
        "👋 Привет. Это бот *Ты не один*.\nЗдесь ты можешь делиться мыслями и читать чужие — абсолютно анонимно.",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )


@dp.message_handler(lambda m: m.text == "📝 Поговорить")
async def button_talk(message: types.Message, state: FSMContext):
    await Form.writing_thought.set()
    await message.answer("✍️ Напиши свою мысль. Когда пришлёшь — я покажу тебе чужую.")


@dp.message_handler(state=Form.writing_thought)
async def handle_thought(message: types.Message, state: FSMContext):
    await db.save_thought(message.from_user.id, message.text)
    result = await db.get_random_thought()
    if result:
        thought_id, thought_text = result
        await state.update_data(current_thought_id=thought_id)
        keyboard = InlineKeyboardMarkup().add(
            InlineKeyboardButton("❤️ Поддержать", callback_data=f"support_{thought_id}")
        )
        await message.answer(f"🫂 Мысль другого человека:\n\n\"{thought_text}\"", reply_markup=keyboard)
    else:
        await message.answer("Пока мыслей нет. Ты стал первым 💬", reply_markup=main_menu())
    await state.finish()


@dp.message_handler(lambda m: m.text == "👂 Услышать мысль")
async def button_hear(message: types.Message, state: FSMContext):
    result = await db.get_random_thought()
    if result:
        thought_id, thought_text = result
        await state.update_data(current_thought_id=thought_id)
        keyboard = InlineKeyboardMarkup().add(
            InlineKeyboardButton("❤️ Поддержать", callback_data=f"support_{thought_id}")
        )
        await message.answer(f"🎧 Мысль кого-то:\n\n\"{thought_text}\"", reply_markup=keyboard)
    else:
        await message.answer("😔 Пока мыслей нет. Напиши свою первым!", reply_markup=main_menu())


@dp.callback_query_handler(lambda c: c.data.startswith("support_"))
async def support_thought(callback: types.CallbackQuery, state: FSMContext):
    thought_id = int(callback.data.split("_")[1])
    await state.update_data(current_thought_id=thought_id)
    await Form.writing_support.set()
    await bot.send_message(callback.from_user.id, "💌 Напиши слова поддержки. Я передам автору мысли.")


@dp.message_handler(state=Form.writing_support)
async def receive_support(message: types.Message, state: FSMContext):
    data = await state.get_data()
    thought_id = data.get("current_thought_id")
    author_id = await db.get_thought_author(thought_id)

    if author_id:
        try:
            await bot.send_message(
                author_id,
                f"🌟 Кто-то поддержал твою мысль и написал:\n\n\"{message.text}\""
            )
        except:
            pass

    await message.answer("✅ Поддержка отправлена!", reply_markup=main_menu())
    await state.finish()


@dp.message_handler()
async def fallback(message: types.Message):
    await message.answer(
        "🤔 Я тебя не понял. Нажми на одну из кнопок ниже:",
        reply_markup=main_menu()
    )


async def on_startup(_):
    await db.init_db()


if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True, on_startup=on_startup)