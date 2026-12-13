"""
SNOC LangGraph Workflow — Node: Validate Request.

Applies deterministic data quality and business validation rules to the
extracted information. No LLM involved — all rules are hardcoded.

Possible checks:
- Required fields exist
- POS code format (8 digits)
- OTP format (9 digits)
- Request type validity
- POS name non-empty if provided
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from workflow.logging.logger import get_logger, log_event
from workflow.state import WorkflowState

logger = get_logger(__name__)

# Valid request types (full names as returned by the extraction LLM)
_VALID_REQUEST_TYPES = {"VPN", "OTP Update", "Password Reset", "Unlock Account"}

# Request types that require pos_name
_REQUIRES_POS_NAME = {"VPN"}

# Request types that require region
_REQUIRES_REGION = {"VPN"}


# Every validator below returns None when the value is acceptable, or a
# French feedback message when it is not. Messages are collected and
# joined into the feedback sent back to the requester.
def _validate_pos_code(pos_code: str | None) -> str | None:
    if pos_code is None:
        return "Code POS manquant."
    if not pos_code.strip():
        return "Code POS manquant."
    if not pos_code.isdigit():
        return f"Le code POS doit contenir uniquement des chiffres, reçu '{pos_code}'."
    if len(pos_code) != 8:
        return f"Le code POS doit contenir exactement 8 chiffres, reçu {len(pos_code)} chiffres."
    return None


# otp_number is mandatory only for OTP Update requests: when `required`
# is False, a missing value is accepted, but a provided value must still
# be numeric and exactly 9 digits.
def _validate_otp_number(otp_number: str | None, required: bool = False) -> str | None:
    if otp_number is None:
        if required:
            return "Numéro OTP manquant (requis pour ce type de demande)."
        return None
    if not otp_number.strip():
        if required:
            return "Numéro OTP manquant (requis pour ce type de demande)."
        return None
    if not otp_number.isdigit():
        return f"Le numéro OTP doit contenir uniquement des chiffres, reçu '{otp_number}'."
    if len(otp_number) != 9:
        return f"Le numéro OTP doit contenir exactement 9 chiffres, reçu {len(otp_number)} chiffres."
    return None


def _validate_request_type(request_type: str | None) -> str | None:
    if request_type is None:
        return "Type de demande manquant."
    if not request_type.strip():
        return "Type de demande manquant."
    if request_type not in _VALID_REQUEST_TYPES:
        return f"Type de demande invalide '{request_type}'. Doit être l'un de : {', '.join(sorted(_VALID_REQUEST_TYPES))}."
    return None


# pos_name is required only for VPN requests; for other types a value
# that is present but blank is still rejected ("Nom POS vide.").
def _validate_pos_name(pos_name: str | None, required: bool = False) -> str | None:
    if required:
        if pos_name is None or not pos_name.strip():
            return "Nom POS manquant (requis pour ce type de demande)."
        return None
    if pos_name is not None and not pos_name.strip():
        return "Nom POS vide."
    return None


# region is checked only when required (VPN); optional regions are never
# validated, so this helper always returns None in the optional branch.
def _validate_region(region: str | None, required: bool = False) -> str | None:
    if required:
        if region is None or not region.strip():
            return "Région manquante (requise pour ce type de demande)."
        return None
    return None


def validate_request(state: WorkflowState) -> dict[str, Any]:
    """Apply deterministic validation rules to extracted fields.

    Rules per request type:

    ===============  ==========  ===========  ============  =============
    Field            VPN         OTP Update    Pass. Reset   Unlock Acc.
    ===============  ==========  ===========  ============  =============
    request_type     required    required     required      required
    pos_code         8 digits    8 digits     8 digits      8 digits
    pos_name         required    optional     optional      optional
    region           required    optional     optional      optional
    otp_number       irrelevant  9 digits     irrelevant    irrelevant
    error_message    stored      stored       stored        stored
    ===============  ==========  ===========  ============  =============

    Returns a dict with:
    - validation_passed: bool
    - feedback: str (empty string on success, error messages on failure)
    """
    email_id = state.get("email_id", "")
    workflow_id = state.get("workflow_id", "")

    errors: list[str] = []

    request_type = state.get("request_type")

    # ── Validate request_type ───────────────────────────────────────────
    err = _validate_request_type(request_type)
    if err:
        errors.append(err)

    # ── Validate pos_code (always required) ────────────────────────────
    err = _validate_pos_code(state.get("pos_code"))
    if err:
        errors.append(err)

    # ── Validate pos_name (required for VPN, optional for others) ──────
    requires_pos_name = request_type in _REQUIRES_POS_NAME
    err = _validate_pos_name(state.get("pos_name"), required=requires_pos_name)
    if err:
        errors.append(err)

    # ── Validate otp_number (required for OTP Update, used as phone for VPN) ──
    otp_number = state.get("otp_number")
    if request_type == "OTP Update":
        err = _validate_otp_number(otp_number, required=True)
        if err:
            errors.append(err)
    # VPN: the extracted otp_number is reused as the phone number for the
    # VPN account; it is checked only when a value was provided.
    elif request_type == "VPN":
        if otp_number:
            if not otp_number.isdigit():
                errors.append(f"Le téléphone doit contenir uniquement des chiffres, reçu '{otp_number}'.")
            elif len(otp_number) != 9:
                errors.append(f"Le téléphone doit contenir exactement 9 chiffres, reçu {len(otp_number)} chiffres.")

    # ── Validate region (required for VPN, optional for others) ────────
    requires_region = request_type in _REQUIRES_REGION
    err = _validate_region(state.get("region"), required=requires_region)
    if err:
        errors.append(err)

    # ── Build result ───────────────────────────────────────────────────
    # Success = no errors; otherwise feedback is a French bullet list of
    # every failed check, which is sent back to the requester.
    passed = len(errors) == 0
    feedback = "" if passed else "Échec de la validation :\n" + "\n".join(
        f"- {e}" for e in errors
    )

    # Log the outcome; the event status mirrors validation_passed.
    log_event(logger, {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "workflow_id": workflow_id,
        "email_id": email_id,
        "node": "validate_request",
        "action": "Validate extracted request data",
        "status": "success" if passed else "failure",
        "duration_ms": 0,
        "message": "All fields passed validation." if passed
                   else f"Validation failed: {len(errors)} error(s)",
        "details": {
            "validation_passed": passed,
            "feedback": feedback,
        },
    })

    return {
        "validation_passed": passed,
        "feedback": feedback,
    }
