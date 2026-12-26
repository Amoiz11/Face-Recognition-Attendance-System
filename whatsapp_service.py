"""WhatsApp notification service powered by Twilio."""

from datetime import datetime
import logging
import os
from typing import Tuple

from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

logger = logging.getLogger(__name__)


class WhatsAppService:
    """Sends attendance notification messages to parents via Twilio WhatsApp."""

    def __init__(self) -> None:
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.twilio_whatsapp = os.getenv(
            "TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886"
        )
        self.client = (
            Client(self.account_sid, self.auth_token)
            if self.account_sid and self.auth_token
            else None
        )

    @staticmethod
    def _format_whatsapp_number(phone_number: str) -> str:
        """Normalize a local or international phone number to Twilio WhatsApp format."""
        if phone_number.startswith("whatsapp:"):
            return phone_number
        if not phone_number.startswith("+"):
            phone_number = "+92" + phone_number.lstrip("0")
        return f"whatsapp:{phone_number}"

    def send_attendance_message(
        self,
        parent_number: str,
        student_name: str,
        roll_number: str,
    ) -> Tuple[bool, str]:
        """Send an attendance confirmation message to a student's parent.

        Returns:
            A tuple of (success, message_sid_or_error).
        """
        if not self.client:
            error_msg = "Twilio credentials are not configured in environment variables."
            logger.error(error_msg)
            return False, error_msg

        try:
            formatted_number = self._format_whatsapp_number(parent_number)
            now = datetime.now()
            body = (
                f"Attendance marked: {student_name} ({roll_number}) "
                f"on {now.strftime('%d-%b-%Y')} at {now.strftime('%I:%M %p')}"
            )
            message = self.client.messages.create(
                from_=self.twilio_whatsapp,
                to=formatted_number,
                body=body,
            )
            return True, message.sid
        except Exception as exc:
            logger.error("WhatsApp error: %s", exc)
            return False, str(exc)
