"""
Обработчики сообщений бота
Вся основная логика здесь
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict
from aiogram import Router, Bot
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.enums import ChatAction

from config import settings
import database
import ai_chat
from utils import remove_tags, format_conversation, get_random_typing_delay, is_quiet_hours

# Создаем router для handlers
router = Router()

# Глобальные словари для отслеживания пачек и rate limiting
pending_messages: Dict[int, Dict] = {}
user_message_times: Dict[int, list] = {}


# ========== КОМАНДЫ ==========

@router.message(Command("start"))
async def cmd_start(message: Message):
    """Обработка команды /start"""

    # Создаем или получаем лида
    lead = await database.create_or_get_lead(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name
    )

    # Сохраняем приветственное сообщение
    await database.add_message(lead.id, "user", "/start")

    # Отправляем приветствие
    welcome_text = (
        "Привет! 👋 Меня зовут Мистер Мид\n\n"
        "Я помогу вам подобрать программу изучения английского языка. "
        "Как вас зовут?"
    )

    await message.answer(welcome_text)

    # Сохраняем ответ бота
    await database.add_message(lead.id, "assistant", welcome_text)


# ========== ОБРАБОТКА СООБЩЕНИЙ ==========

@router.message()
async def handle_message(message: Message, bot: Bot):
    """Главный обработчик всех текстовых сообщений"""

    user_id = message.from_user.id

    # Rate limiting - проверка на спам
    if not check_rate_limit(user_id):
        await message.answer(
            "Подождите немного, обработаю ваши сообщения 😊"
        )
        return

    # Получаем или создаем лида
    lead = await database.create_or_get_lead(
        telegram_id=user_id,
        username=message.from_user.username,
        first_name=message.from_user.first_name
    )

    # Сохраняем сообщение пользователя
    await database.add_message(lead.id, "user", message.text)

    # Инициализируем буфер если его нет
    if user_id not in pending_messages:
        pending_messages[user_id] = {"messages": [], "task": None}

    # Добавляем в пачку
    pending_messages[user_id]["messages"].append(message.text)

    # Отменяем предыдущую задачу обработки
    if pending_messages[user_id]["task"]:
        pending_messages[user_id]["task"].cancel()

    # Создаем новую задачу с задержкой
    pending_messages[user_id]["task"] = asyncio.create_task(
        process_batch(bot, user_id, lead.id)
    )


async def process_batch(bot: Bot, user_id: int, lead_id: int):
    """
    Обрабатывает пачку сообщений после задержки

    Args:
        bot: Бот
        user_id: Telegram ID пользователя
        lead_id: ID лида в БД
    """
    # Ждем BATCH_WAIT_TIME секунд
    await asyncio.sleep(settings.BATCH_WAIT_TIME)

    # Забираем все сообщения из пачки
    messages_batch = pending_messages[user_id]["messages"]
    pending_messages[user_id]["messages"] = []

    # Показываем "печатает..."
    await bot.send_chat_action(user_id, ChatAction.TYPING)

    # Загружаем лида и историю переписки
    lead = await database.get_lead(lead_id)
    history = await database.get_conversation_history(lead_id)

    # Генерируем ответ через AI
    try:
        ai_response = await ai_chat.generate_response(history, lead)
    except Exception as e:
        print(f"Ошибка AI: {e}")
        ai_response = "Извините, произошла ошибка. Попробуйте еще раз."

    # Извлекаем информацию из ответа AI
    extracted = ai_chat.extract_lead_info(ai_response)

    # Если AI не извлек - пробуем fallback
    if not any(extracted.values()):
        # Пытаемся извлечь из последнего сообщения пользователя
        last_user_msg = messages_batch[-1] if messages_batch else ""
        extracted = ai_chat.fallback_extract_info(last_user_msg)

    # Обновляем информацию о лиде
    update_data = {k: v for k, v in extracted.items() if v is not None}
    if update_data:
        await database.update_lead_info(lead_id, **update_data)

    # Убираем метки из текста ответа
    clean_response = remove_tags(ai_response)

    # Задержка "печатание"
    typing_delay = get_random_typing_delay()
    await asyncio.sleep(typing_delay)

    # Отправляем ответ пользователю
    await bot.send_message(user_id, clean_response)

    # Сохраняем ответ бота
    await database.add_message(lead_id, "assistant", clean_response)

    # Проверяем квалификацию лида
    status = await database.is_lead_qualified(lead_id)
    await database.update_lead_status(lead_id, status)

    # Если HOT и еще не уведомляли - отправляем владельцу
    lead = await database.get_lead(lead_id)  # Перезагружаем с обновленными данными
    if status == "hot" and not lead.is_notified:
        await notify_owner(bot, lead_id)
        await database.mark_notified(lead_id)


# ========== УВЕДОМЛЕНИЕ ВЛАДЕЛЬЦУ ==========

async def notify_owner(bot: Bot, lead_id: int):
    """
    Отправляет уведомление владельцу о горячем лиде
    + файл с перепиской

    Args:
        bot: Бот
        lead_id: ID лида
    """
    # Проверка тихих часов
    if is_quiet_hours():
        print(f"Тихие часы, уведомление о лиде {lead_id} отложено")
        # TODO: Можно добавить отложенную отправку в будущем
        return

    lead = await database.get_lead(lead_id)
    if not lead:
        return

    # Получаем историю переписки
    history = await database.get_conversation_history(lead_id)
    conversation_text = format_conversation(history)

    # Краткое сообщение (БЕЗ переписки!)
    notification = f"""
