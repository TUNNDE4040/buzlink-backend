from pathlib import Path
import re


VERSIONS_DIR = Path(__file__).resolve().parents[1] / "alembic" / "versions"


def test_postgres_enums_use_create_type_false() -> None:
    for migration in VERSIONS_DIR.glob("*.py"):
        text = migration.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "sa.Enum(" in line:
                assert "create_type=False" in line, (
                    f"{migration.name}: sa.Enum(...) must include create_type=False "
                    "to avoid duplicate enum creation during migrations."
                )


def test_migrations_do_not_explicitly_create_enum_types() -> None:
    pattern = re.compile(r"\b\w+_enum\.create\(bind,\s*checkfirst=True\)")
    for migration in VERSIONS_DIR.glob("*.py"):
        text = migration.read_text(encoding="utf-8")
        assert pattern.search(text) is None, (
            f"{migration.name}: do not call *_enum.create(bind, checkfirst=True) in "
            "upgrade(); let table DDL handle enum creation."
        )
