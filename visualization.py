import asyncio
import heapq
import logging
import math
import os

import aiosqlite
import pygame
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from dotenv import load_dotenv

# Инициализация Pygame
pygame.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Склад: Визуализация")

# --- КОНСТАНТЫ ---
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BLUE = (0, 0, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
GRAY = (200, 200, 200)

CART_SIZE = 25
SHELF_SIZE = 25
CART_SPEED = 1

UNLOAD_ZONE = (700, 500)

font = pygame.font.Font(None, 20)


# --- АЛГОРИТМЫ ПОИСКА ПУТИ ---
def heuristic(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def a_star(start, goal):
    open_set = [(0, start)]
    came_from = {}
    g_score = {start: 0}
    f_score = {start: heuristic(start, goal)}

    while open_set:
        _, current = heapq.heappop(open_set)
        if current == goal:
            path = []
            while current in came_from:
                path.append(current)
                current = came_from[current]
            path.append(start)
            return path[::-1]
        for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
            next_pos = (current[0] + dx * CART_SPEED, current[1] + dy * CART_SPEED)
            if 0 <= next_pos[0] < WIDTH and 0 <= next_pos[1] < HEIGHT:
                tentative_g_score = g_score[current] + 1
                if next_pos not in g_score or tentative_g_score < g_score[next_pos]:
                    came_from[next_pos] = current
                    g_score[next_pos] = tentative_g_score
                    f_score[next_pos] = tentative_g_score + heuristic(next_pos, goal)
                    heapq.heappush(open_set, (f_score[next_pos], next_pos))
    return []


def optimize_route(cart_pos, shelf_positions, unload_zone):
    unvisited = shelf_positions[:]
    route = [cart_pos]
    current = cart_pos

    while unvisited:
        next_point = min(unvisited, key=lambda p: heuristic(current, p))
        path = a_star(current, next_point)
        if path:
            route.extend(path[1:])
            current = next_point
            unvisited.remove(next_point)
        else:
            print(f"Не удалось найти путь от {current} до {next_point}")
            break

    path = a_star(current, unload_zone)
    if path:
        route.extend(path[1:])
    else:
        print(f"Не удалось найти путь от {current} до зоны выгрузки {unload_zone}")
    return route


# --- КЛАССЫ ---
class Cart:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.path = []
        self.current_target = None
        self.order_id = None
        self.user_id = None

    def move(self):
        if not self.path:
            return False
        target_x, target_y = self.path[0]
        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.hypot(dx, dy)
        if dist <= CART_SPEED:
            self.x, self.y = target_x, target_y
            self.path.pop(0)
        else:
            move_step = CART_SPEED / dist
            self.x += dx * move_step
            self.y += dy * move_step
        return True

    def set_path(self, path):
        self.path = path


# --- ГЛАВНЫЙ ЦИКЛ ---
async def main_loop():
    # Загрузка конфигурации
    load_dotenv()
    db_path = os.getenv("DB_PATH")
    bot_token = os.getenv("BOT_TOKEN")
    bot = Bot(token=bot_token)

    # Инициализация объектов
    cart = Cart(50, 50)
    running = True
    clock = pygame.time.Clock()

    try:
        async with aiosqlite.connect(db_path) as db:
            while running:
                # --- ОБРАБОТКА ЛОГИКИ ---

                # Проверка новых заказов
                async with db.execute(
                    "SELECT id, user_id FROM orders WHERE status = 'pending' LIMIT 1"
                ) as cursor:
                    order = await cursor.fetchone()

                if order and not cart.current_target:
                    cart.order_id, cart.user_id = order

                    async with db.execute(
                        "SELECT oi.product_id, p.shelf_id FROM order_items oi JOIN products p ON oi.product_id = p.id WHERE oi.order_id = ?",
                        (cart.order_id,),
                    ) as item_cursor:
                        items = await item_cursor.fetchall()

                    shelf_ids = [item[1] for item in items]

                    shelf_positions = []
                    if shelf_ids:
                        placeholders = ", ".join("?" for _ in shelf_ids)
                        async with db.execute(
                            f"SELECT x, y FROM shelves WHERE id IN ({placeholders})",
                            shelf_ids,
                        ) as shelf_cursor:
                            shelf_positions = await shelf_cursor.fetchall()

                    if shelf_positions:
                        cart.set_path(
                            optimize_route(
                                (int(cart.x), int(cart.y)), shelf_positions, UNLOAD_ZONE
                            )
                        )
                        cart.current_target = shelf_positions[0]
                    else:
                        # Если у товаров в заказе нет полок, сразу завершаем заказ
                        await db.execute(
                            "UPDATE orders SET status = 'completed' WHERE id = ?",
                            (cart.order_id,),
                        )
                        await db.commit()
                        if cart.user_id:
                            try:
                                await bot.send_message(
                                    cart.user_id,
                                    f"✅ Заказ #{cart.order_id} выполнен! (Нет товаров для сборки)",
                                )
                            except TelegramAPIError as e:
                                logging.error(f"Ошибка отправки сообщения: {e}")

                        cart.current_target = None
                        cart.order_id = None
                        cart.user_id = None
                        continue

                # Обработка событий Pygame
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False

                # Движение каретки
                if cart.current_target:
                    if not cart.move():  # Если путь закончился
                        if cart.order_id:
                            await db.execute(
                                "UPDATE orders SET status = 'completed' WHERE id = ?",
                                (cart.order_id,),
                            )
                            await db.commit()
                            if cart.user_id:
                                try:
                                    await bot.send_message(
                                        cart.user_id, f"✅ Заказ #{cart.order_id} выполнен!"
                                    )
                                except TelegramAPIError as e:
                                    logging.error(f"Ошибка отправки сообщения: {e}")

                            # Сброс состояния каретки
                            cart.current_target = None
                            cart.order_id = None
                            cart.user_id = None

                # --- ОТРИСОВКА ---
                screen.fill(WHITE)

                # Сетка
                for x in range(0, WIDTH, 25):
                    pygame.draw.line(screen, GRAY, (x, 0), (x, HEIGHT))
                for y in range(0, HEIGHT, 25):
                    pygame.draw.line(screen, GRAY, (0, y), (WIDTH, y))

                # Полки
                async with db.execute("SELECT id, x, y FROM shelves") as shelf_cursor:
                    async for shelf in shelf_cursor:
                        pygame.draw.rect(
                            screen, BLUE, (shelf[1], shelf[2], SHELF_SIZE, SHELF_SIZE)
                        )
                        text = font.render(f"ID:{shelf[0]}", True, BLACK)
                        screen.blit(text, (shelf[1], shelf[2] + SHELF_SIZE + 5))

                # Зона выгрузки
                pygame.draw.rect(
                    screen, GREEN, (UNLOAD_ZONE[0], UNLOAD_ZONE[1], 50, 50)
                )

                # Каретка
                pygame.draw.rect(
                    screen, RED, (int(cart.x), int(cart.y), CART_SIZE, CART_SIZE)
                )

                pygame.display.flip()

                clock.tick(60)
                await asyncio.sleep(1.0 / 60)

    finally:
        await bot.session.close()
        pygame.quit()


if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        print("Визуализация остановлена.")
