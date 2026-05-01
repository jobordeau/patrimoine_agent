"""Test end-to-end : crée un user, un compte, importe un CSV, vérifie
que le calcul de patrimoine est correct.

Pour ce test on bypass SQLCipher et on utilise SQLite vanilla en mémoire,
parce que SQLCipher demande une compilation native lourde non nécessaire
au test de la logique métier.
"""
from __future__ import annotations

import os

# Variables requises par pydantic-settings (validation min_length).
os.environ.setdefault("DB_PASSPHRASE", "test-passphrase-not-really-used-here-but-required")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-not-really-used-here-but-required-32")
os.environ.setdefault("DB_PATH", "./data/test.db")

from decimal import Decimal  # noqa: E402

from sqlalchemy import create_engine, event  # noqa: E402

from app.db.session import Base, set_engine_for_testing, SessionLocal  # noqa: E402

# Inject a vanilla SQLite in-memory engine before any model usage.
test_engine = create_engine(
    "sqlite:///:memory:",
    future=True,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_engine, "connect")
def _fk_on(conn, _record):
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


set_engine_for_testing(test_engine)

from app import models  # noqa: F401, E402  -- enregistre les tables
from app.importers.boursobank import BoursoBankCSVImporter  # noqa: E402
from app.models.account import AccountKind  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.account import AccountCreate  # noqa: E402
from app.services.account_service import AccountService  # noqa: E402
from app.services.import_service import ImportService  # noqa: E402
from app.services.net_worth_service import NetWorthService  # noqa: E402
from argon2 import PasswordHasher  # noqa: E402


def main() -> None:
    Base.metadata.create_all(test_engine)

    with SessionLocal() as db:
        # 1. User
        hasher = PasswordHasher()
        user = User(email="me@local", password_hash=hasher.hash("x"), display_name="Test")
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f"✓ User créé : {user.id[:8]}…")

        # 2. Compte courant avec solde initial 1000€
        acc = AccountService(db).create(
            user.id,
            AccountCreate(
                name="BoursoBank Compte Courant",
                kind=AccountKind.CHECKING,
                institution="BoursoBank",
                currency="EUR",
                initial_balance=Decimal("1000.00"),
            ),
        )
        print(f"✓ Compte créé : {acc.name}, solde initial 1000€")

        # 3. Livret A
        livret = AccountService(db).create(
            user.id,
            AccountCreate(
                name="Livret A",
                kind=AccountKind.SAVINGS,
                institution="BoursoBank",
                currency="EUR",
                initial_balance=Decimal("8500.00"),
            ),
        )
        print(f"✓ Compte créé : {livret.name}, solde initial 8500€")

        # 4. Import CSV
        with open(os.path.join(os.path.dirname(__file__), "sample_boursobank.csv"), "rb") as f:
            parsed = BoursoBankCSVImporter().parse(f)
        print(f"✓ CSV parsé : {len(parsed)} transactions")

        result = ImportService(db).import_transactions(user.id, acc.id, parsed)
        print(
            f"✓ Import : {result.inserted} insérées, "
            f"{result.skipped} skip, {len(result.errors)} erreurs"
        )

        # 5. Re-import (doit tout skip grâce à la dédup)
        result2 = ImportService(db).import_transactions(user.id, acc.id, parsed)
        assert result2.inserted == 0, f"Dédup KO : {result2.inserted} doublons insérés"
        assert result2.skipped == len(parsed)
        print(f"✓ Dédup OK : 2e import = {result2.skipped} skip, 0 nouveau")

        # 6. Solde recalculé
        # Note : recompute_balance calcule SOMME(transactions) — il
        # remplace donc le solde initial. C'est le bon comportement après
        # un import : les transactions importées sont la source de vérité
        # pour ce qu'elles couvrent. Si le CSV ne contient pas tout
        # l'historique, il faut soit importer l'historique complet, soit
        # gérer les "soldes d'ouverture" (à venir).
        db.refresh(acc)
        # Somme : -42.30 + 2850 - 13.49 - 65.40 - 500 = 2228.81
        expected_balance = Decimal("2228.8100")
        assert acc.current_balance == expected_balance, (
            f"Solde KO : {acc.current_balance} != {expected_balance}"
        )
        print(f"✓ Solde recalculé après import : {acc.current_balance}€")

        # 7. Patrimoine net
        snapshot = NetWorthService(db).current_snapshot(user.id)
        # 2228.81 + 8500 = 10728.81
        expected_net = Decimal("10728.8100")
        assert snapshot.net_worth == expected_net, (
            f"Net KO : {snapshot.net_worth} != {expected_net}"
        )
        print(f"✓ Patrimoine net : {snapshot.net_worth}€")
        print(f"  - Assets : {snapshot.total_assets}€")
        print(f"  - Liabilities : {snapshot.total_liabilities}€")
        print("  - Répartition par type :")
        for k in snapshot.by_kind:
            print(f"      {k.kind.value:12} {k.total}€  ({k.pct_of_total}%)")

        # 8. Test prêt en passif
        AccountService(db).create(
            user.id,
            AccountCreate(
                name="Prêt immo",
                kind=AccountKind.LOAN,
                institution="Crédit Mutuel",
                currency="EUR",
                initial_balance=Decimal("150000.00"),  # capital restant dû
            ),
        )
        snapshot2 = NetWorthService(db).current_snapshot(user.id)
        expected_net2 = expected_net - Decimal("150000.00")
        assert snapshot2.net_worth == expected_net2, (
            f"Net avec passif KO : {snapshot2.net_worth} != {expected_net2}"
        )
        print(f"✓ Patrimoine net avec prêt 150000€ : {snapshot2.net_worth}€")

        # 9. Historique
        history = NetWorthService(db).history(user.id)
        assert len(history.points) > 0, "Historique vide"
        print(f"✓ Historique : {len(history.points)} points sur la période")
        last = history.points[-1]
        print(f"  Dernier point : {last.date} → {last.net_worth}€")

    print("\n🎉 Tous les tests passent !")


if __name__ == "__main__":
    main()
