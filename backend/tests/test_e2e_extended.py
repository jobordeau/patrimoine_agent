"""Test end-to-end étendu : couvre Revolut + catégorisation auto."""
from __future__ import annotations

import os

os.environ.setdefault("DB_PASSPHRASE", "test-passphrase-not-really-used-here-but-required")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-not-really-used-here-but-required-32")
os.environ.setdefault("DB_PATH", "./data/test.db")

from decimal import Decimal  # noqa: E402

from sqlalchemy import create_engine, event  # noqa: E402

from app.db.session import Base, set_engine_for_testing, SessionLocal  # noqa: E402

test_engine = create_engine(
    "sqlite:///:memory:", future=True, connect_args={"check_same_thread": False}
)


@event.listens_for(test_engine, "connect")
def _fk_on(conn, _record):
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


set_engine_for_testing(test_engine)

from app import models  # noqa: F401, E402
from app.importers import get_importer  # noqa: E402
from app.models.account import AccountKind  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.account import AccountCreate  # noqa: E402
from app.services.account_service import AccountService  # noqa: E402
from app.services.import_service import ImportService  # noqa: E402
from app.services.transaction_service import TransactionService  # noqa: E402
from argon2 import PasswordHasher  # noqa: E402


def main() -> None:
    Base.metadata.create_all(test_engine)
    here = os.path.dirname(__file__)

    with SessionLocal() as db:
        user = User(
            email="me@local",
            password_hash=PasswordHasher().hash("x"),
            display_name="Test",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Compte BoursoBank
        bourso = AccountService(db).create(
            user.id,
            AccountCreate(
                name="BoursoBank Compte Courant",
                kind=AccountKind.CHECKING,
                institution="BoursoBank",
                initial_balance=Decimal("0"),
            ),
        )
        # Compte Revolut
        revolut = AccountService(db).create(
            user.id,
            AccountCreate(
                name="Revolut",
                kind=AccountKind.CHECKING,
                institution="Revolut",
                initial_balance=Decimal("0"),
            ),
        )

        # Import BoursoBank
        with open(os.path.join(here, "sample_boursobank.csv"), "rb") as f:
            parsed_b = get_importer("boursobank_csv").parse(f)
        ImportService(db).import_transactions(user.id, bourso.id, parsed_b)

        # Import Revolut
        with open(os.path.join(here, "sample_revolut.csv"), "rb") as f:
            parsed_r = get_importer("revolut_csv").parse(f)
        result_r = ImportService(db).import_transactions(user.id, revolut.id, parsed_r)
        # 6 lignes mais 1 PENDING ignorée → 5 parsées, 5 insérées.
        assert result_r.inserted == 5, f"Revolut import KO : {result_r.inserted}"
        print(f"✓ Revolut : {result_r.inserted} insérées (PENDING bien ignorée)")

        # Vérifie que la catégorisation auto a tourné.
        all_tx, total = TransactionService(db).list(user.id, limit=100)
        categorized = [t for t in all_tx if t.category_id is not None]
        uncategorized = [t for t in all_tx if t.category_id is None]
        print(f"✓ {total} transactions au total")
        print(f"  - {len(categorized)} catégorisées automatiquement")
        print(f"  - {len(uncategorized)} sans match")

        # Vérifications spécifiques sur les patterns connus.
        from app.services.categorization_service import CategorizationService

        cs = CategorizationService(db)
        assert cs.find_category_name("CARTE 14/11/24 CARREFOUR MARKET PARIS") == "Alimentation"
        assert cs.find_category_name("PRLV SEPA NETFLIX") == "Abonnements"
        assert cs.find_category_name("VIR INST RECU SALAIRE NOVEMBRE") == "Salaire"
        assert cs.find_category_name("CARTE 11/11/24 SHELL STATION SERVICE") == "Transport"
        assert cs.find_category_name("[CARD_PAYMENT] Uber Eats") == "Restaurants"
        assert cs.find_category_name("[CARD_PAYMENT] Netflix") == "Abonnements"
        # Un libellé que rien ne match doit renvoyer None.
        assert cs.find_category_name("DIVERS LIBELLE INCONNU XYZ") is None
        print("✓ Patterns de catégorisation vérifiés")

        # Stats par catégorie
        stats = TransactionService(db).stats_by_category(user.id)
        print("✓ Stats par catégorie :")
        for s in sorted(stats, key=lambda x: x["expenses"]):
            if s["expenses"] != 0 or s["income"] != 0:
                print(
                    f"    {s['category_name']:25} dépenses={s['expenses']:>10.2f}€  "
                    f"revenus={s['income']:>10.2f}€  ({s['count']} tx)"
                )

        # Filtrage : recherche texte
        carrefour, _ = TransactionService(db).list(user.id, search="carrefour")
        assert len(carrefour) >= 2, f"Recherche carrefour KO : {len(carrefour)}"
        print(f"✓ Recherche 'carrefour' : {len(carrefour)} transactions trouvées")

    print("\n🎉 Test étendu OK !")


if __name__ == "__main__":
    main()
