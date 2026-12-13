"""
SQLAlchemy ORM models for the mock SNOC backend.

Tables: snoc_accounts (POS accounts), snoc_operations (audit log),
users (dashboard login), emails (ingested requests), and chat_conversations /
chat_messages (chat history).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, Boolean, Integer, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.types import Uuid, JSON

from database import Base


class SNOCAccount(Base):
    # A POS (point of sale) account managed by the SNOC platform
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
    # updated_at is refreshed automatically by SQLAlchemy on each UPDATE
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # One-to-many: every operation (vpn_create, unlock, ...) belongs to one account
    operations = relationship("SNOCOperation", back_populates="account")


class SNOCOperation(Base):
    # Audit-log entry recording every operation executed against the platform
    __tablename__ = "snoc_operations"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    # Nullable: escalations may reference no account
    account_id = Column(Uuid, ForeignKey("snoc_accounts.id"), nullable=True)
    operation_type = Column(String(50), nullable=False)
    details = Column(JSON, nullable=True)
    performed_by = Column(String(255), nullable=True)
    status = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Reverse side of SNOCAccount.operations
    account = relationship("SNOCAccount", back_populates="operations")


class User(Base):
    # Dashboard user authenticated via JWT (bcrypt-hashed password)
    __tablename__ = "users"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    # Role used by the frontend: admin | animateur
    role = Column(String(20), nullable=False, default="animateur")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class SNOCEmail(Base):
    # Mirror of the workflow emails table (kept in sync with the ingestion DB)
    __tablename__ = "emails"

    email_id = Column(String, primary_key=True)
    requester_email = Column(String, nullable=True)
    subject = Column(Text, nullable=True)
    body = Column(Text, nullable=True)
    raw_email = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, nullable=True)
    replies_count = Column(Integer, nullable=True)
    request_type = Column(String, nullable=True)
    pos_code = Column(String, nullable=True)
    pos_name = Column(String, nullable=True)
    otp_number = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)
    reply_to = Column(Text, nullable=True)
    region = Column(String, nullable=True)
    whitelisted = Column(Boolean, nullable=True)
    feedback = Column(Text, nullable=True)


class ChatConversation(Base):
    # One chat thread containing multiple messages
    __tablename__ = "chat_conversations"

    id = Column(String, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Deleting a conversation removes its messages (cascade)
    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan")


class ChatMessage(Base):
    # A single message inside a chat conversation
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String, ForeignKey("chat_conversations.id"), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Reverse side of ChatConversation.messages
    conversation = relationship("ChatConversation", back_populates="messages")
