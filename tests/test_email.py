from unittest.mock import patch

from src.email import send_email

ENV = {
    "SMTP_HOST": "smtp.example.com",
    "SMTP_USER": "user@example.com",
    "SMTP_PASS": "secret",
    "EMAIL_TO": "to@example.com",
}


def _sent_body(changes: dict) -> str:
    with patch.dict("os.environ", ENV), patch("src.email.smtplib.SMTP") as smtp:
        send_email(changes)
    msg = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    return msg.get_content()


def test_send_email_includes_all_sections():
    body = _sent_body({
        "entries_added": ["\nMartes, 1 de diciembre de 2026", "- One Piece nº 120"],
        "entries_removed": ["\nMartes, 1 de diciembre de 2026", "- Naruto nº 1"],
        "entries_date_changed": ["- Dragon Ball nº 3\n  Martes, 1 de diciembre de 2026 → Diciembre de 2026"],
    })
    assert "new volumes" in body and "One Piece nº 120" in body
    assert "removed" in body and "Naruto nº 1" in body
    assert "release date of the following volumes changed" in body
    assert "Martes, 1 de diciembre de 2026 → Diciembre de 2026" in body


def test_send_email_omits_empty_date_changed_section():
    body = _sent_body({
        "entries_added": ["\nMartes, 1 de diciembre de 2026", "- One Piece nº 120"],
        "entries_removed": [],
        "entries_date_changed": [],
    })
    assert "release date" not in body
