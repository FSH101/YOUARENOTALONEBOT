    from aiogram import Bot, Dispatcher, executor, types
    import asyncio
    import os
    import db

    TOKEN = os.getenv("BOT_TOKEN")
    bot = Bot(token=TOKEN)
    dp = Dispatcher(bot)

    # === Главное меню ===
    def main_menu():
        keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
        buttons = [
            types.KeyboardButton("📝 Поговорить"),
            types.KeyboardButton("👂 Услышать мысль")
        ]
        keyboard.add(*buttons)
        return keyboard


    # === СТАРТ ===
    @dp.message_handler(commands=['start'])
    async def start(message: types.Message):
        await message.answer(
            "👋 Привет. Это бот *Ты не один*.\nЗдесь ты можешь делиться мыслями и читать чужие — абсолютно анонимно.",
            reply_markup=main_menu(),
            parse_mode="Markdown"
        )


    # === ГЛАВНОЕ МЕНЮ КНОПКАМИ ===
    @dp.message_handler(lambda m: m.text == "📝 Поговорить")
    async def button_talk(message: types.Message):
        await message.answer("✍️ Напиши свою мысль, тревогу или всё, что на душе. Я сохраню её и покажу тебе чужую.")

        @dp.message_handler()
        async def receive_thought(msg: types.Message):
            if msg.from_user.id == message.from_user.id:
                await db.save_thought(msg.text)
                random_thought = await db.get_random_thought()
                await msg.answer(f"🫂 Вот мысль другого человека:\n\n\"{random_thought}\"", reply_markup=main_menu())
                dp.message_handlers.unregister(receive_thought)


    @dp.message_handler(lambda m: m.text == "👂 Услышать мысль")
    async def button_hear(message: types.Message):
        random_thought = await db.get_random_thought()
        await message.answer(f"🎧 Мысль кого-то:\n\n\"{random_thought}\"", reply_markup=main_menu())


    # === ОБРАБОТКА НЕИЗВЕСТНЫХ СООБЩЕНИЙ ===
    @dp.message_handler()
    async def fallback(message: types.Message):
        await message.answer(
            "🤔 Я тебя не понял. Выбери действие ниже:",
            reply_markup=main_menu()
        )


    # === ЗАПУСК ===
    async def on_startup(_):
        await db.init_db()


    if __name__ == '__main__':
        executor.start_polling(dp, skip_updates=True, on_startup=on_startup)