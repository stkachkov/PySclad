from enum import Enum


class UserRole(str, Enum):
    VISITOR = "visitors"
    WORKER = "worker"
    ADMIN = "admin"
    MAIN_ADMIN = "main_admin"
