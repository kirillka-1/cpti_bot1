import asyncio
import logging
import os
import sys
from dotenv import load_dotenv
from maxapi import Bot, Dispatcher
from maxapi.types import BotStarted, MessageCreated

# Добавляем путь к папке bot, чтобы импортировать db.py
sys.path.append(os.path.join(os.path.dirname(__file__), 'bot'))
import asyncpg
from db import db

load_dotenv()
logging.basicConfig(level=logging.INFO)

# Токен MAX
MAX_TOKEN = os.getenv("MAX_BOT_TOKEN", "f9LHodD0cOIANkuAtS6lI3TeKHRHj-fxgv0w72sxEEYZDJZgJpFs1ykOWJMEkQHCUgsh7BiDI2TZ9jZLF_kk")

bot = Bot(token=MAX_TOKEN)
dp = Dispatcher()

# Подключение к БД (как в Telegram боте)
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "cpti_bot"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres")
}

async def get_user(tg_id: int):
    """Получить или создать пользователя (как в db.py)"""
    conn = await asyncpg.connect(**DB_CONFIG)
    user = await conn.fetchrow("SELECT * FROM users WHERE tg_id = $1", tg_id)
    if not user:
        await conn.execute("""
            INSERT INTO users (tg_id, role, interests, notify_settings_json)
            VALUES ($1, 'user', NULL, '{"notifications": true}')
        """, tg_id)
        user = await conn.fetchrow("SELECT * FROM users WHERE tg_id = $1", tg_id)
    await conn.close()
    return dict(user)

@dp.bot_started()
async def on_start(event: BotStarted):
    """Когда пользователь нажимает 'Начать' в MAX"""
    user = await get_user(event.user_id)
    await event.bot.send_message(
        chat_id=event.chat_id,
        text="👋 Добро пожаловать в CPTI Bot (MAX)!\n"
             "Ваш профиль синхронизирован с Telegram-ботом.\n"
             "Используйте /start для начала."
    )

@dp.message_created()
async def echo(event: MessageCreated):
    """Простой ответ"""
    if event.message.text == "/start":
        await event.message.answer(
            "👋 Привет! Я бот ЦПТИ.\n"
            "Доступные команды:\n"
            "/quiz - пройти квиз\n"
            "/vector - подобрать направление\n"
            "/help - помощь"
        )
    elif event.message.text == "/help":
        await event.message.answer(
            "📚 Помощь:\n"
            "/quiz - начать квиз\n"
            "/vector - векторинг\n"
            "Больше функций скоро!"
        )
    else:
        await event.message.answer(f"Вы написали: {event.message.text}")

async def main():
    logging.info("🚀 MAX Bot запускается...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())