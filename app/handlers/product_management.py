import aiosqlite
from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from app.config import UserRole
from app.states.states import Form
from app.utils.utils import check_permission

router = Router()


@router.message(Command("add_product"))
async def cmd_add_product(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    await state.set_state(Form.add_product)
    await message.answer(
        "Введите данные товаров в одном сообщении, каждая строка — новый товар в формате:\n"
        "<Название> <Вес> <Полка> <Количество>\n"
        "Пример:\n"
        "Гайки 0.5 1 100\n"
        "Болты 0.3 1 50"
    )


@router.message(Form.add_product)
async def process_add_product(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        await state.clear()
        return

    lines = message.text.strip().split("\n")
    if not lines or all(line.strip() == "" for line in lines):
        await message.answer("❌ Вы не ввели ни одного товара")
        await state.clear()
        return

    success_count = 0
    error_messages = []
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            name, weight, shelf_id, quantity = line.split()
            shelf_id = int(shelf_id)
            quantity = int(quantity)
            async with db.execute(
                "SELECT id FROM shelves WHERE id = ?", (shelf_id,)
            ) as cursor:
                if not await cursor.fetchone():
                    error_messages.append(
                        f"❌ Товар {i}: Полка с ID {shelf_id} не существует"
                    )
                    continue
            await db.execute(
                "INSERT INTO products (name, weight, shelf_id, quantity) VALUES (?, ?, ?, ?)",
                (name, float(weight), shelf_id, quantity),
            )
            success_count += 1
        except Exception as e:
            error_messages.append(f"❌ Товар {i}: Ошибка формата или данных: {str(e)}")

    await db.commit()
    response = f"✅ Успешно добавлено товаров: {success_count}\n"
    if error_messages:
        response += "Ошибки:\n" + "\n".join(error_messages)
    await message.answer(response)
    await state.clear()


@router.message(Command("list_products"))
async def cmd_list_products(message: types.Message, db: aiosqlite.Connection):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    async with db.execute(
        "SELECT p.id, p.name, p.weight, p.shelf_id, p.quantity, s.x, s.y FROM products p LEFT JOIN shelves s ON p.shelf_id = s.id"
    ) as cursor:
        products = await cursor.fetchall()

    if not products:
        await message.answer("📦 Список товаров пуст")
        return

    response = "📦 Список товаров:\n"
    for product in products:
        response += (
            f"ID: {product[0]}\n"
            f"Название: {product[1]}\n"
            f"Вес: {product[2]} кг\n"
            f"Полка ID: {product[3]}, Координаты: ({product[5]}, {product[6]})\n"
            f"Количество: {product[4]}\n\n"
        )
    await message.answer(response)


@router.message(Command("delete_product"))
async def cmd_delete_product(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    await state.set_state(Form.delete_product)
    await message.answer("Введите ID товара для удаления:")


@router.message(Form.delete_product)
async def process_delete_product(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        await state.clear()
        return

    try:
        product_id = int(message.text)
        async with db.execute(
            "SELECT shelf_id FROM products WHERE id = ?", (product_id,)
        ) as cursor:
            shelf_id_tuple = await cursor.fetchone()

        if not shelf_id_tuple:
            await message.answer(f"❌ Товар с ID {product_id} не найден")
            await state.clear()
            return

        await db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        await db.commit()
        await message.answer(
            f"🗑 Товар ID {product_id} удалён с полки {shelf_id_tuple[0]}!"
        )
    except ValueError:
        await message.answer("❌ Неверный ID товара.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")
    finally:
        await state.clear()


@router.message(Command("edit_product"))
async def cmd_edit_product(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    await state.set_state(Form.edit_product)
    await message.answer("Введите ID товара для изменения:")


@router.message(Form.edit_product)
async def process_edit_product(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        await state.clear()
        return

    try:
        product_id = int(message.text)
        async with db.execute(
            "SELECT p.id, p.name, p.quantity, s.id FROM products p LEFT JOIN shelves s ON p.shelf_id = s.id WHERE p.id = ?",
            (product_id,),
        ) as cursor:
            product = await cursor.fetchone()

        if not product or not product[3]:
            await message.answer(
                f"❌ Товар с ID {product_id} не найден или полка не существует"
            )
            await state.clear()
            return

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="➕ Увеличить", callback_data=f"inc_{product_id}"
                    ),
                    InlineKeyboardButton(
                        text="➖ Уменьшить", callback_data=f"dec_{product_id}"
                    ),
                ]
            ]
        )
        await message.answer(
            f"Товар: {product[1]}\nКоличество: {product[2]}\nПолка ID: {product[3]}",
            reply_markup=keyboard,
        )
    except ValueError:
        await message.answer("❌ Неверный ID товара.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")
    finally:
        await state.clear()


@router.callback_query(F.data.startswith(("inc_", "dec_")))
async def process_callback(callback: types.CallbackQuery, db: aiosqlite.Connection):
    if not await check_permission(db, callback.from_user.id, UserRole.WORKER):
        await callback.answer("🚫 У вас нет прав для этой команды.")
        return

    action, product_id_str = callback.data.split("_")
    product_id = int(product_id_str)

    async with db.execute(
        "SELECT quantity, shelf_id FROM products WHERE id = ?", (product_id,)
    ) as cursor:
        product = await cursor.fetchone()

    if not product:
        await callback.answer("❌ Товар не найден")
        return

    async with db.execute(
        "SELECT id FROM shelves WHERE id = ?", (product[1],)
    ) as cursor:
        if not await cursor.fetchone():
            await callback.answer("❌ Полка не существует")
            return

    quantity = product[0]
    new_quantity = quantity + 1 if action == "inc" else max(0, quantity - 1)

    await db.execute(
        "UPDATE products SET quantity = ? WHERE id = ?", (new_quantity, product_id)
    )
    await db.commit()

    await callback.answer(f"✅ Новое количество: {new_quantity}")
    await callback.message.edit_text(
        text=f"Товар ID {product_id}\nКоличество: {new_quantity}\nПолка ID: {product[1]}",
        reply_markup=callback.message.reply_markup,
    )
