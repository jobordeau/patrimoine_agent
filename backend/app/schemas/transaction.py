"""Schémas Pydantic pour transactions et catégories."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    parent_id: str | None = None
    icon: str | None = None
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class CategoryCreate(CategoryBase):
    pass


class CategoryRead(CategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: str


class TransactionBase(BaseModel):
    transaction_date: date
    booking_date: date | None = None
    amount: Decimal
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    label: str = Field(min_length=1, max_length=500)
    category_id: str | None = None
    notes: str | None = Field(default=None, max_length=1000)


class TransactionCreate(TransactionBase):
    account_id: str
    raw_label: str | None = None  # si absent on prend `label`


class TransactionUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=500)
    category_id: str | None = None
    notes: str | None = Field(default=None, max_length=1000)


class TransactionRead(TransactionBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    account_id: str
    raw_label: str
    transfer_id: str | None
    external_id: str | None
    created_at: datetime
