"""Schémas Pydantic pour les comptes.

Les schémas définissent ce qui entre et sort de l'API. Ils sont
volontairement séparés des modèles ORM : ça permet de faire évoluer la
DB sans casser l'API publique, et de masquer les champs internes.

Convention :
- `AccountCreate` : payload pour créer.
- `AccountUpdate` : payload pour modifier (tous les champs optionnels).
- `AccountRead` : ce qu'on renvoie au client.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.account import AccountKind


class AccountBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: AccountKind
    institution: str | None = Field(default=None, max_length=100)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    is_active: bool = True
    include_in_net_worth: bool = True
    notes: str | None = Field(default=None, max_length=1000)


class AccountCreate(AccountBase):
    initial_balance: Decimal = Decimal("0")
    external_id: str | None = None


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    institution: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None
    include_in_net_worth: bool | None = None
    notes: str | None = Field(default=None, max_length=1000)


class AccountRead(AccountBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    current_balance: Decimal
    created_at: datetime
    updated_at: datetime
