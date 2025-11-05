import aiosqlite
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton



async def create_users_keyboard(
    db: aiosqlite.Connection, action: str, main_admin_id: int
):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])

    if action == "promote":
        sql_query = (
            "SELECT user_id, full_name FROM users WHERE role IN ('visitors', 'worker')"
        )
        params = ()
    elif action == "demote":
        sql_query = "SELECT user_id, full_name FROM users WHERE role IN ('admin', 'worker')"
        params = ()
    elif action == "block":
        sql_query = "SELECT user_id, full_name FROM users WHERE is_blocked = 0 AND user_id != ? AND role != 'main_admin'"
        params = (main_admin_id,)
    elif action == "unblock":
        sql_query = "SELECT user_id, full_name FROM users WHERE is_blocked = 1 AND user_id != ? AND role != 'main_admin'"
        params = (main_admin_id,)
    else:
        # Если действие неизвестно, возвращаем пустую клавиатуру
        return keyboard

    async with db.execute(sql_query, params) as cursor:
        users = await cursor.fetchall()

    for user in users:
        user_id, full_name = user
        # Исключаем главного администратора из списка
        if user_id == main_admin_id:
            continue
        button = InlineKeyboardButton(text=full_name, callback_data=f"{action}_{user_id}")
        keyboard.inline_keyboard.append([button])

    return keyboard

