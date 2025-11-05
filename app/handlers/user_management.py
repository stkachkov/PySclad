import aiosqlite

from aiogram import F, Router, types, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from app.config import UserRole
from app.handlers.common import set_user_commands
from app.keyboards.keyboards import create_users_keyboard
from app.states.states import Form
from app.utils.utils import check_permission

router = Router()


@router.message(Command("list_users"))
async def cmd_list_users(message: types.Message, db: aiosqlite.Connection):
    user_id = message.from_user.id
    if not await check_permission(db, user_id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    async with db.execute(
        "SELECT user_id, full_name, role, is_blocked FROM users"
    ) as cursor:
        users = await cursor.fetchall()

    if not users:
        await message.answer("📋 Список пользователей пуст")
        return

    response = "📋 Список пользователей:\n"
    for user in users:
        user_id, full_name, role, is_blocked = user
        status = "Заблокирован" if is_blocked else "Активен"
        response += f"ID: {user_id}, Имя: {full_name}, Роль: {role}, Статус: {status}\n"

    await message.answer(response)


@router.message(Command("promote"))
async def cmd_promote(
    message: types.Message,
    state: FSMContext,
    db: aiosqlite.Connection,
    main_admin_id: int,
):
    if message.from_user.id != main_admin_id:
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    await state.set_state(Form.promote)
    keyboard = await create_users_keyboard(db, "promote", main_admin_id)
    if not keyboard.inline_keyboard:
        await message.answer(
            f"👥 Нет пользователей для повышения роли (только {UserRole.VISITOR} → {UserRole.WORKER} или {UserRole.WORKER} → {UserRole.ADMIN})."
        )
        await state.clear()
        return

    await message.answer(
        f"Выберите пользователя для повышения роли ({UserRole.VISITOR} → {UserRole.WORKER} или {UserRole.WORKER} → {UserRole.ADMIN}):",
        reply_markup=keyboard,
    )


@router.callback_query(F.data.startswith("promote_"), Form.promote)
async def process_promote(
    callback: types.CallbackQuery,
    state: FSMContext,
    db: aiosqlite.Connection,
    bot: Bot,
    main_admin_id: int,
):
    if callback.from_user.id != main_admin_id:
        await callback.answer("🚫 У вас нет прав для этой команды.")
        return

    target_id = int(callback.data.split("_")[1])
    async with db.execute(
        "SELECT role FROM users WHERE user_id = ?", (target_id,)
    ) as cursor:
        user = await cursor.fetchone()

    if not user:
        await callback.message.edit_text(f"❌ Пользователь ID {target_id} не найден.")
        await state.clear()
        return

    current_role = user[0]
    if current_role == UserRole.VISITOR:
        new_role = UserRole.WORKER
        await db.execute(
            "UPDATE users SET role = ? WHERE user_id = ? AND role = ?",
            (new_role, target_id, UserRole.VISITOR),
        )
    elif current_role == UserRole.WORKER:
        new_role = UserRole.ADMIN
        await db.execute(
            "UPDATE users SET role = ? WHERE user_id = ? AND role = ?",
            (new_role, target_id, UserRole.WORKER),
        )
    else:
        await callback.message.edit_text(
            f"❌ Пользователь ID {target_id} уже имеет максимальную роль '{UserRole.ADMIN}'."
        )
        await state.clear()
        return

    await db.commit()
    await set_user_commands(bot, target_id, new_role)
    await callback.message.edit_text(
        f"✅ Пользователь ID {target_id} повышен до роли '{new_role}'."
    )
    await state.clear()


@router.message(Command("demote"))
async def cmd_demote(
    message: types.Message,
    state: FSMContext,
    db: aiosqlite.Connection,
    main_admin_id: int,
):
    if message.from_user.id != main_admin_id:
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    await state.set_state(Form.demote)
    keyboard = await create_users_keyboard(db, "demote", main_admin_id)
    if not keyboard.inline_keyboard:
        await message.answer("👥 Нет пользователей для понижения роли.")
        await state.clear()
        return
    await message.answer(
        "Выберите пользователя для понижения роли:", reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("demote_"), Form.demote)
async def process_demote(
    callback: types.CallbackQuery,
    state: FSMContext,
    db: aiosqlite.Connection,
    bot: Bot,
    main_admin_id: int,
):
    if callback.from_user.id != main_admin_id:
        await callback.answer("🚫 У вас нет прав для этой команды.")
        return

    target_id = int(callback.data.split("_")[1])
    async with db.execute(
        "SELECT role FROM users WHERE user_id = ?", (target_id,)
    ) as cursor:
        user = await cursor.fetchone()

    if not user:
        await callback.message.edit_text(f"❌ Пользователь ID {target_id} не найден.")
        await state.clear()
        return

    current_role = user[0]
    if current_role == UserRole.ADMIN:
        new_role = UserRole.WORKER
        await db.execute(
            "UPDATE users SET role = ? WHERE user_id = ? AND role = ?",
            (new_role, target_id, UserRole.ADMIN),
        )
    elif current_role == UserRole.WORKER:
        new_role = UserRole.VISITOR
        await db.execute(
            "UPDATE users SET role = ? WHERE user_id = ? AND role = ?",
            (new_role, target_id, UserRole.WORKER),
        )
    else:
        await callback.message.edit_text(
            f"❌ Пользователь ID {target_id} уже имеет минимальную роль '{UserRole.VISITOR}'."
        )
        await state.clear()
        return

    await db.commit()
    await set_user_commands(bot, target_id, new_role)
    await callback.message.edit_text(
        f"✅ Пользователь ID {target_id} понижен до роли '{new_role}'."
    )
    await state.clear()


@router.message(Command("block"))
async def cmd_block(
    message: types.Message,
    state: FSMContext,
    db: aiosqlite.Connection,
    main_admin_id: int,
):
    if message.from_user.id != main_admin_id:
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    await state.set_state(Form.block)
    keyboard = await create_users_keyboard(db, "block", main_admin_id)
    if not keyboard.inline_keyboard:
        await message.answer("👥 Нет пользователей, которых можно заблокировать.")
        await state.clear()
        return
    await message.answer("Выберите пользователя для блокировки:", reply_markup=keyboard)


@router.callback_query(F.data.startswith("block_"), Form.block)
async def process_block(
    callback: types.CallbackQuery,
    state: FSMContext,
    db: aiosqlite.Connection,
    bot: Bot,
    main_admin_id: int,
):
    if callback.from_user.id != main_admin_id:
        await callback.answer("🚫 У вас нет прав для этой команды.")
        return

    target_id = int(callback.data.split("_")[1])
    cursor = await db.execute(
        "UPDATE users SET is_blocked = 1 WHERE user_id = ? AND is_blocked = 0",
        (target_id,),
    )
    await db.commit()

    if cursor.rowcount > 0:
        await set_user_commands(bot, target_id, UserRole.VISITOR)
        await callback.message.edit_text(
            f"✅ Пользователь ID {target_id} заблокирован."
        )
    else:
        await callback.message.edit_text(
            f"❌ Пользователь ID {target_id} не найден или уже заблокирован."
        )
    await state.clear()


@router.message(Command("unblock"))
async def cmd_unblock(
    message: types.Message,
    state: FSMContext,
    db: aiosqlite.Connection,
    main_admin_id: int,
):
    if message.from_user.id != main_admin_id:
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    await state.set_state(Form.unblock)
    keyboard = await create_users_keyboard(db, "unblock", main_admin_id)
    if not keyboard.inline_keyboard:
        await message.answer("👥 Нет пользователей, которых можно разблокировать.")
        await state.clear()
        return
    await message.answer(
        "Выберите пользователя для разблокировки:", reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("unblock_"), Form.unblock)
async def process_unblock(
    callback: types.CallbackQuery,
    state: FSMContext,
    db: aiosqlite.Connection,
    bot: Bot,
    main_admin_id: int,
):
    if callback.from_user.id != main_admin_id:
        await callback.answer("🚫 У вас нет прав для этой команды.")
        return

    target_id = int(callback.data.split("_")[1])
    async with db.execute(
        "SELECT role FROM users WHERE user_id = ?", (target_id,)
    ) as cursor:
        user = await cursor.fetchone()

    if not user:
        await callback.message.edit_text(f"❌ Пользователь ID {target_id} не найден.")
        await state.clear()
        return

    current_role = user[0]
    cursor = await db.execute(
        "UPDATE users SET is_blocked = 0 WHERE user_id = ? AND is_blocked = 1",
        (target_id,),
    )
    await db.commit()

    if cursor.rowcount > 0:
        await set_user_commands(bot, target_id, current_role)
        await callback.message.edit_text(
            f"✅ Пользователь ID {target_id} разблокирован."
        )
    else:
        await callback.message.edit_text(
            f"❌ Пользователь ID {target_id} не найден или не заблокирован."
        )
    await state.clear()
