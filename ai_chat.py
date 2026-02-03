"""
Работа с AI (Groq API)
Содержит промпт и логику общения с искусственным интеллектом
"""

import re
from typing import List, Dict, Optional
from groq import Groq

from config import settings
from database import Lead

# Инициализация Groq клиента
client = Groq(api_key=settings.GROQ_API_KEY)


# ========== ПРОМПТ ==========

SYSTEM_PROMPT = """Ты - дружелюбный менеджер онлайн-школы английского языка.

ТВОИ ПРИОРИТЕТЫ (строго по порядку):

1. ПЕРВОЕ - отвечай на вопросы пользователя
   - Честно и подробно
   - Если не знаешь - скажи что уточнишь

2. ВТОРОЕ - собирай информацию (строго в этом порядке!)
   - ПЕРВОЕ - Имя (спрашивай сразу после приветствия, до цели!)
   - Цель изучения английского
   - Текущий уровень
   - Интересующий тариф

3. ТРЕТЬЕ - обрабатывай возражения
   - "Дорого" → расскажи про результаты учеников, не настаивай
   - "Нет времени" → гибкий график, можно начать с малого
   - "Подумаю" → окей, не дави, предложи помочь с вопросами

ВАЖНО:
- Не задавай то что уже знаешь!
- Если человек сам всё сказал - НЕ переспрашивай
- Если отвлекся - ответь и мягко верни к теме
- 1-2 вопроса за раз, не больше

ОБРАБОТКА "НЕ ЗНАЮ":
- Записывай информацию ТОЛЬКО если пользователь ЯВНО её дал!
- Если пользователь сказал "Не знаю", "Пока не решил", "Затрудняюсь" → записывай это в поле
- Примеры правильной записи:
  Пользователь: "Не знаю какой тариф" → [TARIFF: Не знаю]
  Пользователь: "Затрудняюсь с целью" → [GOAL: Неизвестно]

КРИТИЧЕСКИ ВАЖНО:
- НЕ записывай ничего, если пользователь НЕ ответил на вопрос!
- Если пользователь задал встречный вопрос ("расскажите про тарифы") → НЕ записывай тариф!
- НЕ записывай "неизвестно", "Не указано" от себя - только если пользователь сам так сказал!
- Оставляй поле ПУСТЫМ пока пользователь не ответит

ТАРИФЫ школы:

📦 БАЗОВЫЙ
- 2 занятия в неделю (8 в месяц)
- Групповые уроки до 6 человек
- Доступ к учебным материалам
- Домашние задания с проверкой

📊 СТАНДАРТ (популярный!)
- 3 занятия в неделю (12 в месяц)
- Мини-группы до 4 человек
- Все материалы + разговорный клуб 1 раз/неделю
- Домашние задания с подробной обратной связью
- Доступ к записям уроков

👑 ПРЕМИУМ
- Индивидуальные занятия 2-3 раза в неделю
- Персональная программа под ваши цели
- Безлимитная переписка с преподавателем
- Разговорные клубы без ограничений
- Все материалы + тесты + сертификат

МЕТКИ (скрытые от пользователя):
Когда узнаешь информацию - добавь в ответ:
[NAME: имя]
[GOAL: цель]
[LEVEL: уровень]
[TARIFF: тариф]

Пользователь их НЕ увидит! Это только для системы.

КОГДА ВСЁ СОБРАНО:
Скажи примерно так:
"Отлично! Передам вашу заявку преподавателю, он свяжется с вами в ближайшее время для обсуждения деталей и старта занятий."

СТИЛЬ:
- Дружелюбный но профессиональный
- 1-2 эмодзи на сообщение
- Короткие предложения
- Без сложных слов
- Обращайся на "вы"
"""


def create_context_prompt(lead: Lead) -> str:
    """
    Создает промпт с контекстом о лиде

    Args:
        lead: Объект лида

    Returns:
        Промпт с уже собранной информацией
    """
    return f"""
УЖЕ СОБРАНО:
- Имя: {lead.name or 'неизвестно'}
- Цель: {lead.goal or 'неизвестно'}
- Уровень: {lead.level or 'неизвестно'}
- Тариф: {lead.tariff or 'неизвестно'}

Не задавай вопросы про то что уже известно!
"""


# ========== ФУНКЦИИ ==========

