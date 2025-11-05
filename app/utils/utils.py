import aiosqlite

from app.config import UserRole


async def check_permission(
    db: aiosqlite.Connection, user_id: int, required_role: UserRole
) -> bool:
    async with db.execute(
        "SELECT role, is_blocked FROM users WHERE user_id = ?", (user_id,)
    ) as cursor:
        user = await cursor.fetchone()
    if not user:
        return False
    role, is_blocked = user
    if is_blocked:
        return False

    role_hierarchy = {
        UserRole.MAIN_ADMIN: 3,
        UserRole.ADMIN: 2,
        UserRole.WORKER: 1,
        UserRole.VISITOR: 0,
    }

    required_level = role_hierarchy.get(required_role, -1)
    current_level = role_hierarchy.get(role, -1)
    return current_level >= required_level
