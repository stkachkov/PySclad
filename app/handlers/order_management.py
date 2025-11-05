import aiosqlite
from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from app.config import UserRole
from app.states.states import Form
from app.utils.utils import check_permission

router = Router()


@router.message(Command("order"))
async def cmd_create_order(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return
    await state.set_state(Form.create_order)
    await message.answer(
        "Введите товары в формате ID:Количество через запятую (например, 1:10,2:5):"
    )


@router.message(Form.create_order)
async def process_create_order(
    message: types.Message, state: FSMContext, db: aiosqlite.Connection
):
    if not await check_permission(db, message.from_user.id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        await state.clear()
        return

    try:
        items = message.text.split(",")
        order_items = []

        for item in items:
            product_id, quantity = map(int, item.strip().split(":"))

            async with db.execute(
                "SELECT quantity, shelf_id FROM products WHERE id = ?", (product_id,)
            ) as cursor:
                result = await cursor.fetchone()

            if not result:
                await message.answer(f"❌ Товар с ID {product_id} не найден")
                return

            if quantity > result[0]:
                await message.answer(f"❌ Недостаточно товара с ID {product_id}")
                return

            async with db.execute(
                "SELECT id FROM shelves WHERE id = ?", (result[1],)
            ) as cursor:
                if not await cursor.fetchone():
                    await message.answer(
                        f"❌ Полка с ID {result[1]} для товара {product_id} не существует"
                    )
                    return

            order_items.append((product_id, quantity))

        cursor = await db.execute(
            "INSERT INTO orders (status, user_id) VALUES ('pending', ?)",
            (message.from_user.id,),
        )
        order_id = cursor.lastrowid

        for product_id, quantity in order_items:
            await db.execute(
                "UPDATE products SET quantity = quantity - ? WHERE id = ?",
                (quantity, product_id),
            )
            await db.execute(
                "INSERT INTO order_items (order_id, product_id, quantity) VALUES (?, ?, ?)",
                (order_id, product_id, quantity),
            )

        await db.commit()
        await message.answer(
            f"✅ Заказ #{order_id} создан! Откройте визуализацию для отслеживания."
        )

    except (ValueError, IndexError):
        await message.answer(
            "❌ Неверный формат ввода. Используйте ID:Количество, например, 1:10,2:5"
        )
    except Exception as e:
        await db.rollback()
        await message.answer(f"❌ Ошибка при создании заказа: {str(e)}")
    finally:
        await state.clear()


@router.message(Command("list_orders"))
async def cmd_list_orders(message: types.Message, db: aiosqlite.Connection):
    user_id = message.from_user.id
    if not await check_permission(db, user_id, UserRole.WORKER):
        await message.answer("🚫 У вас нет прав для этой команды.")
        return

    async with db.execute(
        "SELECT id, status, user_id FROM orders WHERE status = 'pending'"
    ) as cursor:
        orders = await cursor.fetchall()

    if not orders:
        await message.answer("📋 Нет активных заказов")
        return

    response = "📋 Активные заказы:\n"
    is_admin = await check_permission(db, user_id, UserRole.ADMIN)

    for order in orders:
        order_id, status, user_id_order = order
        if user_id_order != user_id and not is_admin:
            continue

        async with db.execute(
            "SELECT oi.product_id, oi.quantity, p.shelf_id, s.x, s.y FROM order_items oi JOIN products p ON oi.product_id = p.id JOIN shelves s ON p.shelf_id = s.id WHERE oi.order_id = ?",
            (order_id,),
        ) as item_cursor:
            items = await item_cursor.fetchall()

        response += f"Заказ #{order_id} (Статус: {status}):\n"
        for item in items:
            response += (
                f" - Товар ID: {item[0]}\n"
                f"   Количество: {item[1]}\n"
                f"   Полка ID: {item[2]}, Координаты: ({item[3]}, {item[4]})\n"
            )
        response += "\n"

    await message.answer(response)
