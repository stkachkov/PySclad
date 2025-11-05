import aiosqlite
from aiogram import Router, types
from aiogram.filters import Command

from app.config import UserRole
from app.utils.utils import check_permission

router = Router()


@router.message(Command("clear_products"))
async def cmd_clear_products(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    try:
        await db.execute("DELETE FROM products")
        await db.execute("DELETE FROM sqlite_sequence WHERE name = 'products'")
        await db.commit()
        await message.answer("🗑 Таблица товаров очищена! Счётчик ID сброшен.")
    except Exception as e:
        await message.answer(f"❌ Ошибка при очистке таблицы товаров: {str(e)}")


@router.message(Command("clear_shelves"))
async def cmd_clear_shelves(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    try:
        await db.execute("DELETE FROM shelves")
        await db.execute("DELETE FROM products")
        await db.execute("DELETE FROM sqlite_sequence WHERE name = 'shelves'")
        await db.execute("DELETE FROM sqlite_sequence WHERE name = 'products'")
        await db.commit()
        await message.answer(
            "🗑 Таблица полок очищена! (Товары также удалены из-за зависимости) Счётчики ID сброшены."
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка при очистке таблицы полок: {str(e)}")


@router.message(Command("clear_orders"))
async def cmd_clear_orders(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    try:
        await db.execute("DELETE FROM order_items")
        await db.execute("DELETE FROM orders")
        await db.execute("DELETE FROM sqlite_sequence WHERE name = 'orders'")
        await db.execute("DELETE FROM sqlite_sequence WHERE name = 'order_items'")
        await db.commit()
        await message.answer("🗑 Таблицы заказов очищены! Счётчики ID сброшены.")
    except Exception as e:
        await message.answer(f"❌ Ошибка при очистке таблиц заказов: {str(e)}")


@router.message(Command("clear_all"))
async def cmd_clear_all(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    try:
        await db.execute("DELETE FROM order_items")
        await db.execute("DELETE FROM orders")
        await db.execute("DELETE FROM products")
        await db.execute("DELETE FROM shelves")
        await db.execute("DELETE FROM sqlite_sequence WHERE name NOT IN ('users')")
        await db.commit()
        await message.answer(
            "🗑 Все таблицы базы данных очищены! (Таблица пользователей сохранена) Счётчики ID сброшены."
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка при очистке базы данных: {str(e)}")
