"""Create API keys from the command line (used to bootstrap the first admin key).

    python -m app.security create-key --name "Local admin" --role admin
    python -m app.security create-key --name "CI" --role read --project <uuid>

The key is printed once; only its hash is stored.
"""

import argparse
import sys
import uuid

from app.db.session import SessionLocal, engine
from app.security.keys import ApiKeyCreate, ApiKeyService


def main(argv: list[str] | None = None) -> int:

    parser = argparse.ArgumentParser(prog="python -m app.security")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create-key", help="Create an API key")
    create.add_argument("--name", required=True)
    create.add_argument("--role", choices=["admin", "write", "read"], required=True)
    create.add_argument("--project", type=uuid.UUID, default=None)
    create.add_argument("--expires-in-days", type=int, default=None)

    args = parser.parse_args(argv)

    try:
        data = ApiKeyCreate(
            name=args.name,
            role=args.role,
            project_id=args.project,
            expires_in_days=args.expires_in_days,
        )
    except ValueError as exc:
        parser.error(str(exc))

    with SessionLocal() as db:
        created = ApiKeyService(db).create(data)

    engine.dispose()

    print(f"Created {created.role} key '{created.name}' ({created.key_prefix}...).")
    print("Store it now; it cannot be shown again:")
    print(created.key)

    return 0


if __name__ == "__main__":
    sys.exit(main())
