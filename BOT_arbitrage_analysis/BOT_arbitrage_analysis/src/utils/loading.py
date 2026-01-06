# src/utils/loading.py
import asyncio
from typing import Awaitable, Callable


async def run_with_timer(
    bot,
    chat_id: int,
    worker: Callable[[], Awaitable[str]],
    prefix: str = "⏳ Завантаження…",
    timeout_sec: int = 60,
    tick: float = 1.0,
) -> str:
    msg = await bot.send_message(chat_id, f"{prefix} 00:00")
    start = asyncio.get_running_loop().time()

    async def _ticker():
        while True:
            await asyncio.sleep(tick)
            elapsed = int(asyncio.get_running_loop().time() - start)
            m, s = divmod(max(0, elapsed), 60)
            try:
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=msg.message_id,
                    text=f"{prefix} {m:02d}:{s:02d}",
                )
            except Exception:
                break

    t_task = asyncio.create_task(_ticker())
    try:
        result = await asyncio.wait_for(worker(), timeout=timeout_sec)
    except asyncio.TimeoutError:
        result = "⚠️ Не вдалося швидко зібрати тренд з X/медіа. Спробуй трохи пізніше."
    except Exception as e:
        result = f"⚠️ Помилка під час аналізу: {type(e).__name__}"
    finally:
        t_task.cancel()
        try:
            await bot.delete_message(chat_id, msg.message_id)
        except Exception:
            pass
    return result
