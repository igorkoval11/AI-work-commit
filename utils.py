"""
Вспомогательные функции
"""

import re
import random
from typing import List, Dict
from datetime import datetime


def remove_tags(text: str) -> str:
    """
    Убирает служебные метки [NAME: ...], [GOAL: ...] из текста AI

    Args:
        text: Текст с метками

    Returns:
        Очищенный текст
    """
    # Удаляем все метки типа [NAME: ...]
    pattern = r'\[(?:NAME|GOAL|LEVEL|TARIFF):[^\]]*\]'
    cleaned = re.sub(pattern, '', text)

    # Убираем лишние пробелы
    cleaned = re.sub(r'\s+', ' ', cleaned)
    return cleaned.strip()


def format_conversation(messages: List[Dict]) -> str:
    """
    Форматирует историю переписки для отправки владельцу

    Args:
        messages: Список сообщений [{"role": "user", "content": "..."}, ...]

    Returns:
        Красиво оформленный текст переписки
    """
    formatted = []

    for msg in messages:
        role_name = "Пользователь" if msg["role"] == "user" else "Бот"
        formatted.append(f"{role_name}: {msg['content']}")

    return "\n".join(formatted)


def get_random_typing_delay() -> float:
    """
    Возвращает случайную задержку для имитации печатания

    Returns:
        Задержка в секундах (2-4 сек)
    """
    from config import settings
    return random.uniform(settings.TYPING_MIN_DELAY, settings.TYPING_MAX_DELAY)


def is_quiet_hours() -> bool:
    """
    Проверяет являются ли текущее время тихими часами

    Returns:
        True если сейчас тихие часы (не отправлять уведомления)
    """
    from config import settings

    current_hour = datetime.now().hour

    # Если тихие часы не пересекают полночь (например, 3-9)
    if settings.QUIET_HOURS_START < settings.QUIET_HOURS_END:
        return settings.QUIET_HOURS_START <= current_hour < settings.QUIET_HOURS_END

    # Если пересекают полночь (например, 23-6)
    return current_hour >= settings.QUIET_HOURS_START or current_hour < settings.QUIET_HOURS_END
