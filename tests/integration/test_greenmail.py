"""Checks that the GreenMail container accepts the IMAP commands Herald relies on.

Run `docker compose up -d greenmail` first.
"""

import imaplib
import os
import time
from collections.abc import Iterator

import pytest

pytestmark = pytest.mark.integration

IMAP_HOST = os.environ.get("HERALD_TEST_IMAP_HOST", "localhost")
IMAP_PORT = int(os.environ.get("HERALD_TEST_IMAP_PORT", "3143"))
# Matches the user that docker-compose.yml creates in GreenMail.
IMAP_USER = "demo@herald.test"
IMAP_PASSWORD = "demo-password"  # noqa: S105


@pytest.fixture
def imap() -> Iterator[imaplib.IMAP4]:
    # GreenMail takes a few seconds to start, so retry for up to 30 seconds.
    deadline = time.monotonic() + 30
    while True:
        try:
            client = imaplib.IMAP4(IMAP_HOST, IMAP_PORT)
            break
        except OSError:
            if time.monotonic() > deadline:
                pytest.fail(f"No IMAP server at {IMAP_HOST}:{IMAP_PORT}. Is GreenMail running?")
            time.sleep(1)
    client.login(IMAP_USER, IMAP_PASSWORD)
    yield client
    client.logout()


def test_examine_opens_inbox_read_only(imap: imaplib.IMAP4) -> None:
    status, _ = imap.select("INBOX", readonly=True)  # imaplib sends EXAMINE for readonly

    assert status == "OK"
    assert imap.state == "SELECTED"
