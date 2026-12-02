import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.models import User, EmergencyContact
from backend.services.sms_service import SMSService

logger = logging.getLogger("kavach.notification")

class NotificationService:
    @classmethod
    def dispatch_sos(
        cls,
        db: Session,
        user: Optional[User],
        guest_phone: Optional[str],
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        address: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Dispatch emergency alerts:
        - Authenticated user: Send to ALL verified emergency contacts.
        - Guest user: Send ONLY to the specified personal emergency number.
        """
        results: List[Dict[str, Any]] = []
        recipient_phones: List[str] = []

        if user:
            # Authenticated user flow
            user_name = user.full_name
            # Query verified emergency contacts
            verified_contacts = (
                db.query(EmergencyContact)
                .filter(EmergencyContact.user_id == user.id, EmergencyContact.is_verified == True)
                .all()
            )

            if not verified_contacts:
                logger.warning(f"User {user.id} triggered SOS but has no verified emergency contacts.")
                return {
                    "dispatched_count": 0,
                    "recipients": [],
                    "results": [],
                    "status": "NO_VERIFIED_CONTACTS",
                    "provider": "Twilio" if SMSService.is_twilio_configured() else "DEMO_SIMULATOR",
                    "message": "SOS recorded, but you have no verified contacts to notify. Please add and verify contacts in your dashboard."
                }

            for contact in verified_contacts:
                sms_res = SMSService.send_sos_alert(
                    to_phone=contact.phone,
                    user_name=f"{user_name} ({user.phone})",
                    latitude=latitude,
                    longitude=longitude,
                    address=address
                )
                recipient_phones.append(f"{contact.name} ({contact.phone})")
                results.append(sms_res)

        else:
            # Guest flow - notify strictly the supplied guest emergency phone
            if not guest_phone:
                return {
                    "dispatched_count": 0,
                    "recipients": [],
                    "results": [],
                    "status": "ERROR_NO_PHONE",
                    "provider": "None",
                    "message": "Guest emergency phone number is required to trigger guest SOS."
                }

            user_name = "Guest User (Kavach-X Web)"
            sms_res = SMSService.send_sos_alert(
                to_phone=guest_phone,
                user_name=user_name,
                latitude=latitude,
                longitude=longitude,
                address=address
            )
            recipient_phones.append(guest_phone)
            results.append(sms_res)

        # Check aggregate status
        all_success = all(r.get("success", False) for r in results)
        any_success = any(r.get("success", False) for r in results)
        overall_status = "DELIVERED" if all_success else ("PARTIAL" if any_success else "FAILED")

        provider_name = "Twilio" if SMSService.is_twilio_configured() else "DEMO_SIMULATOR (Twilio Unconfigured)"

        return {
            "dispatched_count": len(results),
            "recipients": recipient_phones,
            "results": results,
            "status": overall_status,
            "provider": provider_name,
            "message": f"Emergency alert sent to {len(results)} recipient(s)."
        }
