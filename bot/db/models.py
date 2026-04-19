from __future__ import annotations
import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, String, Text, Boolean, ForeignKey, Enum as SAEnum, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class UserState(str, enum.Enum):
    idle = "idle"
    awaiting_check = "awaiting_check"
    pending_approval = "pending_approval"
    in_chat_with_admin = "in_chat_with_admin"


class CheckStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # telegram_id
    username: Mapped[Optional[str]] = mapped_column(String(64))
    first_name: Mapped[str] = mapped_column(String(128), default="")
    last_name: Mapped[Optional[str]] = mapped_column(String(128))
    state: Mapped[UserState] = mapped_column(
        SAEnum(UserState, name="user_state"), default=UserState.idle, nullable=False
    )
    chatting_with_admin_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    checks: Mapped[list["Check"]] = relationship(back_populates="user")


class Check(Base):
    __tablename__ = "checks"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    photo_file_id: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[CheckStatus] = mapped_column(
        SAEnum(CheckStatus, name="check_status"), default=CheckStatus.pending, nullable=False
    )
    reviewed_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="checks")


class Admin(Base):
    __tablename__ = "admins"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64))
    added_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class AdminChatLock(Base):
    __tablename__ = "admin_chat_locks"
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    started_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
