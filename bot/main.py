# main.py - Запуск бота с Long Polling
import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Message, CallbackQuery, Update
from aiogram.fsm.storage.memory import MemoryStorage
from typing import Callable, Any

from config import config
from db import db
from handlers import router


# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Middleware для логирования
class LoggingMiddleware:
    async def __call__(self, handler: Callable, event: Update, data: dict):
        user_id = None
        username = None
        chat_id = None
        
        try:
            if event.message:
                user = event.message.from_user
                user_id = user.id if user else None
                username = user.username if user else None
                chat_id = event.message.chat.id
                text = event.message.text or event.message.caption or "[NO TEXT]"
                logger.info(f"📥 USER | ID:{user_id} | Chat:{chat_id} | Text: '{text}'")
                
            elif event.callback_query:
                user = event.callback_query.from_user
                user_id = user.id if user else None
                username = user.username if user else None
                chat_id = event.callback_query.message.chat.id if event.callback_query.message else None
                callback_data = event.callback_query.data
                logger.info(f"📥 CALLBACK | ID:{user_id} | Chat:{chat_id} | Data: '{callback_data}'")
            
            logger.info(f"🔄 PROCESSING | Handler: {handler.__name__}")
            
            result = await handler(event, data)
            
            logger.info(f"✅ SUCCESS | ID:{user_id}")
            return result
            
        except Exception as e:
            logger.error(f"❌ ERROR | ID:{user_id} | Error: {type(e).__name__}: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            raise


async def main():
    if not config.bot_token:
        logger.error("❌ BOT_TOKEN не установлен!")
        return
    
    logger.info("=" * 60)
    logger.info("🚀 ЗАПУСК CPTI BOT")
    logger.info("=" * 60)
    
    await db.connect()
    logger.info("✅ Подключение к БД установлено")
    
    bot = Bot(token=config.bot_token, parse_mode="HTML")
    dp = Dispatcher(storage=MemoryStorage())
    
    # Добавляем middleware
    dp.update.middleware(LoggingMiddleware())
    logger.info("✅ Logging middleware активирован")
    
    dp.include_router(router)
    logger.info("✅ Роутер подключен")
    
    logger.info("=" * 60)
    logger.info("🤖 Бот готов к работе!")
    logger.info("=" * 60)
    
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        logger.info("⛔ Остановка...")
    except Exception as e:
        logger.error(f"❌ CRITICAL ERROR: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        await bot.session.close()
        await db.disconnect()
        logger.info("✅ Бот остановлен")


if __name__ == "__main__":
    asyncio.run(main())
