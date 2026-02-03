"""
База данных для хранения информации о лидах и сообщениях
"""

from datetime import datetime
from typing import Optional, List, Dict
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.future import select

from config import settings

# Базовый класс для моделей
Base = declarative_base()


# ========== МОДЕЛИ ==========

class Lead(Base):
    """Модель лида (потенциального ученика)"""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    username = Column(String(255), nullable=True)
    first_name = Column(String(255), nullable=True)

    # Собранная информация
    name = Column(String(255), nullable=True)  # Собрано AI
    goal = Column(Text, nullable=True)  # Цель изучения
    level = Column(String(100), nullable=True)  # Уровень английского
    tariff = Column(String(100), nullable=True)  # Выбранный тариф

    # Статус
    status = Column(String(50), default="warm")  # hot/warm/cold
    is_notified = Column(Boolean, default=False)  # Уведомлен ли владелец

    # Временные метки
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Связи
    messages = relationship("Message", back_populates="lead", cascade="all, delete-orphan")


class Message(Base):
    """Модель сообщения в диалоге"""
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False, index=True)

    role = Column(String(50), nullable=False)  # 'user' или 'assistant'
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Связи
    lead = relationship("Lead", back_populates="messages")


# ========== БАЗА ДАННЫХ ==========

# Создаем async engine для SQLite
engine = create_async_engine(
    f"sqlite+aiosqlite:///{settings.DATABASE_PATH}",
    echo=False
)

# Session maker
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def init_db():
    """Инициализация базы данных (создание таблиц)"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ========== ФУНКЦИИ ДЛЯ РАБОТЫ С ЛИДАМИ ==========

async def create_or_get_lead(telegram_id: int, username: str = None, first_name: str = None) -> Lead:
    """Создать или получить лида по Telegram ID"""
    async with AsyncSessionLocal() as session:
        # Пытаемся найти существующего
        result = await session.execute(
            select(Lead).where(Lead.telegram_id == telegram_id)
        )
        lead = result.scalar_one_or_none()

        if lead:
            return lead

        # Создаем нового
        lead = Lead(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name
        )
        session.add(lead)
        await session.commit()
        await session.refresh(lead)
        return lead


async def update_lead_info(lead_id: int, **kwargs) -> Lead:
    """
    Обновить информацию о лиде

    Args:
        lead_id: ID лида
        **kwargs: Поля для обновления (name, goal, level, tariff)
    """
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Lead).where(Lead.id == lead_id)
        )
        lead = result.scalar_one()

        # Обновляем только переданные поля
        for key, value in kwargs.items():
            if value is not None and hasattr(lead, key):
                setattr(lead, key, value)

        lead.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(lead)
        return lead


async def update_lead_status(lead_id: int, status: str):
    """Обновить статус лида (hot/warm/cold)"""
    await update_lead_info(lead_id, status=status)


async def mark_notified(lead_id: int):
    """Отметить что владелец уведомлен"""
    await update_lead_info(lead_id, is_notified=True)


async def get_lead(lead_id: int) -> Optional[Lead]:
    """Получить лида по ID"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Lead).where(Lead.id == lead_id)
        )
        return result.scalar_one_or_none()


async def get_lead_by_telegram_id(telegram_id: int) -> Optional[Lead]:
    """Получить лида по Telegram ID"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Lead).where(Lead.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()


# ========== ФУНКЦИИ ДЛЯ РАБОТЫ С СООБЩЕНИЯМИ ==========

async def add_message(lead_id: int, role: str, content: str) -> Message:
    """
    Добавить сообщение в историю

    Args:
        lead_id: ID лида
        role: 'user' или 'assistant'
        content: Текст сообщения
    """
    async with AsyncSessionLocal() as session:
        message = Message(
            lead_id=lead_id,
            role=role,
            content=content
        )
        session.add(message)
        await session.commit()
        await session.refresh(message)
        return message


async def get_conversation_history(lead_id: int, limit: int = None) -> List[Dict]:
    """
    Получить историю переписки

    Args:
        lead_id: ID лида
        limit: Макс количество сообщений (None = все)

    Returns:
        Список словарей [{"role": "user", "content": "..."}, ...]
    """
    async with AsyncSessionLocal() as session:
        query = select(Message).where(Message.lead_id == lead_id).order_by(Message.created_at)

        if limit:
            query = query.limit(limit)

        result = await session.execute(query)
        messages = result.scalars().all()

        return [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]


async def count_user_messages(lead_id: int) -> int:
    """Посчитать сколько сообщений отправил пользователь"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Message).where(
                Message.lead_id == lead_id,
                Message.role == "user"
            )
        )
        return len(result.scalars().all())


# ========== КВАЛИФИКАЦИЯ ЛИДОВ ==========

# Placeholder-значения которые не считаются реальными ответами
PLACEHOLDER_VALUES = [
    "неизвестно",
    "не указано",
    "не указана",
    "не указан",
    "не выбран",
    "не выбрана",
    "unknown",
    "n/a"
]


def is_field_filled(value: str) -> bool:
    """
    Проверяет, является ли значение поля реально заполненным

    Args:
        value: Значение поля

    Returns:
        True если поле заполнено реальным значением, False иначе
    """
    if not value:
        return False

    # Приводим к нижнему регистру и убираем пробелы для сравнения
    normalized = value.strip().lower()

    # Проверяем что это не placeholder
    if normalized in PLACEHOLDER_VALUES:
        return False

    return True


async def is_lead_qualified(lead_id: int) -> str:
    """
    Определить статус лида (квалификация)

    Returns:
        'hot' - горячий (все 4 поля заполнены)
        'warm' - теплый (1-3 поля заполнены)
        'cold' - холодный (0 полей после 5+ сообщений)
    """
    lead = await get_lead(lead_id)
    if not lead:
        return "warm"

    # Считаем заполненные поля (игнорируем placeholder-значения)
    filled_fields = sum([
        is_field_filled(lead.name),
        is_field_filled(lead.goal),
        is_field_filled(lead.level),
        is_field_filled(lead.tariff)
    ])

    # HOT: ТОЛЬКО все 4 поля заполнены
    if filled_fields == 4:
        return "hot"

    # WARM: Хотя бы 1-3 поля заполнены
    if filled_fields >= 1:
        return "warm"

    # COLD: Ничего не заполнено после 5+ сообщений
    msg_count = await count_user_messages(lead_id)
    if msg_count >= 5 and filled_fields == 0:
        return "cold"

    return "warm"
