# src/services/news/sources.py

"""
Тут зберігаємо джерела для новин/подій/«ідей дня».

Поки що це просто списки урлів. Далі можна:
- писати окремий скрипт, який ходить у ці джерела та тягне заголовки,
- зберігати їх в БД,
- а бот через GPT буде давати стислий дайджест.
"""

# 1) Топові англомовні X/Twitter акаунти
TWITTER_GLOBAL_MAIN = [
    "https://x.com/intocryptoverse",
    "https://x.com/justinsuntron",
    "https://x.com/raoulgmi",
    "https://x.com/tyler",
    "https://x.com/vitalikbuterin",
    "https://x.com/saylor",
    "https://x.com/elonmusk",
    "https://x.com/APompliano",
    "https://x.com/Whale_alert",
    "https://x.com/WatcherGuru",
]

# 2) Основні крипто-медіа / аналітика
CRYPTO_NEWS_SITES = [
    "https://www.coindesk.com/",
    "https://cryptopotato.com/",
    "https://coingape.com/",
    "https://www.cointelegraph.com/",
    "https://coinmarketcap.com/",
    "https://www.coingecko.com/",
    "https://decrypt.co/",
    "https://beincrypto.com/",
    "https://u.today/",
    "https://bitcoinmagazine.com/",
]

# 3) UA / RU сегмент X/Twitter (скорочена вибірка)
TWITTER_UA_RU = [
    "https://x.com/cryptoukraine",
    "https://x.com/kunaexchange",
    "https://x.com/whitebit",
    "https://x.com/cryptorobik",
    "https://x.com/cryptotimeua",
    "https://x.com/cryptonews_ua",
    "https://x.com/cryptoworld_news",
]