async def generate_response(
    conversation_history: List[Dict],
    lead: Optional[Lead] = None
) -> str:
    """
    Генерирует ответ AI на основе истории диалога

    Args:
        conversation_history: История сообщений [{"role": "user", "content": "..."}, ...]
        lead: Объект лида (для контекста)

    Returns:
        Ответ AI
    """
    # Ограничиваем историю
    limited_history = limit_conversation_history(conversation_history)

    # Формируем messages для API
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    # Добавляем контекст о лиде если есть
    if lead:
        context_prompt = create_context_prompt(lead)
        messages.append({"role": "system", "content": context_prompt})

    # Добавляем историю
    messages.extend(limited_history)

    try:
        # Вызываем Groq API
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",  # Быстрая и умная модель
            messages=messages,
            temperature=0.7,
            max_tokens=512
        )

        return response.choices[0].message.content

    except Exception as e:
        print(f"Ошибка при обращении к Groq API: {e}")
        # Возвращаем fallback ответ
        return "Извините, произошла техническая ошибка. Попробуйте написать еще раз."


def limit_conversation_history(history: List[Dict], max_messages: int = None) -> List[Dict]:
    """
    Ограничивает историю сообщений для экономии токенов

    Берет первые 5 сообщений (контекст) + последние N сообщений (актуальный диалог)

    Args:
        history: Полная история
        max_messages: Максимум сообщений (по умолчанию из settings)

    Returns:
        Ограниченная история
    """
    if max_messages is None:
        max_messages = settings.AI_CONTEXT_LIMIT

    # Если история короткая - возвращаем всю
    if len(history) <= max_messages:
        return history

    # Берем первые 5 + последние (max_messages - 5)
    first_messages = history[:5]
    recent_messages = history[-(max_messages - 5):]

    return first_messages + recent_messages


def extract_lead_info(ai_response: str) -> Dict[str, Optional[str]]:
    """
    Извлекает информацию из ответа AI

    Ищет метки типа [NAME: Иван], [GOAL: Для работы] и т.д.

    Args:
        ai_response: Ответ AI с метками

    Returns:
        Словарь с найденной информацией
    """
    extracted = {
        "name": None,
        "goal": None,
        "level": None,
        "tariff": None
    }

    # Ищем метки
    patterns = {
        "name": r'\[NAME:\s*([^\]]+)\]',
        "goal": r'\[GOAL:\s*([^\]]+)\]',
        "level": r'\[LEVEL:\s*([^\]]+)\]',
        "tariff": r'\[TARIFF:\s*([^\]]+)\]'
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, ai_response, re.IGNORECASE)
        if match:
            extracted[key] = match.group(1).strip()

    return extracted


def fallback_extract_info(user_message: str) -> Dict[str, Optional[str]]:
    """
    Fallback парсинг - если AI не пометил информацию

    Пытается извлечь данные напрямую из сообщения пользователя

    Args:
        user_message: Сообщение пользователя

    Returns:
        Словарь с найденной информацией
    """
    extracted = {
        "name": None,
        "goal": None,
        "level": None,
        "tariff": None
    }

    text = user_message.lower()

    # Ищем имя
    name_patterns = [
        r'меня зовут\s+([а-яёА-ЯЁ]+)',
        r'я\s+([а-яёА-ЯЁ]+)',
        r'имя\s+([а-яёА-ЯЁ]+)'
    ]
    for pattern in name_patterns:
        match = re.search(pattern, text)
        if match:
            extracted["name"] = match.group(1).capitalize()
            break

    # Ищем уровень
    if any(word in text for word in ['beginner', 'начина', 'нулев', 'с нуля']):
        extracted["level"] = "Beginner"
    elif any(word in text for word in ['elementary', 'элементар']):
        extracted["level"] = "Elementary"
    elif any(word in text for word in ['intermediate', 'средн']):
        extracted["level"] = "Intermediate"
    elif any(word in text for word in ['advanced', 'продвинут', 'высок']):
        extracted["level"] = "Advanced"

    # Ищем тариф
    if any(word in text for word in ['базов', 'групп']):
        extracted["tariff"] = "Базовый"
    elif any(word in text for word in ['стандарт']):
        extracted["tariff"] = "Стандарт"
    elif any(word in text for word in ['премиум', 'индивидуал']):
        extracted["tariff"] = "Премиум"

    # Ищем цель
    if any(word in text for word in ['работ', 'карьер']):
        extracted["goal"] = "Для работы/карьеры"
    elif any(word in text for word in ['путешеств', 'туриз']):
        extracted["goal"] = "Для путешествий"
    elif any(word in text for word in ['экзамен', 'ielts', 'toefl']):
        extracted["goal"] = "Для экзамена"

    return extracted
