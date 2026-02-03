"""
Конфигурация бота
Загружает настройки из .env файла
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Настройки бота"""

    # Telegram
    TELEGRAM_BOT_TOKEN: str = Field(..., description="Токен Telegram бота")
    OWNER_CHAT_ID: int = Field(..., description="ID владельца в Telegram")

    # Groq AI
    GROQ_API_KEY: str = Field(..., description="Ключ Groq API")

    # Database
    DATABASE_PATH: str = Field(default="bot_database.db", description="Путь к базе данных")

    # Поведение бота
    TYPING_MIN_DELAY: float = Field(default=2.0, description="Минимальная задержка перед ответом (сек)")
    TYPING_MAX_DELAY: float = Field(default=4.0, description="Максимальная задержка перед ответом (сек)")
    BATCH_WAIT_TIME: float = Field(default=3.0, description="Время ожидания пачки сообщений (сек)")
    MAX_MESSAGES_PER_MINUTE: int = Field(default=10, description="Макс сообщений в минуту")

    # Тихие часы (не отправлять уведомления)
    QUIET_HOURS_START: int = Field(default=3, description="Начало тихих часов (час)")
    QUIET_HOURS_END: int = Field(default=9, description="Конец тихих часов (час)")

    # AI настройки
    AI_CONTEXT_LIMIT: int = Field(default=20, description="Макс сообщений для AI контекста")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Создаем глобальный объект настроек
settings = Settings()
