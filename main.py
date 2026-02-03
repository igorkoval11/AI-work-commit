"""
Точка входа - запуск бота
"""

import asyncio
import logging
from aiogram import Bot, Dispatcher

from config import settings
import database
from bot_handlers import router

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Главная функция запуска бота"""

    logger.info("Запуск бота...")

    # Инициализация базы данных
    logger.info("Инициализация базы данных...")
    await database.init_db()
    logger.info("База данных готова!")

    # Создание бота
    bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)

    # Создание диспетчера
    dp = Dispatcher()

    # Подключение роутера с handlers
    dp.include_router(router)

    logger.info("Бот запущен! Нажмите Ctrl+C для остановки.")

    # Запуск polling
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Бот остановлен.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Получен сигнал остановки")
