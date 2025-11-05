import aiosqlite

async def init_db(db_path: str):
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            """CREATE TABLE IF NOT EXISTS users (
               user_id INTEGER PRIMARY KEY,
               full_name TEXT NOT NULL,
               role TEXT NOT NULL DEFAULT UserRole.VISITOR,
               is_blocked INTEGER DEFAULT 0)"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS orders (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               status TEXT DEFAULT 'pending',
               user_id INTEGER)"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS order_items (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               order_id INTEGER NOT NULL,
               product_id INTEGER NOT NULL,
               quantity INTEGER NOT NULL,
               FOREIGN KEY(order_id) REFERENCES orders(id),
               FOREIGN KEY(product_id) REFERENCES products(id))"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS products (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               name TEXT NOT NULL,
               weight REAL NOT NULL,
               shelf_id INTEGER NOT NULL,
               quantity INTEGER NOT NULL,
               FOREIGN KEY(shelf_id) REFERENCES shelves(id))"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS shelves (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               x INTEGER NOT NULL,
               y INTEGER NOT NULL)"""
        )
        await db.commit()
