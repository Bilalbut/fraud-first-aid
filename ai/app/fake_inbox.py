"""A pretend bank inbox on this computer. It keeps every email as a file.

Run from the ai folder:  python -m app.fake_inbox
"""

import time
from email import message_from_bytes, policy

from aiosmtpd.controller import Controller

from app.config import settings


class Inbox:
    async def handle_DATA(self, server, session, envelope):
        settings.inbox_folder.mkdir(parents=True, exist_ok=True)
        file = settings.inbox_folder / f"{time.time_ns()}.eml"
        file.write_bytes(envelope.content)
        email = message_from_bytes(envelope.content, policy=policy.default)
        print(f"New email for {email['To']}: {email['Subject']} -> {file.name}", flush=True)
        return "250 OK"


if __name__ == "__main__":
    server = Controller(Inbox(), hostname="127.0.0.1", port=settings.smtp_port)
    server.start()
    print(f"Fake bank inbox is open on port {settings.smtp_port}. Ctrl+C stops it.", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()
