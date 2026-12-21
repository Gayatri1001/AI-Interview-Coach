
import os
import smtplib
import ssl

from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

class EmailDeliveryError(Exception):
    """Raised when an invitation email cannot be delivered."""


def send_candidate_invitation_email(
    recipient_email: str,
    token: str,
    expires_at,
):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    sender_email = os.getenv("SMTP_FROM_EMAIL")
    use_tls = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    if not smtp_host or not sender_email:
        raise EmailDeliveryError(
            "SMTP host or sender email is not configured."
        )

    message = EmailMessage()
    message["Subject"] = "AI Interview Coach - Candidate Profile Invitation"
    message["From"] = sender_email
    message["To"] = recipient_email

    message.set_content(
        f"""
Hello,

A recruiter has invited you to link your Candidate account
to your AI Interview Coach profile.

Your one-time invitation token is:

{token}

This invitation expires at:
{expires_at.isoformat()}

Please log in to your Candidate account and submit this token
through the invitation acceptance endpoint.

If you did not expect this invitation, you can ignore this email.

Regards,
AI Interview Coach Team
"""
    )

    try:
        context = ssl.create_default_context()

        with smtplib.SMTP(
            smtp_host,
            smtp_port,
            timeout=20,
        ) as server:

            server.ehlo()

            if use_tls:
                server.starttls(context=context)
                server.ehlo()

            if smtp_username and smtp_password:
                server.login(smtp_username, smtp_password)

            server.send_message(message)

    except (OSError, smtplib.SMTPException) as exc:
        raise EmailDeliveryError(
            "Unable to deliver the candidate invitation email."
        ) from exc
