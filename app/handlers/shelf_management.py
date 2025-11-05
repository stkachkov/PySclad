import aiosqlite
import pygame
import os
from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile

from app.config import UserRole
from app.states.states import Form
from app.utils.utils import check_permission


# --- Pygame Constants ---
pygame.init()
FONT = pygame.font.Font(None, 20)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
GRAY = (200, 200, 200)
SHELF_SIZE = 25
UNLOAD_ZONE = (700, 500)


router = Router()


@router.message(Command("add_shelf"))
async def cmd_add_shelf(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    await state.set_state(Form.add_shelf)
    await message.answer(
        "Введите координаты полок в одном сообщении, каждая строка — новая полка в формате x y (например):\n"
        "100 200\n"
        "200 200"
    )


@router.message(Form.add_shelf)
async def process_add_shelf(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        await state.clear()
        return

    lines = message.text.strip().split("\n")
    if not lines or all(line.strip() == "" for line in lines):
        await message.answer("❌ Вы не ввели ни одной полки")
        await state.clear()
        return

    success_count = 0
    error_messages = []
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            x, y = map(int, line.split())
            await db.execute("INSERT INTO shelves (x, y) VALUES (?, ?)", (x, y))
            success_count += 1
        except Exception as e:
            error_messages.append(f"❌ Полка {i}: Ошибка формата или данных: {str(e)}")

    await db.commit()
    response = f"✅ Успешно добавлено полок: {success_count}\n"
    if error_messages:
        response += "Ошибки:\n" + "\n".join(error_messages)
    await message.answer(response)
    await state.clear()


@router.message(Command("list_shelves"))
async def cmd_list_shelves(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    async with db.execute("SELECT * FROM shelves") as cursor:
        shelves = await cursor.fetchall()

    if not shelves:
        await message.answer("📦 Список полок пуст")
        return

    response = "📦 Список полок:\n"
    for shelf in shelves:
        response += f"ID: {shelf[0]}, Координаты: ({shelf[1]}, {shelf[2]})\n"
    await message.answer(response)


@router.message(Command("delete_shelf"))
async def cmd_delete_shelf(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    await state.set_state(Form.delete_shelf)
    await message.answer("Введите ID полки для удаления:")


@router.message(Form.delete_shelf)
async def process_delete_shelf(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.ADMIN):
        await message.answer("🚫 У вас нет прав для этой команды.")
        await state.clear()
        return

    try:
        shelf_id = int(message.text)
        async with db.execute(
            "SELECT id FROM shelves WHERE id = ?", (shelf_id,)
        ) as cursor:
            if not await cursor.fetchone():
                await message.answer(f"❌ Полка с ID {shelf_id} не существует")
                await state.clear()
                return

        await db.execute("DELETE FROM shelves WHERE id = ?", (shelf_id,))
        await db.execute("DELETE FROM products WHERE shelf_id = ?", (shelf_id,))
        await db.commit()
        await message.answer(f"🗑 Полка ID {shelf_id} удалена!")
    except ValueError:
        await message.answer("❌ Неверный ID полки.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")
    finally:
        await state.clear()


@router.message(Command("show_shelf_layout"))
async def cmd_show_shelf_layout(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    try:
        screen = pygame.display.set_mode((800, 600))
        screen.fill(WHITE)

        # Draw grid and coordinates
        for x in range(0, 800, 25):
            pygame.draw.line(screen, GRAY, (x, 0), (x, 600))
            if x % 50 == 0:
                text = FONT.render(str(x), True, BLACK)
                screen.blit(text, (x, 0))
        for y in range(0, 600, 25):
            pygame.draw.line(screen, GRAY, (0, y), (800, y))
            if y % 50 == 0:
                text = FONT.render(str(y), True, BLACK)
                screen.blit(text, (0, y))

        # Draw shelves
        async with db.execute("SELECT * FROM shelves") as cursor:
            shelves = await cursor.fetchall()
        for shelf in shelves:
            pygame.draw.rect(
                screen, BLUE, (shelf[1], shelf[2], SHELF_SIZE, SHELF_SIZE)
            )
            text = FONT.render(f"ID:{shelf[0]}", True, BLACK)
            screen.blit(text, (shelf[1], shelf[2] + SHELF_SIZE + 5))

        # Draw unload zone
        pygame.draw.rect(screen, GREEN, (UNLOAD_ZONE[0], UNLOAD_ZONE[1], 50, 50))

        # Save and send image
        image_path = "shelf_layout.png"
        pygame.image.save(screen, image_path)
        pygame.quit()  # Quit pygame to free resources

        photo = FSInputFile(image_path)
        await message.answer_photo(photo, caption="📍 Расположение полок на складе")
        os.remove(image_path)

    except Exception as e:
        await message.answer(f"❌ Ошибка при создании изображения: {str(e)}")
