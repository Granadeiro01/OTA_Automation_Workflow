"""
email_sender.py — Send templated messages to guests via Gmail SMTP.

Public API:
  send_guest_email(to_email, subject, body, smtp_config) -> bool

This module handles the actual email delivery. It:
1. Connects to Gmail SMTP server (smtp.gmail.com:587)
2. Authenticates using Gmail App Password (not regular password)
3. Sends plaintext email to guest
4. Handles errors gracefully (logs but doesn't crash)

IMPORTANT: Guest email must come from somewhere:
  - Google Sheets column (preferred)
  - CSV file
  - Manual configuration
  - iCal extension (if platform provides it)
"""

import logging
import smtplib
from dataclasses import dataclass
from email.mime.text import MIMEText
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SmtpConfig:
    """Gmail SMTP credentials."""
    gmail_address: str       # e.g. "youremail@gmail.com"
    gmail_app_password: str  # 16-char App Password (NOT regular password)


def send_guest_email(
    to_email: str,
    subject: str,
    body: str,
    smtp_config: SmtpConfig,
) -> bool:
    """
    Send an email to a guest via Gmail SMTP.

    Args:
        to_email: Guest's email address
        subject: Email subject line (e.g. "Welcome to our property!")
        body: Email body (plaintext)
        smtp_config: SmtpConfig with gmail_address and gmail_app_password

    Returns:
        True if email sent successfully, False on any error.
        NEVER raises — all exceptions are caught, logged, and False returned.

    Log levels:
        INFO: "Email sent to {to_email}"
        ERROR: SMTP connection failed, authentication failed, or send failed
    """
    if not to_email or not smtp_config.gmail_address or not smtp_config.gmail_app_password:
        logger.error(
            "Cannot send email: missing credentials (to_email=%r, gmail=%r)",
            bool(to_email),
            bool(smtp_config.gmail_address),
        )
        return False

    try:
        # Step 1: Create email message
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = smtp_config.gmail_address
        msg["To"] = to_email

        # Step 2: Connect to Gmail SMTP server
        # Gmail requires TLS on port 587
        server = smtplib.SMTP("smtp.gmail.com", 587, timeout=10)
        server.starttls()  # Upgrade connection to TLS

        # Step 3: Authenticate with Gmail App Password
        # IMPORTANT: Use 16-char App Password, NOT regular Gmail password
        server.login(smtp_config.gmail_address, smtp_config.gmail_app_password)

        # Step 4: Send the email
        server.sendmail(
            from_addr=smtp_config.gmail_address,
            to_addrs=[to_email],
            msg=msg.as_string(),
        )

        # Step 5: Close connection
        server.quit()

        logger.info(
            "Email sent successfully to %r (subject: %r)",
            to_email,
            subject,
        )
        return True

    except smtplib.SMTPAuthenticationError as e:
        logger.error(
            "Gmail SMTP authentication failed: %s — check gmail_address and gmail_app_password",
            e,
        )
        return False

    except smtplib.SMTPException as e:
        logger.error("Gmail SMTP error: %s", e, exc_info=True)
        return False

    except Exception as e:
        logger.error("Unexpected error sending email: %s", e, exc_info=True)
        return False


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")

    print("email_sender.py smoke test")

    # Test 1: validate SmtpConfig
    cfg = SmtpConfig(gmail_address="test@gmail.com", gmail_app_password="abcd1234efgh5678")
    assert cfg.gmail_address == "test@gmail.com"
    print("  SmtpConfig creation: OK")

    # Test 2: send_guest_email with missing credentials (should return False, not crash)
    result = send_guest_email(
        to_email="guest@example.com",
        subject="Test",
        body="Test message",
        smtp_config=SmtpConfig(gmail_address="", gmail_app_password=""),
    )
    assert result is False, "Should return False on missing credentials"
    print("  Missing credentials handled gracefully: OK")

    # Test 3: send with invalid password (actual SMTP attempt)
    # This WILL try to connect — only run if you want to test real Gmail
    if len(sys.argv) > 1 and sys.argv[1] == "--with-smtp-test":
        result = send_guest_email(
            to_email="test@example.com",
            subject="Test",
            body="Test message",
            smtp_config=SmtpConfig(gmail_address="test@gmail.com", gmail_app_password="invalid"),
        )
        assert result is False, "Should return False on auth failure"
        print("  Auth failure handled gracefully: OK")
    else:
        print("  (Skipping live SMTP test — pass --with-smtp-test to enable)")

    print("email_sender smoke test PASSED")
