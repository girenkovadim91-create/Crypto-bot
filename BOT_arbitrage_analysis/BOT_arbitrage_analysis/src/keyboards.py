from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

# ---------- ГОЛОВНЕ МЕНЮ ----------

def main_menu() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Аналіз монет", callback_data="menu:coins")
    kb.button(text="📈 Аналіз графіків", callback_data="menu:charts")
    kb.button(text="📰 Новини та події", callback_data="menu:news")
    kb.button(text="💳 Купити VIP", callback_data="menu:buy_vip")
    kb.button(text="👤 Статус доступу", callback_data="menu:status")
    kb.adjust(2, 2, 1)
    return kb.as_markup()

# ---------- СЕРВІСНІ КНОПКИ ----------

def back_to_main() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(1)
    return kb.as_markup()

def interval_menu() -> InlineKeyboardMarkup:
    intervals = [
        ("10 хв", "10m"), ("30 хв", "30m"),
        ("1 год", "1h"), ("4 год", "4h"),
        ("8 год", "8h"), ("12 год", "12h"),
        ("16 год", "16h"), ("24 год", "24h"),
    ]
    kb = InlineKeyboardBuilder()
    for text, val in intervals:
        kb.button(text=text, callback_data=f"int:{val}")
    kb.adjust(2)
    return kb.as_markup()

# ---------- АНАЛІЗ ГРАФІКІВ (PRO) ----------

def charts_menu() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🧠 PRO-аналіз монети", callback_data="charts:pro_coin")
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(1, 1)
    return kb.as_markup()

def back_to_charts() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Назад до аналізу графіків", callback_data="menu:charts")
    kb.button(text="🏠 Головне меню", callback_data="menu:main")
    kb.adjust(1, 1)
    return kb.as_markup()

# ---------- АНАЛІЗ МОНЕТ ----------

def coins_root_menu() -> InlineKeyboardMarkup:
    """
    Підменю 'Аналіз монет':
    - Огляд усього ринку
    - Радар непопулярних (PRO)
    - Монети з X (watchlist)
    - Події ринку
    """
    kb = InlineKeyboardBuilder()
    kb.button(text="🌍 Огляд усього ринку", callback_data="coins:overview")
    kb.button(text="🚀 Радар непопулярних (PRO)", callback_data="coins:radar")
    kb.button(text="🧵 Монети з X (watchlist)", callback_data="coins:trending")
    kb.button(text="⚡ Події ринку", callback_data="coins:events")
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(1, 1, 1, 1, 1)
    return kb.as_markup()

def coins_menu() -> InlineKeyboardMarkup:
    coins = [
        ("BTC", "BTCUSDT"), ("ETH", "ETHUSDT"),
        ("SOL", "SOLUSDT"), ("TON", "TONUSDT"),
        ("BNB", "BNBUSDT"), ("XRP", "XRPUSDT"),
        ("DOGE", "DOGEUSDT"), ("LINK", "LINKUSDT"),
        ("ARB", "ARBUSDT"), ("OP", "OPUSDT"),
    ]
    kb = InlineKeyboardBuilder()
    for name, symbol in coins:
        kb.button(text=name, callback_data=f"coin:{symbol}")
    kb.adjust(2)
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(2, 1)
    return kb.as_markup()

def coin_actions(symbol: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Оновити", callback_data=f"coin_refresh:{symbol}")
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(2)
    return kb.as_markup()

def coin_actions_alerts(symbol: str, alerts_on: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Оновити", callback_data=f"coin_refresh:{symbol}")
    kb.button(text="🧠 Аналіз новин (X)", callback_data=f"coin_news:{symbol}")
    if alerts_on:
        kb.button(text="🔕 Вимкнути алерти", callback_data=f"alerts:toggle:{symbol}:1h:off")
    else:
        kb.button(text="🔔 Увімкнути алерти", callback_data=f"alerts:toggle:{symbol}:1h:on")
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(2, 2, 1)
    return kb.as_markup()

def trending_period_kb() -> InlineKeyboardMarkup:
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    kb = InlineKeyboardBuilder()
    kb.button(text="🕒 24 години", callback_data="trending:24h")
    kb.button(text="📅 7 днів", callback_data="trending:7d")
    kb.button(text="⬅️ Назад у монети", callback_data="menu:coins")
    kb.adjust(2, 1)
    return kb.as_markup()

# ---------- НОВИНИ / ПОДІЇ ----------

def news_root_kb() -> InlineKeyboardMarkup:
    """
    Очищене меню новин (без watchlist X).
    """
    kb = InlineKeyboardBuilder()
    kb.button(text="📰 Новини ринку", callback_data="news:market")
    kb.button(text="⚡ Події", callback_data="news:events")
    kb.button(text="🎯 Ідеї дня", callback_data="news:ideas")
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(1, 1, 1, 1)
    return kb.as_markup()

def game_stub_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Назад до новин", callback_data="menu:news")
    kb.button(text="🏠 Головне меню", callback_data="menu:main")
    kb.adjust(1, 1)
    return kb.as_markup()

# ---------- VIP / ОПЛАТА ----------

def vip_root_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="💳 Оплата карткою (Telegram)", callback_data="vip:card")
    kb.button(text="🪙 Оплата в крипті (USDT)", callback_data="vip:crypto")
    kb.button(text="⬅️ Назад у головне меню", callback_data="menu:main")
    kb.adjust(1, 1, 1)
    return kb.as_markup()
