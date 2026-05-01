"""Import central de tous les modèles.

Importer ce package suffit à enregistrer toutes les tables auprès de
SQLAlchemy. C'est ce qui rend `Base.metadata.create_all()` exhaustif.
"""
from app.models.account import Account, AccountKind
from app.models.balance_snapshot import BalanceSnapshot
from app.models.transaction import Category, Transaction
from app.models.user import User

__all__ = [
    "Account",
    "AccountKind",
    "BalanceSnapshot",
    "Category",
    "Transaction",
    "User",
]
