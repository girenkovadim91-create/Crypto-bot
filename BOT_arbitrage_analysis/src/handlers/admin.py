from aiogram import Router, types
from aiogram.filters import Command, CommandObject
from src.config import settings
from src.services.db import (
    get_or_create_user,
    grant_premium,
    add_graph_credits,
    is_premium_active,
)
from src.services.db import (
    get_or_create_user,
    grant_premium,
    add_graph_credits,
    is_premium_active,
    revoke_premium,   # ← додати
)






router = Router()


def _is_admin(message: types.Message) -> bool:
    admin_id = settings.admin_id
    if admin_id is None:
        return False
    return message.from_user and message.from_user.id == admin_id


def _format_user_info(user: dict) -> str:
    prem_status = "активний ✅" if is_premium_active(user) else "неактивний ❌"
    premium_until = user["premium_until"] or "-"
    return (
        f"Користувач: {user['telegram_id']}\n"
        f"Преміум: {prem_status}\n"
        f"Преміум діє до: {premium_until}\n"
        f"Безкоштовних аналізів графіків: {user['free_graph_credits']}"
    )


@router.message(Command("user_status"))
async def cmd_user_status(message: types.Message, command: CommandObject):
    """
    /user_status                → показати свій статус
    /user_status 123456789      → статус вказаного telegram_id
    """
    if not _is_admin(message):
        return

    if command.args:
        try:
            tg_id = int(command.args.strip())
        except ValueError:
            await message.answer("⚠️ Формат: /user_status <telegram_id>", parse_mode=None)
            return
    else:
        tg_id = message.from_user.id  # type: ignore

    user = get_or_create_user(tg_id)
    text = "Статус користувача:\n\n" + _format_user_info(user)
    await message.answer(text, parse_mode=None)


@router.message(Command("grant_premium"))
async def cmd_grant_premium(message: types.Message, command: CommandObject):
    """
    /grant_premium <telegram_id> <days>
    """
    if not _is_admin(message):
        return

    if not command.args:
        await message.answer("⚠️ Формат: /grant_premium <telegram_id> <days>", parse_mode=None)
        return

    parts = command.args.split()
    if len(parts) != 2:
        await message.answer("⚠️ Формат: /grant_premium <telegram_id> <days>", parse_mode=None)
        return

    try:
        tg_id = int(parts[0])
        days = int(parts[1])
    except ValueError:
        await message.answer("⚠️ telegram_id і days мають бути числами.", parse_mode=None)
        return

    user = grant_premium(tg_id, days)
    text = "✅ Преміум видано.\n\n" + _format_user_info(user)
    await message.answer(text, parse_mode=None)


@router.message(Command("grant_credit"))
async def cmd_grant_credit(message: types.Message, command: CommandObject):
    """
    /grant_credit <telegram_id> <count>
    """
    if not _is_admin(message):
        return

    if not command.args:
        await message.answer("⚠️ Формат: /grant_credit <telegram_id> <count>", parse_mode=None)
        return

    parts = command.args.split()
    if len(parts) != 2:
        await message.answer("⚠️ Формат: /grant_credit <telegram_id> <count>", parse_mode=None)
        return

    try:
        tg_id = int(parts[0])
        count = int(parts[1])
    except ValueError:
        await message.answer("⚠️ telegram_id і count мають бути числами.", parse_mode=None)
        return

    user = add_graph_credits(tg_id, count)
    text = f"✅ Додано безкоштовних аналізів: {count}\n\n" + _format_user_info(user)
    await message.answer(text, parse_mode=None)

@router.message(Command("revoke_premium"))
async def cmd_revoke_premium(message: types.Message, command: CommandObject):
    """
    /revoke_premium <telegram_id>
    Приклад:
    /revoke_premium 605086291
    """
    if not _is_admin(message):
        return

    if not command.args:
        await message.answer("⚠️ Формат: /revoke_premium <telegram_id>", parse_mode=None)
        return

    try:
        tg_id = int(command.args.strip())
    except ValueError:
        await message.answer("⚠️ telegram_id має бути числом.", parse_mode=None)
        return

    user = revoke_premium(tg_id)
    text = "♻️ Преміум знято.\n\n" + _format_user_info(user)
    await message.answer(text, parse_mode=None)