🔥 <b>ГОРЯЧИЙ ЛИД!</b>

<b>Имя:</b> {lead.name or 'Не указано'}
<b>Цель:</b> {lead.goal or 'Не указана'}
<b>Уровень:</b> {lead.level or 'Не указан'}
<b>Тариф:</b> {lead.tariff or 'Не выбран'}

<b>Контакт:</b> @{lead.username or 'нет username'} (ID: {lead.telegram_id})

<a href="tg://user?id={lead.telegram_id}">Написать лиду</a>
"""

    # Создаем временный файл с перепиской
    import os
    from aiogram.types import FSInputFile

    conversation_file = f"lead_{lead.telegram_id}_conversation.txt"

    with open(conversation_file, "w", encoding="utf-8") as f:
        f.write(f"Переписка с лидом {lead.name or 'Неизвестно'}\n")
        f.write(f"Telegram: @{lead.username or 'нет username'} (ID: {lead.telegram_id})\n")
        f.write(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("\n" + "="*50 + "\n\n")
        f.write(conversation_text)

    try:
        # Отправляем краткое сообщение
        await bot.send_message(
            settings.OWNER_CHAT_ID,
            notification,
            parse_mode="HTML"
        )

        # Отправляем файл с перепиской
        file = FSInputFile(conversation_file)
        await bot.send_document(
            settings.OWNER_CHAT_ID,
            file,
            caption="📄 Полная переписка с лидом"
        )

        print(f"Владелец уведомлен о лиде {lead.telegram_id}")

    except Exception as e:
        print(f"Ошибка отправки уведомления: {e}")

    finally:
        # Удаляем временный файл
        if os.path.exists(conversation_file):
            os.remove(conversation_file)


# ========== RATE LIMITING ==========

def check_rate_limit(user_id: int) -> bool:
    """
    Проверяет не превышен ли лимит сообщений в минуту

    Args:
        user_id: Telegram ID пользователя

    Returns:
        True если можно обработать сообщение, False если превышен лимит
    """
    now = datetime.now()

    # Инициализируем список если его нет
    if user_id not in user_message_times:
        user_message_times[user_id] = []

    # Удаляем старые записи (старше 1 минуты)
    user_message_times[user_id] = [
        msg_time for msg_time in user_message_times[user_id]
        if now - msg_time < timedelta(minutes=1)
    ]

    # Проверяем лимит
    if len(user_message_times[user_id]) >= settings.MAX_MESSAGES_PER_MINUTE:
        return False

    # Добавляем текущее время
    user_message_times[user_id].append(now)
    return True


# ========== КОМАНДЫ ДЛЯ ВЛАДЕЛЬЦА ==========

@router.message(Command("stats"))
async def cmd_stats(message: Message):
    """Статистика по лидам (только для владельца)"""

    if message.from_user.id != settings.OWNER_CHAT_ID:
        return

    # TODO: Реализовать подсчет статистики
    stats_text = """
📊 <b>Статистика лидов</b>

🔥 Горячих: 0
⚠️ Теплых: 0
❄️ Холодных: 0

<i>Всего: 0</i>
"""

    await message.answer(stats_text, parse_mode="HTML")
