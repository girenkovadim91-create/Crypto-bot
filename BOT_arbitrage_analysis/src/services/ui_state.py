# src/services/ui_state.py

from typing import Dict, Optional, Set

# Памʼятаємо останнє "головне меню" для кожного чату
_LAST_MAIN_MENU: Dict[int, int] = {}

# Чати, де ми очікуємо символ монети для PRO-аналізу
_PRO_SYMBOL_WAIT: Set[int] = set()


def set_last_main_menu(chat_id: int, message_id: int) -> None:
    _LAST_MAIN_MENU[chat_id] = message_id


def get_last_main_menu(chat_id: int) -> Optional[int]:
    return _LAST_MAIN_MENU.get(chat_id)


def set_pro_symbol_wait(chat_id: int, flag: bool) -> None:
    """
    Якщо flag = True — наступне текстове повідомлення користувача
    будемо сприймати як символ монети для PRO-аналізу.
    """
    if flag:
        _PRO_SYMBOL_WAIT.add(chat_id)
    else:
        _PRO_SYMBOL_WAIT.discard(chat_id)


def is_pro_symbol_wait(chat_id: int) -> bool:
    """
    Повертає True, якщо для цього чату ми зараз чекаємо символ монети.
    """
    return chat_id in _PRO_SYMBOL_WAIT
