import logging
from typing import Dict, Any, Optional
import requests
from backend.config import settings

logger = logging.getLogger("kavach.sms")

class SMSService:
    @staticmethod
    def is_twilio_configured() -> bool:
        return bool(
            settings.TWILIO_ACCOUNT_SID and 
            settings.TWILIO_AUTH_TOKEN and 
            settings.TWILIO_PHONE_NUMBER and
            "your_" not in settings.TWILIO_ACCOUNT_SID.lower()
        )

    @classmethod
    def send_sms(cls, to_phone: str, body: str) -> Dict[str, Any]:
        """
        Send an SMS message using Twilio REST API if configured,
        or record mock delivery in Demo mode.
        """
        to_phone = to_phone.strip()
        if not to_phone.startswith("+"):
            # Normalize Indian/standard phone numbers if prefix omitted
            if len(to_phone) == 10:
                to_phone = f"+91{to_phone}"
            else:
                to_phone = f"+{to_phone}"

        if cls.is_twilio_configured():
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
                auth = (settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
                payload = {
                    "From": settings.TWILIO_PHONE_NUMBER,
                    "To": to_phone,
                    "Body": body,
                }
                response = requests.post(url, data=payload, auth=auth, timeout=10)
                if response.status_code in (200, 201):
                    res_data = response.json()
                    logger.info(f"Twilio SMS sent to {to_phone}: SID {res_data.get('sid')}")
                    return {
                        "success": True,
                        "provider": "Twilio",
                        "status": "SENT",
                        "to": to_phone,
                        "sid": res_data.get("sid"),
                        "message": "SMS dispatched successfully via Twilio Gateway."
                    }
                else:
                    err_msg = response.text
                    logger.error(f"Twilio SMS failure to {to_phone}: {response.status_code} - {err_msg}")
                    return {
                        "success": False,
                        "provider": "Twilio",
                        "status": "FAILED",
                        "to": to_phone,
                        "error": f"Twilio API error ({response.status_code}): {err_msg}"
                    }
            except Exception as e:
                logger.error(f"Twilio connection exception to {to_phone}: {e}")
                return {
                    "success": False,
                    "provider": "Twilio",
                    "status": "ERROR",
                    "to": to_phone,
                    "error": str(e)
                }
        else:
            # Twilio is not configured; in DEMO mode provide transparent simulation
            logger.info(
                f"[DEMO SMS SIMULATION] To: {to_phone} | Body: {body} "
                f"(Twilio credentials not configured in environment)"
            )
            return {
                "success": True,
                "provider": "DEMO_SIMULATOR (Twilio Unconfigured)",
                "status": "DELIVERED_SIMULATED",
                "to": to_phone,
                "message": f"Simulated SMS delivered to {to_phone}. (Set TWILIO_* keys in .env for live carrier delivery)",
                "body_preview": body[:120] + "..." if len(body) > 120 else body
            }

    @classmethod
    def send_sos_alert(
        cls, 
        to_phone: str, 
        user_name: str, 
        latitude: Optional[float] = None, 
        longitude: Optional[float] = None,
        address: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Build and send an urgent SOS emergency message with location coordinates
        and a Google Maps hyperlink.
        """
        loc_str = "Unknown / GPS Disabled"
        maps_link = ""
        if latitude is not None and longitude is not None:
            loc_str = f"Lat: {latitude:.5f}, Lng: {longitude:.5f}"
            maps_link = f"https://www.google.com/maps?q={latitude},{longitude}"

        body = (
            f"EMERGENCY ALERT from KAVACH-X!\n"
            f"{user_name} has activated emergency SOS.\n"
            f"Location: {address or loc_str}\n"
        )
        if maps_link:
            body += f"Track Live Location: {maps_link}\n"
        body += "Please reach out or alert authorities immediately."

        return cls.send_sms(to_phone=to_phone, body=body)

    @classmethod
    def send_contact_otp(cls, to_phone: str, contact_name: str, otp: str) -> Dict[str, Any]:
        """
        Send a one-time verification passcode for an emergency contact.
        """
        body = (
            f"KAVACH-X Emergency Contact Verification:\n"
            f"Hello {contact_name}, your OTP to verify as a trusted safety contact is: {otp}.\n"
            f"Valid for 10 minutes. Do not share this code."
        )
        return cls.send_sms(to_phone=to_phone, body=body)
