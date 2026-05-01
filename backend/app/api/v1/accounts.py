"""Routes API : /api/v1/accounts.

CRUD basique sur les comptes. On utilise les services pour la logique,
le routeur ne fait que glue code.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.account import AccountCreate, AccountRead, AccountUpdate
from app.services.account_service import AccountService

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountRead])
def list_accounts(
    db: DbSession,
    user: CurrentUser,
    only_active: bool = True,
) -> list[AccountRead]:
    service = AccountService(db)
    return [AccountRead.model_validate(a) for a in service.list_for_user(user.id, only_active=only_active)]


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(
    payload: AccountCreate,
    db: DbSession,
    user: CurrentUser,
) -> AccountRead:
    service = AccountService(db)
    account = service.create(user.id, payload)
    return AccountRead.model_validate(account)


@router.get("/{account_id}", response_model=AccountRead)
def get_account(
    account_id: str,
    db: DbSession,
    user: CurrentUser,
) -> AccountRead:
    service = AccountService(db)
    account = service.get(user.id, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    return AccountRead.model_validate(account)


@router.patch("/{account_id}", response_model=AccountRead)
def update_account(
    account_id: str,
    payload: AccountUpdate,
    db: DbSession,
    user: CurrentUser,
) -> AccountRead:
    service = AccountService(db)
    account = service.update(user.id, account_id, payload)
    if account is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    return AccountRead.model_validate(account)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    account_id: str,
    db: DbSession,
    user: CurrentUser,
) -> None:
    service = AccountService(db)
    if not service.delete(user.id, account_id):
        raise HTTPException(status_code=404, detail="Compte introuvable")
