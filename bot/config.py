# config.py - Конфигурация бота
from dataclasses import dataclass
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()


@dataclass
class BotConfig:
    bot_token: str
    admin_ids: list[int]
    db_config: dict
    
    @classmethod
    def from_env(cls):
        return cls(
            bot_token=os.getenv("BOT_TOKEN", ""),
            admin_ids=[int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x],
            db_config={
                "host": os.getenv("DB_HOST", "localhost"),
                "port": int(os.getenv("DB_PORT", "5432")),
                "database": os.getenv("DB_NAME", "cpti_bot"),
                "user": os.getenv("DB_USER", "postgres"),
                "password": os.getenv("DB_PASSWORD", "postgres")
            }
        )


config = BotConfig.from_env()
