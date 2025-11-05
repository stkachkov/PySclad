import asyncio
import logging
import aiosqlite
from aiogram import Router, types, Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BotCommand, BotCommandScopeChat

from app.config import UserRole
from app.states.states import Form

router = Router()

# --- Command Lists ---
VISITOR_COMMANDS = [
    BotCommand(command="/start", description="Запустить бота"),
]
WORKER_COMMANDS = VISITOR_COMMANDS + [
    BotCommand(command="/my_commands", description="Показать доступные команды"),
    BotCommand(command="/add_product", description="Добавить товар"),
    BotCommand(command="/list_products", description="Список товаров"),
    BotCommand(command="/edit_product", description="Изменить количество"),
    BotCommand(command="/delete_product", description="Удалить товар"),
    BotCommand(command="/order", description="Создать заказ"),
    BotCommand(command="/list_orders", description="Активные заказы"),
    BotCommand(command="/list_shelves", description="Список полок"),
    BotCommand(command="/show_shelf_layout", description="Показать расположение полок"),
    BotCommand(command="/list_users", description="Список пользователей"),
]
ADMIN_COMMANDS = WORKER_COMMANDS + [
    BotCommand(command="/add_shelf", description="Добавить полку"),
    BotCommand(command="/delete_shelf", description="Удалить полку"),
    BotCommand(command="/clear_products", description="Очистить таблицу товаров"),
    BotCommand(command="/clear_shelves", description="Очистить таблицу полок"),
    BotCommand(command="/clear_orders", description="Очистить таблицы заказов"),
    BotCommand(command="/clear_all", description="Очистить всю базу данных"),
]
MAIN_ADMIN_COMMANDS = ADMIN_COMMANDS + [
    BotCommand(command="/promote", description="Повысить роль пользователя"),
    BotCommand(command="/demote", description="Понизить роль пользователя"),
    BotCommand(command="/block", description="Заблокировать пользователя"),
    BotCommand(command="/unblock", description="Разблокировать пользователя"),
]

COMMANDS_BY_ROLE = {
    UserRole.VISITOR: VISITOR_COMMANDS,
    UserRole.WORKER: WORKER_COMMANDS,
    UserRole.ADMIN: ADMIN_COMMANDS,
    UserRole.MAIN_ADMIN: MAIN_ADMIN_COMMANDS,
}


async def set_user_commands(bot: Bot, user_id: int, role: UserRole):
    """Устанавливает команды для пользователя в зависимости от его роли."""
    commands = COMMANDS_BY_ROLE.get(role, VISITOR_COMMANDS)
    await bot.set_my_commands(commands, scope=BotCommandScopeChat(chat_id=user_id))


@router.message(Command("start"))
async def cmd_start(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection, bot: Bot
):
    try:
        user_id = message.from_user.id
        async with db.execute(
            "SELECT role, is_blocked FROM users WHERE user_id = ?", (user_id,)
        ) as cursor:
            user = await cursor.fetchone()

        if not user:
            await state.set_state(Form.register)
            await message.answer(
                "Введите ваше имя в формате Фамилия Имя (например, Иванов Иван):"
            )
            return

        role_str, is_blocked = user
        role = UserRole(role_str)  # Convert string to UserRole enum
        if is_blocked:
            await message.answer(
                "🚫 Ваш аккаунт заблокирован. Обратитесь к администратору."
            )
            return

        await set_user_commands(bot, user_id, role)

        if role == UserRole.VISITOR:
            await message.answer(
                f"👋 Вы зарегистрированы, но у вас роль '{UserRole.VISITOR}'. "
                "Доступ к командам ограничен. Обратитесь к главному администратору для повышения роли."
            )
            return

        await message.answer(
            "👋 Привет! Добро пожаловать в систему управления складом!\n\n"
            "Используйте меню или команду /my_commands для просмотра доступных команд."
        )
    except TelegramNetworkError as e:
        logging.error(f"Сетевая ошибка при отправке сообщения: {e}")
        await asyncio.sleep(5)
        await cmd_start(message, state, db, bot)


@router.message(Form.register)
async def process_register(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection, bot: Bot
):
    try:
        user_id = message.from_user.id
        full_name = message.text.strip()

        parts = full_name.split()
        if len(parts) != 2:
            await message.answer(
                "❌ Формат должен быть: Фамилия Имя (например, Иванов Иван). Попробуйте снова."
            )
            return

        await db.execute(
            "INSERT INTO users (user_id, full_name, role) VALUES (?, ?, ?)",
            (user_id, full_name, UserRole.VISITOR.value),
        )
        await db.commit()
        await set_user_commands(bot, user_id, UserRole.VISITOR)
        await message.answer(
            f"✅ Вы зарегистрированы как {full_name}!\n\n"
            f"👋 У вас роль '{UserRole.VISITOR}'. Доступ к командам ограничен. "
            "Обратитесь к главному администратору для повышения роли."
        )
        await state.clear()
    except TelegramNetworkError as e:
        logging.error(f"Сетевая ошибка при отправке сообщения: {e}")
        await asyncio.sleep(5)
        await process_register(message, state, db, bot)
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")
        await state.clear()


@router.message(Command("my_commands"))
async def cmd_my_commands(message: types.Message, db: aiosqlite.Connection, bot: Bot):
    try:
        user_id = message.from_user.id
        async with db.execute(
            "SELECT role, full_name, is_blocked FROM users WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            user = await cursor.fetchone()

        if not user:
            await message.answer(
                "📋 Вы не зарегистрированы. Используйте /start для регистрации."
            )
            return

        role_str, full_name, is_blocked = user
        role = UserRole(role_str)  # Convert string to UserRole enum

        if is_blocked:
            await message.answer(
                "🚫 Ваш аккаунт заблокирован. Обратитесь к администратору."
            )
            return

        await set_user_commands(bot, user_id, role)

        header = f"👤 Ваше имя: {full_name}\n🎓 Ваша роль: {role.value}\n\n"
        commands = COMMANDS_BY_ROLE.get(role)

        if not commands or role == UserRole.VISITOR:
            await message.answer(
                header
                + "📋 У вас нет доступа к командам, кроме /start. Обратитесь к главному администратору."
            )
            return

        command_list = "\n".join(
            [f"- {cmd.command} - {cmd.description}" for cmd in commands]
        )
        response = header + "📋 Доступные команды:\n" + command_list
        await message.answer(response)

    except TelegramNetworkError as e:
        logging.error(f"Сетевая ошибка при отправке сообщения: {e}")
        await asyncio.sleep(5)
        await cmd_my_commands(message, db, bot)
