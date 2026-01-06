from dataclasses import dataclass
from typing import List


@dataclass
class CoinSocialScore:
    symbol: str       # Тікер монети, наприклад BTC, SOL
    score: int        # 0–100, наскільки вона "гаряча"
    reason: str       # Коротке пояснення
    risk: str         # "low" / "medium" / "high"


def get_top_social_coins(window: str = "1h") -> List[CoinSocialScore]:
    """
    Поки що ЗАГЛУШКА.
    Потім тут буде:
      - вибірка твітів/новин за 'window'
      - агрегація по монетах
      - виклик GPT для розумної оцінки
    Зараз повертаємо статичний список, щоб протестувати формат.
    """

    dummy_coins = [
        CoinSocialScore(
            symbol="SOL",
            score=92,
            reason="Різке зростання згадок у топових акаунтів, обговорюють новий апдейт мережі.",
            risk="high",
        ),
        CoinSocialScore(
            symbol="BTC",
            score=88,
            reason="Класичний лідер ринку, багато обговорень через рух великих гаманців.",
            risk="medium",
        ),
        CoinSocialScore(
            symbol="JUP",
            score=84,
            reason="Згадують у контексті airdrop’ів та нових листингів на біржах.",
            risk="high",
        ),
        CoinSocialScore(
            symbol="ETH",
            score=81,
            reason="Обговорення стейкінгу та оновлень L2-рішень.",
            risk="medium",
        ),
        CoinSocialScore(
            symbol="TON",
            score=79,
            reason="Багато згадок через інтеграцію з Telegram-екосистемою.",
            risk="high",
        ),
        CoinSocialScore(
            symbol="LINK",
            score=76,
            reason="Згадуваність росте через апдейти оракулів і DeFi-протоколів.",
            risk="medium",
        ),
        CoinSocialScore(
            symbol="DOGE",
            score=72,
            reason="Знову хайпують меми та жарти, класичний спекулятивний рух.",
            risk="high",
        ),
        CoinSocialScore(
            symbol="ARB",
            score=69,
            reason="Обговорюють активність в екосистемі й нові протоколи на Arbitrum.",
            risk="medium",
        ),
        CoinSocialScore(
            symbol="OP",
            score=66,
            reason="Новини про розвиток Optimism та партнерства з проєктами L2.",
            risk="medium",
        ),
        CoinSocialScore(
            symbol="PEPE",
            score=63,
            reason="Мем-коін, який знову з’являється у трендових твітах.",
            risk="high",
        ),
    ]

    # Пізніше тут можна буде сортувати за score, фільтрувати по window тощо.
    return dummy_coins
