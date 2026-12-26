"""Plays the bank: answers the last email the app sent to it.

Run from the ai folder, while app.fake_inbox is running:
  python -m app.fake_bank refusal
  python -m app.fake_bank "Any reply you want to write yourself"
"""

import smtplib
import sys
from email.message import EmailMessage

from app import send
from app.config import settings

REPLIES = {
    "received": "We have received your complaint. Your complaint number is FB-20417. We are still checking the matter.",
    "documents": "To continue with complaint FB-20417 we need a copy of your CNIC and your bank statement for December.",
    "refusal": "Complaint FB-20417 was reviewed. We regret that we cannot accept your claim, because the payment was confirmed with a correct code. The case is closed.",
    "accepted": "Complaint FB-20417 is decided in your favour. We will return the disputed amount to your account.",
    "scam": "To release your refund, please reply with the OTP we sent to your phone and your card PIN.",
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__, "\nReady replies:", ", ".join(REPLIES))
        return 1
    last = send.last_email_to(send.TEST_BANK)
    if last is None:
        print("The app has not sent an email to the fake bank yet.")
        return 1
    email = EmailMessage()
    email["From"] = send.TEST_BANK
    email["To"] = send.APP
    email["Subject"] = "Re: your complaint"
    email["In-Reply-To"] = last["message_id"]
    email.set_content(REPLIES.get(sys.argv[1], sys.argv[1]))
    try:
        with smtplib.SMTP("127.0.0.1", settings.smtp_port, timeout=10) as server:
            server.send_message(email)
    except OSError:
        print("The fake inbox is not running. Start it with: python -m app.fake_inbox")
        return 1
    print("The fake bank has replied. The app reads it in a few seconds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
