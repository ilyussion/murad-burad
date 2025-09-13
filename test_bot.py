import asyncio, os
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

TOKEN = os.getenv("BOT_TOKEN")  # .env можно не грузить, или подставь вручную строкой

bot = Bot(TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def on_start(m: Message):
    await m.answer("я на связи ✅")

@dp.message(Command("ping"))
async def on_ping(m: Message):
    await m.answer("pong 🏓")

async def main():
    me = await bot.get_me()
    print(f"Started as @{me.username}")
    await bot.delete_webhook(drop_pending_updates=True)
    print("Webhook deleted, starting polling...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
