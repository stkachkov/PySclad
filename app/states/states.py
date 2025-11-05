from aiogram.fsm.state import State, StatesGroup


class Form(StatesGroup):
    delete_product = State()
    edit_product = State()
    create_order = State()
    add_shelf = State()
    delete_shelf = State()
    add_product = State()
    register = State()
    promote = State()
    demote = State()
    block = State()
    unblock = State()
