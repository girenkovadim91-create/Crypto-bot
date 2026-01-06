from aiogram import Router, F
from aiogram.types import CallbackQuery

from src.services.scheduler import is_watching, toggle_watch
from src.keyboards import coin_actions_alerts

router = Router()

@router.callback_query(F.data.startswith("alerts:toggle:"))
async def alerts_toggle(call: CallbackQuery):
    """
    Формат data: alerts:toggle:{SYMBOL}:{TF}:{on|off}
    """
    try:
        _, _, symbol, timeframe, mode = call.data.split(":", 4)
    except Exception:
        await call.answer("Помилка формату.", show_alert=True)
        return

    enable = (mode == "on")
    toggle_watch(call.message.chat.id, symbol, timeframe, enabled=enable)

    alerts_on = is_watching(call.message.chat.id, symbol, timeframe)
    try:
        await call.message.edit_reply_markup(
            reply_markup=coin_actions_alerts(symbol, alerts_on)
        )
    except Exception:
        pass

    await call.answer("Алерти увімкнено." if enable else "Алерти вимкнено.")
