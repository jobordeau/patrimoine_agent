"""Schémas pour le dashboard patrimoine global."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.models.account import AccountKind


class AccountBreakdown(BaseModel):
    """Répartition du patrimoine pour un compte donné."""

    account_id: str
    account_name: str
    kind: AccountKind
    institution: str | None
    balance: Decimal
    currency: str
    pct_of_total: float  # part en % du patrimoine net


class KindBreakdown(BaseModel):
    """Répartition agrégée par type d'asset."""

    kind: AccountKind
    total: Decimal
    pct_of_total: float
    accounts_count: int


class NetWorthSnapshot(BaseModel):
    """Photo du patrimoine à un instant T."""

    as_of: date
    total_assets: Decimal       # somme des soldes positifs
    total_liabilities: Decimal  # somme des soldes négatifs (prêts)
    net_worth: Decimal          # assets - liabilities
    currency: str
    by_account: list[AccountBreakdown]
    by_kind: list[KindBreakdown]


class NetWorthHistoryPoint(BaseModel):
    """Un point de l'historique du patrimoine."""

    date: date
    net_worth: Decimal
    total_assets: Decimal
    total_liabilities: Decimal


class NetWorthHistory(BaseModel):
    """Série temporelle du patrimoine."""

    currency: str
    points: list[NetWorthHistoryPoint]
