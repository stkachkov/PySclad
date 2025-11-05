import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

from app.db.database import init_db
from app.db.middleware import DbSessionMiddleware
from app.handlers import (
    admin_commands,
    common,
    order_management,
    product_management,
    shelf_management,
    user_management,
)


async def main():
    # Настройка логирования
    logging.basicConfig(level=logging.INFO)

    # Загрузка переменных окружения
    load_dotenv()

    # Инициализация бота с увеличенным таймаутом
    session = AiohttpSession(timeout=30)
    bot = Bot(token=os.getenv("BOT_TOKEN"), session=session)

    # Получение пути к БД из .env
    db_path = os.getenv("DB_PATH")

    # Инициализация хранилища и диспетчера
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Добавление middleware для сессий базы данных
    dp.update.middleware(DbSessionMiddleware(db_path=db_path))

    # Передача зависимостей в обработчики
    dp.workflow_data["MAIN_ADMIN_ID"] = int(os.getenv("MAIN_ADMIN_ID"))
    dp.workflow_data["bot"] = bot

    # Регистрация роутеров
    dp.include_router(common.router)
    dp.include_router(user_management.router)
    dp.include_router(product_management.router)
    dp.include_router(order_management.router)
    dp.include_router(shelf_management.router)
    dp.include_router(admin_commands.router)

    # Инициализация базы данных
    await init_db(db_path=db_path)

    # Запуск бота
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
