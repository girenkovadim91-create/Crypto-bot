# src/services/market/indicators.py
from __future__ import annotations
from typing import List, Tuple

def psar(
    highs: List[float],
    lows: List[float],
    step: float = 0.02,
    max_step: float = 0.2,
) -> Tuple[List[float], List[bool]]:
    """
    Parabolic SAR (PSAR).
    Повертає:
      - список psar значень
      - список тренду: True=bullish, False=bearish
    Реалізація достатня для твого use-case (аналіз 15m/1h/4h).
    """
    n = min(len(highs), len(lows))
    if n < 3:
        return [], []

    ps = [0.0] * n
    bull = [True] * n

    # стартуємо тренд за першим рухом
    bull[1] = (highs[1] + lows[1]) >= (highs[0] + lows[0])
    # EP (extreme point) та AF (acceleration factor)
    if bull[1]:
        ep = highs[1]
        ps[1] = lows[0]
    else:
        ep = lows[1]
        ps[1] = highs[0]
    af = step

    # перша точка (щоб не було нуля)
    ps[0] = ps[1]
    bull[0] = bull[1]

    for i in range(2, n):
        prev_ps = ps[i - 1]
        prev_bull = bull[i - 1]

        if prev_bull:
            # поточний psar
            cur_ps = prev_ps + af * (ep - prev_ps)
            # обмеження (psar не може бути вище останніх low)
            cur_ps = min(cur_ps, lows[i - 1], lows[i - 2])

            # перевірка розвороту
            if lows[i] < cur_ps:
                # flip -> bearish
                bull[i] = False
                ps[i] = ep  # при розвороті ставимо psar на попередній EP
                ep = lows[i]
                af = step
            else:
                bull[i] = True
                ps[i] = cur_ps
                # оновлюємо EP/AF
                if highs[i] > ep:
                    ep = highs[i]
                    af = min(max_step, af + step)

        else:
            cur_ps = prev_ps + af * (ep - prev_ps)
            cur_ps = max(cur_ps, highs[i - 1], highs[i - 2])

            if highs[i] > cur_ps:
                # flip -> bullish
                bull[i] = True
                ps[i] = ep
                ep = highs[i]
                af = step
            else:
                bull[i] = False
                ps[i] = cur_ps
                if lows[i] < ep:
                    ep = lows[i]
                    af = min(max_step, af + step)

    return ps, bull
