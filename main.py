
from aiogram import Bot, Dispatcher, executor, types
import os

TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher(bot)

@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    await message.answer("👋 Привет! Это анонимное пространство. Нажми /поговорим или /услышать.")

@dp.message_handler(commands=['поговорим'])
async def talk(message: types.Message):
    await message.answer("💬 Расскажи мне что-нибудь! Я буду слушать анонимно.")

@dp.message_handler(commands=['услышать'])
async def listen(message: types.Message):
    await message.answer("👂 Я готов тебя выслушать. Пиши всё что хочешь!")

@dp.message_handler()
async def echo(message: types.Message):
    await message.answer(f"Получил твоё сообщение: {message.text}")

if __name__ == '__main__':
    if TOKEN:
        print("🤖 Бот запускается...")
        executor.start_polling(dp, skip_updates=True)
    else:
        print("❌ Ошибка: BOT_TOKEN не найден в переменных окружения")
