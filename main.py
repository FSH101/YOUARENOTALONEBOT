
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
import asyncio
import os
import db

TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()

# User states to track conversation flow
user_states = {}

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
    await message.answer("✍️ Напиши свою мысль. Когда пришлёшь — я покажу тебе чужую.")
    user_states[message.from_user.id] = "waiting_for_thought"

@dp.message(F.text == "👂 Услышать мысль")
async def button_hear(message: types.Message):
    result = await db.get_random_thought()
    if result:
        thought_id, thought_text = result
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❤️ Поддержать", callback_data=f"support_{thought_id}")]
        ])
        await message.answer(f"🎧 Мысль кого-то:\n\n\"{thought_text}\"", reply_markup=keyboard)
    else:
        await message.answer("😔 Пока мыслей нет. Напиши свою первым!", reply_markup=main_menu())

# === ОБРАБОТКА ПОДДЕРЖКИ ===
@dp.callback_query(F.data.startswith("support_"))
async def support_thought(callback: types.CallbackQuery):
    thought_id = int(callback.data.split("_")[1])
    await callback.message.answer("💌 Напиши слова поддержки. Я передам автору мысли.")
    user_states[callback.from_user.id] = f"sending_support_{thought_id}"
    await callback.answer()

# === ОБРАБОТКА ТЕКСТОВЫХ СООБЩЕНИЙ ===
@dp.message(F.text)
async def handle_text(message: types.Message):
    user_id = message.from_user.id
    user_state = user_states.get(user_id)
    
    if user_state == "waiting_for_thought":
        # Save the thought and show a random one
        await db.save_thought(user_id, message.text)
        result = await db.get_random_thought()
        if result:
            thought_id, thought_text = result
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❤️ Поддержать", callback_data=f"support_{thought_id}")]
            ])
            await message.answer(f"🫂 Мысль другого человека:\n\n\"{thought_text}\"", reply_markup=keyboard)
        else:
            await message.answer("Пока мыслей нет. Ты стал первым 💬", reply_markup=main_menu())
        
        # Clear user state
        user_states[user_id] = None
        
    elif user_state and user_state.startswith("sending_support_"):
        # Send support message to the author
        thought_id = int(user_state.split("_")[2])
        author_id = await db.get_thought_author(thought_id)
        if author_id:
            try:
                await bot.send_message(author_id, f"🌟 Кто-то поддержал твою мысль и написал:\n\n\"{message.text}\"")
            except:
                pass  # User might have blocked the bot
        await message.answer("✅ Поддержка отправлена!", reply_markup=main_menu())
        
        # Clear user state
        user_states[user_id] = None
        
    else:
        # Fallback message
        await message.answer(
            "🤔 Я тебя не понял. Выбери действие ниже:",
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
