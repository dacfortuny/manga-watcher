import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv

from src.global_variables import CALENDAR_URL

load_dotenv()

# Email sections, in order: key in the changes dict -> heading
SECTIONS = {
    "entries_added": "The following new volumes were detected in the Listado Manga calendar:",
    "entries_date_changed": "The release date of the following volumes changed:",
    "entries_removed": "The following volumes were removed from the Listado Manga calendar:",
}


def build_body(changes: dict[str, list[str]]) -> str:
    """
    Build the email body: one section per non-empty kind of change.
    Args:
        changes (dict[str, list[str]]): Formatted lines for each kind of change
            (see src.changes.compute_changes).
    Returns:
        str: The plain-text body.
    """
    parts = [
        heading + "\n" + "\n".join(changes[key]) + "\n"
        for key, heading in SECTIONS.items()
        if changes.get(key)
    ]
    parts.append(f"Source: {CALENDAR_URL}")
    return "\n".join(parts)


def send_email(changes: dict[str, list[str]]):
    """
    Send an email with the given changes.
    Args:
        changes (dict[str, list[str]]): Formatted lines for each kind of change
            (see src.changes.compute_changes).
    Raises:
        EnvironmentError: If a required SMTP setting is missing.
    """

    required = ["SMTP_HOST", "SMTP_USER", "SMTP_PASS", "EMAIL_TO"]
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        raise EnvironmentError(f"Missing required environment variables: {', '.join(missing)}")

    smtp_user = os.environ["SMTP_USER"]

    msg = EmailMessage()
    msg["Subject"] = "ListadoManga: release date changes detected"
    msg["From"] = os.environ.get("EMAIL_FROM", smtp_user)
    msg["To"] = os.environ["EMAIL_TO"]
    msg.set_content(build_body(changes))

    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587"))) as s:
        s.starttls()
        s.login(smtp_user, os.environ["SMTP_PASS"])
        s.send_message(msg)
