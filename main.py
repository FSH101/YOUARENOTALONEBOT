
<old_str>
import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command

TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer("👋 Привет! Это анонимное пространство. Нажми /поговорим или /услышать.")

@dp.message(Command("поговорим"))
async def talk(message: types.Message):
    await message.answer("💬 Расскажи, что у тебя на душе...")

@dp.message(Command("услышать"))
async def listen(message: types.Message):
    await message.answer("👂 Я слушаю тебя...")

async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
</old_str>
<new_str>
import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import db

TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

class ConversationState(StatesGroup):
    waiting_for_thought = State()

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "👋 Привет. Ты не один. Здесь можно безопасно делиться мыслями и читать чужие.\n\n"
        "🔹 /поговорим — если хочешь что-то сказать\n"
        "🔹 /услышать — если хочешь услышать чужую мысль"
    )

@dp.message(Command("поговорим"))
async def talk(message: types.Message, state: FSMContext):
    await message.answer("💬 Напиши свою мысль. Когда пришлёшь — я покажу тебе чью-то чужую.")
    await state.set_state(ConversationState.waiting_for_thought)

@dp.message(ConversationState.waiting_for_thought)
async def receive_thought(message: types.Message, state: FSMContext):
    await db.save_thought(message.text)
    random_thought = await db.get_random_thought()
    await message.answer(f"🫂 Вот мысль другого человека:\n\n\"{random_thought}\"")
    await state.clear()

@dp.message(Command("услышать"))
async def hear(message: types.Message):
    random_thought = await db.get_random_thought()
    await message.answer(f"🎧 Мысль кого-то:\n\n\"{random_thought}\"")

async def on_startup():
    await db.init_db()

async def main():
    logging.basicConfig(level=logging.INFO)
    await on_startup()
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
</new_str>
