
import asyncio
import os
import db
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram import F

TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()

# === Главное меню ===
def main_menu():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Поговорить")],
            [KeyboardButton(text="👂 Услышать мысль")]
        ],
        resize_keyboard=True
    )
    return keyboard

# === СТАРТ ===
@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "👋 Привет. Это бот *Ты не один*.\nЗдесь ты можешь делиться мыслями и читать чужие — абсолютно анонимно.",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )

# === ГЛАВНОЕ МЕНЮ КНОПКАМИ ===
@dp.message(F.text == "📝 Поговорить")
async def button_talk(message: types.Message):
    await message.answer("✍️ Напиши свою мысль, тревогу или всё, что на душе. Я сохраню её и покажу тебе чужую.")
    
    # Store user state for next message
    user_states = {}
    user_states[message.from_user.id] = "waiting_for_thought"

@dp.message(F.text == "👂 Услышать мысль")
async def button_hear(message: types.Message):
    random_thought = await db.get_random_thought()
    await message.answer(f"🎧 Мысль кого-то:\n\n\"{random_thought}\"", reply_markup=main_menu())

# === ОБРАБОТКА ТЕКСТОВЫХ СООБЩЕНИЙ ===
@dp.message(F.text)
async def handle_text(message: types.Message):
    # Check if user is in "waiting_for_thought" state
    # For simplicity, we'll treat any text message as a thought to save
    await db.save_thought(message.text)
    random_thought = await db.get_random_thought()
    await message.answer(
        f"🫂 Вот мысль другого человека:\n\n\"{random_thought}\"", 
        reply_markup=main_menu()
    )

# === ЗАПУСК ===
async def on_startup():
    await db.init_db()

async def main():
    await on_startup()
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
