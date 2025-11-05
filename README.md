# Telegram-бот для управления складом с визуализацией

Этот проект представляет собой комплексную систему для управления складскими запасами через Telegram-бота, дополненную десктопным приложением для визуализации работы склада в реальном времени.

## Особенности

- **Telegram-бот (`main.py`):**
  - Управление пользователями с системой ролей (посетитель, работник, администратор, главный администратор).
  - CRUD-операции для товаров, полок и заказов.
  - Ролевая модель доступа к командам (RBAC).
  - Асинхронная архитектура на базе `aiogram 3.x`.

- **Приложение-визуализатор (`visualization.py`):**
  - Графический интерфейс на `Pygame` для отображения схемы склада.
  - В реальном времени отслеживает новые заказы в базе данных.
  - Рассчитывает оптимальный маршрут для сбора заказа с помощью алгоритма A*.
  - Анимирует движение погрузчика по складу.
  - По завершении сборки отправляет уведомление пользователю в Telegram.

## Установка и запуск

### 1. Клонирование репозитория

```bash
git clone <URL репозитория>
cd <папка проекта>
```

### 2. Создание и активация виртуального окружения

```bash
python -m venv .venv
source .venv/bin/activate
# Для Windows: .venv\Scripts\activate
```

### 3. Установка зависимостей

Все необходимые для работы приложения библиотеки перечислены в `requirements.txt`.

```bash
pip install -r requirements.txt
```

Для разработки и форматирования кода установите также зависимости для разработки:

```bash
pip install -r dev-requirements.txt
```

### 4. Настройка конфигурации

Создайте файл `.env` в корневой папке проекта, скопировав в него содержимое файла `.env.example` (если он есть) или создав с нуля. Заполните его вашими данными:

```env
# Токен вашего Telegram-бота, полученный от @BotFather
BOT_TOKEN="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"

# ID пользователя Telegram, который будет главным администратором
MAIN_ADMIN_ID="987654321"

# Путь к файлу базы данных
DB_PATH="data/Sclad.db"
```

### 5. Запуск

Система состоит из двух частей, которые нужно запускать как отдельные процессы (в разных окнах терминала).

**А. Запуск Telegram-бота:**

```bash
python main.py
```

**Б. Запуск визуализации:**

```bash
python visualization.py
```

После запуска бота вы можете начать с ним взаимодействовать в Telegram. После запуска визуализатора откроется окно, в котором будет отображаться симуляция обработки создаваемых заказов.

## Обзор ролей и команд

- **visitors:** Может только зарегистрироваться (`/start`).
- **worker:** Может управлять товарами и заказами.
- **admin:** Все права `worker` + управление полками и очистка базы данных.
- **main_admin:** Все права `admin` + управление ролями и блокировкой пользователей.

Полный список доступных команд можно получить у бота с помощью команды `/my_commands`.

## Структура базы данных

На случай, если вы захотите создать базу данных `Sclad.db` вручную, вот SQL-код для создания всех необходимых таблиц:

```sql
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'visitors',
    is_blocked INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    status TEXT DEFAULT 'pending',
    user_id INTEGER
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY(order_id) REFERENCES orders(id),
    FOREIGN KEY(product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    weight REAL NOT NULL,
    shelf_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY(shelf_id) REFERENCES shelves(id)
);

CREATE TABLE IF NOT EXISTS shelves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL
);
```