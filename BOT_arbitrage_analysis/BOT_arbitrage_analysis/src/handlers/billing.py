# src/handlers/billing.py

from aiogram import Router, F
from aiogram.types import CallbackQuery

from src.keyboards import vip_root_kb, back_to_main

router = Router()


# ===== КОРЕНЬ: "Купити VIP" =====

@router.callback_query(F.data == "menu:buy_vip")
async def open_vip_menu(call: CallbackQuery):
    """
    Екран з описом VIP і вибором способу оплати.
    """
    text = (
        "💳 Купити VIP-доступ BlockseerX\n\n"
        "Що дає VIP:\n"
        "• повні ШІ-коментарі без урізання тексту\n"
        "• доступ до PRO-радара непопулярних монет\n"
        "• розширений аналіз графіків (PRO)\n"
        "• більші ліміти на безкоштовні аналізи\n\n"
        "Оберіть спосіб оплати нижче:\n"
        "— карткою через офіційні платежі Telegram (пізніше підʼєднаємо провайдера)\n"
        "— напряму в USDT на крипто-гаманець.\n\n"
        "⚠️ Поки що тут демо-екран без реальної обробки оплати — "
        "ми лише готуємо структуру."
    )

    await call.message.edit_text(
        text,
        reply_markup=vip_root_kb(),
        parse_mode=None,
    )
    await call.answer()


# ===== ОПЛАТА КАРТКОЮ (TELEGRAM PAYMENTS, ДЕМО) =====

@router.callback_query(F.data == "vip:card")
async def vip_pay_card(call: CallbackQuery):
    """
    Демовий екран для оплати карткою через Telegram Payments.
    Пізніше сюди додамо реальну invoice / payment-посилання.
    """
    text = (
        "💳 Оплата карткою (через Telegram)\n\n"
        "У фінальній версії тут зʼявиться рахунок (invoice) Telegram, "
        "де ти зможеш оплатити VIP карткою / Apple Pay / Google Pay.\n\n"
        "Після успішної оплати бот автоматично активує тобі преміум.\n\n"
        "Поки що цей блок у режимі демо."
    )

    await call.message.edit_text(
        text,
        reply_markup=vip_root_kb(),
        parse_mode=None,
    )
    await call.answer()


# ===== ОПЛАТА В КРИПТІ (USDT), ДЕМО-ІНСТРУКЦІЯ =====

@router.callback_query(F.data == "vip:crypto")
async def vip_pay_crypto(call: CallbackQuery):
    """
    Інструкція з оплати в крипті.
    Поки що все вручну: користувач надсилає транзакцію, ти руками даєш VIP.
    Потім можна буде прикрутити автоматичний gateway.
    """
    # !!! ТУТ ВКАЖИ СВІЙ АДРЕС КРИПТО-ГАМАНЦЯ
    usdt_address = "YOUR_USDT_WALLET_ADDRESS_HERE"

    text = (
        "🪙 Оплата VIP в крипті (USDT)\n\n"
        "1️⃣ Надішли оплату в USDT на адресу:\n"
        f"`{usdt_address}`\n\n"
        "2️⃣ Після відправки скинь боту / в підтримку tx-hash або скрін "
        "транзакції.\n"
        "3️⃣ Після підтвердження оплати преміум буде активовано вручну.\n\n"
        "У майбутньому ми додамо автоматичну перевірку оплати через "
        "крипто-платіжний сервіс.\n\n"
        "⚠️ Памʼятай: нікому не відправляй seed-фрази або приватні ключі. "
        "Для оплати потрібна тільки адреса гаманця."
    )

    await call.message.edit_text(
        text,
        reply_markup=back_to_main(),
        parse_mode="Markdown",
    )
    await call.answer()
