"""Standalone Resend HTTPS API test script for Assignment Team Registration.

Run explicitly to send a single test email using credentials from backend/.env.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal  # noqa: E402
from app.services.email_service import send_resend_test_email  # noqa: E402


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Send a single test email via Resend HTTPS API."
    )
    parser.add_argument(
        "--to",
        dest="recipient",
        default=None,
        help="Optional test recipient email address (defaults to RESEND_FROM_EMAIL).",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        result = send_resend_test_email(db, recipient_email=args.recipient)

    if result["ok"]:
        print(f"SUCCESS: {result['message']} (id={result.get('provider_message_id')})")
        return 0

    print(f"ERROR: {result['message']}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
