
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
