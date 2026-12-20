"""Command line tasks, run in the api container through bin/dev.

    python -m bibuilder.cli create_admin            asks for email, name and password
    python -m bibuilder.cli create_admin --email E --name N --password-stdin
    python -m bibuilder.cli generate-key            prints a new encryption key
    python -m bibuilder.cli rotate-keys             encrypts every stored secret with the first key
    python -m bibuilder.cli import-env-settings     stores the runtime settings set in .env

The first form is `bin/dev create-admin`; the second is for the throwaway admin of the e2e and CI
stacks, so the password never appears in a command line. The key commands run through
`bin/dev uv run --no-sync python -m bibuilder.cli ...` (README, Quick start).
"""

import argparse
import asyncio
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core import crypto
from bibuilder.core.db import get_engine, get_sessionmaker
from bibuilder.core.errors import ApiError
from bibuilder.modules import accounts, connections, dashboards, settings

ADMIN_EXISTS = "Not created: an admin already exists. Admins add other users in the app."


def _ask(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        sys.exit("\nCancelled.")


def _ask_password() -> str:
    while True:
        try:
            first = getpass.getpass("Password (12 to 128 characters): ")
            again = getpass.getpass("Password again: ")
        except EOFError:
            sys.exit("\nCancelled.")
        if first == again:
            return first
        print("The passwords differ. Try again.", file=sys.stderr)


def _problems(error: ValidationError) -> str:
    return "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in error.errors())


async def _create_admin(db: AsyncSession, args: argparse.Namespace) -> int:
    # Checked before asking anything, and again under a lock when the admin is written.
    if await accounts.admin_exists(db):
        print(ADMIN_EXISTS, file=sys.stderr)
        return 1
    email = args.email or _ask("Email: ")
    name = args.name or _ask("Name: ")
    password = sys.stdin.readline().rstrip("\n") if args.password_stdin else _ask_password()
    try:
        data = accounts.NewUser(email=email, name=name, role="admin", password=password)
    except ValidationError as error:
        print(f"Not created. {_problems(error)}", file=sys.stderr)
        return 1
    try:
        admin = await accounts.create_first_admin(db, data)
    except accounts.AdminExistsError:
        print(ADMIN_EXISTS, file=sys.stderr)
        return 1
    except ApiError as error:
        print(f"Not created. {error.message}", file=sys.stderr)
        return 1
    adopted = await dashboards.give_ownerless_to(db, admin.id)
    await db.commit()
    print(f"Created admin {admin.email}. Dashboards saved before sign-in given to them: {adopted}.")
    return 0


async def _rotate_keys(db: AsyncSession) -> int:
    try:
        crypto.require_key()
        count = await connections.rotate_passwords(db)
        secrets = await settings.rotate_secrets(db)
    except crypto.KeyMissingError:
        print(f"Nothing changed: {crypto.KEYS_VARIABLE} is empty.", file=sys.stderr)
        return 1
    except crypto.KeyInvalidError as error:
        print(f"Nothing changed: {error.variable} holds an invalid key.", file=sys.stderr)
        return 1
    except connections.PasswordUnreadableError as error:
        await db.rollback()
        print(
            f"Nothing changed: no key in {crypto.KEYS_VARIABLE} can read the password of "
            f"connection {error.name!r}. Put back the key it was saved with, or delete the "
            "connection in the app, then run rotate-keys again.",
            file=sys.stderr,
        )
        return 1
    except settings.SettingUnreadableError as error:
        await db.rollback()
        print(
            f"Nothing changed: no key in {crypto.KEYS_VARIABLE} can read the stored setting "
            f"{error.key}. Put back the key it was saved with, or remove the setting in the app, "
            "then run rotate-keys again.",
            file=sys.stderr,
        )
        return 1
    await db.commit()
    print(
        f"Encrypted again with the first key: {count} connection passwords, "
        f"{secrets} setting secrets."
    )
    return 0


async def _import_env_settings(db: AsyncSession) -> int:
    try:
        imported = await settings.import_env(db)
    except ApiError as error:
        print(f"Nothing copied. {error.message}", file=sys.stderr)
        return 1
    for title, keys in (
        ("Copied from .env", imported.copied),
        ("Skipped, already stored", imported.skipped),
        ("Not copied, refused (see the log)", imported.invalid),
    ):
        print(f"{title}: {', '.join(keys) if keys else 'none'}.")
    if imported.copied:
        print("The app now reads these from the database; their .env lines can go.")
    return 0


async def _run(args: argparse.Namespace) -> int:
    try:
        async with get_sessionmaker()() as db:
            if args.command == "rotate-keys":
                return await _rotate_keys(db)
            if args.command == "import-env-settings":
                return await _import_env_settings(db)
            return await _create_admin(db, args)
    finally:
        await get_engine().dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bibuilder.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create_admin", help="create the first admin")
    create.add_argument("--email")
    create.add_argument("--name")
    create.add_argument(
        "--password-stdin", action="store_true", help="read the password from standard input"
    )
    commands.add_parser("generate-key", help="print a new encryption key")
    commands.add_parser("rotate-keys", help="encrypt every stored secret with the first key")
    commands.add_parser(
        "import-env-settings", help="store the runtime settings set in .env (skips stored keys)"
    )
    args = parser.parse_args(argv)
    if args.command == "generate-key":
        print(crypto.generate_key())
        return 0
    return asyncio.run(_run(args))


if __name__ == "__main__":
    sys.exit(main())
