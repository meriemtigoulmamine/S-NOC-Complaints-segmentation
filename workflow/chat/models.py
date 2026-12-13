"""
SQLAlchemy ORM models shared by the chat assistant: SNOC business tables
(accounts, operations) plus chat persistence (conversations, messages).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, Boolean, Integer, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.types import Uuid, JSON

from workflow.chat.database import Base


# A POS account in the SNOC platform, keyed by its unique 8-digit POS code.
class SNOCAccount(Base):
    __tablename__ = "snoc_accounts"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    pos_code = Column(String(8), unique=True, nullable=False, index=True)
    pos_name = Column(String(255), nullable=False)
    region = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    password_hash = Column(String(255), nullable=True)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    operations = relationship("SNOCOperation", back_populates="account")


# Audit-style log of every operation executed on the platform (including escalations).
class SNOCOperation(Base):
    __tablename__ = "snoc_operations"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    account_id = Column(Uuid, ForeignKey("snoc_accounts.id"), nullable=True)
    operation_type = Column(String(50), nullable=False)
    details = Column(JSON, nullable=True)
    performed_by = Column(String(255), nullable=True)
    status = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    account = relationship("SNOCAccount", back_populates="operations")


# One chat thread; messages are deleted together with the conversation (cascade).
class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    id = Column(String, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan")


# A single turn in a chat conversation (role: user/assistant/model).
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String, ForeignKey("chat_conversations.id"), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    conversation = relationship("ChatConversation", back_populates="messages")
