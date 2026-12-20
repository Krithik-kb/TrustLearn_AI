"""Safe CLI utility for provisioning TrustLearn admin and student accounts.

Never uses hardcoded default passwords. Passwords must be supplied explicitly via
CLI arguments, environment variables (TRUSTLEARN_ADMIN_PASSWORD / TRUSTLEARN_USER_PASSWORD),
or interactive prompt.
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.auth.repository import DuplicateUserError, create_user_account
from backend.db.seed import ensure_database_seeded


def _resolve_password(cli_password: str | None, env_var: str, label: str) -> str:
    if cli_password:
        return cli_password
    env_val = os.getenv(env_var)
    if env_val:
        return env_val
    if sys.stdin.isatty():
        pw = getpass.getpass(f"Enter password for {label}: ")
        confirm = getpass.getpass(f"Confirm password for {label}: ")
        if pw != confirm:
            raise SystemExit("Error: Passwords do not match.")
        return pw
    raise SystemExit(
        f"Missing password for {label}. Provide --password or set {env_var}."
    )


def _resolve_email(cli_email: str | None, label: str) -> str:
    if cli_email and cli_email.strip():
        return cli_email.strip()
    if sys.stdin.isatty():
        entered = input(f"Enter email address for {label}: ").strip()
        if entered:
            return entered
    raise SystemExit(f"Missing email for {label}. Provide --email or enter it interactively.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision TrustLearn user accounts safely.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    admin_p = subparsers.add_parser("create-admin", help="Provision an administrator account")
    admin_p.add_argument("--username", required=True)
    admin_p.add_argument("--email", required=True)
    admin_p.add_argument("--password", default=None)

    stu_p = subparsers.add_parser("create-student", help="Provision a student account linked to students.csv")
    stu_p.add_argument("--student-id", required=True)
    stu_p.add_argument("--username", required=True)
    stu_p.add_argument("--email", default=None)
    stu_p.add_argument("--password", default=None)

    args = parser.parse_args()
    ensure_database_seeded()

    if args.command == "create-admin":
        pw = _resolve_password(args.password, "TRUSTLEARN_ADMIN_PASSWORD", args.username)
        try:
            user = create_user_account(
                username=args.username,
                email=args.email,
                password=pw,
                role="admin",
            )
        except (ValueError, DuplicateUserError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Provisioned admin user '{user['username']}' (user_id={user['user_id']}).")
        return 0

    if args.command == "create-student":
        email = _resolve_email(args.email, args.username)
        pw = _resolve_password(args.password, "TRUSTLEARN_USER_PASSWORD", args.username)
        try:
            user = create_user_account(
                username=args.username,
                email=email,
                password=pw,
                role="student",
                student_id=args.student_id,
            )
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(
            f"Provisioned student user '{user['username']}' "
            f"(user_id={user['user_id']}, student_id={user['student_id']})."
        )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
