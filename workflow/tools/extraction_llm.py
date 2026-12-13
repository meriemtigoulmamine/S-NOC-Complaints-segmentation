"""
SNOC Workflow — LLM Information Extraction Tool.

Extracts structured fields (request_type, pos_code, pos_name, otp_number,
error_message) from complaint emails. Two backends are selectable via the
USE_LOCAL_LLM env var, evaluated once at import time:
- Gemini API (default when USE_LOCAL_LLM is falsy): google-genai SDK,
  throttled by a token-bucket rate limiter (15 requests/minute).
- Local OpenAI-compatible endpoint (USE_LOCAL_LLM=true, e.g. Majesteye):
  openai client, not rate limited.

Per the architecture principle "AI Performs Extraction Only", this tool
only extracts — it never validates, routes, or executes business rules.
Calls are retried up to 3 times with exponential backoff; on persistent
failure a RuntimeError is raised so the workflow can escalate.
"""

from __future__ import annotations 

import json
import re
import time
from typing import Any, Optional

from openai import OpenAI
from pydantic import BaseModel , Field 
from workflow.config.settings import (
    GEMINI_API_KEY,
    USE_LOCAL_LLM,
    LOCAL_LLM_URL,
    LOCAL_LLM_API_KEY,
    LOCAL_LLM_MODEL,
)
from workflow.logging.logger import get_logger , log_event

logger = get_logger(__name__)

GEMINI_MODEL = "gemma-4-26b-a4b-it"
# Gemini is throttled to 15 requests/min; all calls are retried up to 3 times.
MAX_RETRIES = 3
RATE_LIMIT_RPM = 15 


class ExtractionResult(BaseModel):
    """ what the LLM should extract from the email. """
    
    request_type: Optional[str] = Field(
        default=None ,
        description = "one of four : VPN , OTP Update , Password Reset , Unlock Account"
    )

    pos_code: Optional[str] = Field(
        default=None ,
        description = "pos identifier , exactly 8 digits"
    )   

    pos_name: Optional[str] = Field(
        default=None ,
        description = "Human-readable POS name or GSM owner name"
    )
    
    otp_number: Optional[str] = Field(
        default=None ,
        description = "9-digit Djezzy phone number for OTP (raw digits only, no formatting)"
    )

    error_message: Optional[str] = Field(
        default=None ,
        description = "any error text from the email body (verbatim)"
    )

# ---------------------------------------------------------------------------
# Backend selection
# ---------------------------------------------------------------------------

# Local path (USE_LOCAL_LLM=true): OpenAI-compatible endpoint (e.g. Majesteye/vLLM).
if USE_LOCAL_LLM:
    logger.info("Using local LLM at %s (model: %s)", LOCAL_LLM_URL, LOCAL_LLM_MODEL)
    _client = OpenAI(base_url=LOCAL_LLM_URL, api_key=LOCAL_LLM_API_KEY)
    _model = LOCAL_LLM_MODEL
else:
    # Gemini path: google-genai SDK; the rate limiter defined below applies only to this branch.
    from google import genai 
    from google.genai import types
    from google.genai.errors import APIError , ClientError , ServerError

    logger.info("Using Gemini API (model: %s)", GEMINI_MODEL)
    _client = genai.Client(api_key=GEMINI_API_KEY)
    _model = GEMINI_MODEL

    # Token-bucket rate limiter: full-bucket start, fixed-window refill, polling acquire.
    class _RateLimiter:
        """Blocks if we're calling Gemini too fast (max 15 req/min)."""
        def __init__(self, max_tokens: int , window_sec: int):
            self.max_tokens = max_tokens
            self.window_sec = window_sec
            # Bucket starts full so the first requests are not delayed.
            self.tokens = max_tokens
            self.last_refill = time.monotonic()
        
        def acquire(self) -> None:
            self._refill()
            # Poll once per second until a token frees up, then consume one.
            while self.tokens <= 0: 
                time.sleep(1)
                self._refill()
            self.tokens -= 1

        def _refill(self) -> None:
            now = time.monotonic()
            elapsed = now - self.last_refill
            # Fixed-window refill: the whole bucket resets after the window elapses (no partial accumulation).
            if elapsed > self.window_sec:
                self.tokens = self.max_tokens
                self.last_refill = now
              
    # Shared, process-wide bucket: 15 tokens per 60-second window.
    _rate_limiter = _RateLimiter(max_tokens=RATE_LIMIT_RPM, window_sec=60)

# The five workflow-state fields the LLM may produce; extraction is limited to these.
_EXTRACTABLE_FIELDS = ["request_type", "pos_code", "pos_name", "otp_number", "error_message"]


def _normalize_otp(raw: str | None) -> str | None:
    if raw is None:
        return None
    # Keep digits only: strip spaces, dashes, '+', parentheses, etc.
    cleaned = re.sub(r'\D', '', raw)
    if not cleaned:
        return None
    # Strip leading 00 (international double-zero prefix)
    while cleaned.startswith('00'):
        cleaned = cleaned[2:]
    # Strip leading 213 (Algerian country code) if total is 12+ digits
    if cleaned.startswith('213') and len(cleaned) >= 12:
        cleaned = cleaned[3:]
    # Strip leading 0 if total is 10+ digits (means 0-padded 9-digit number)
    if cleaned.startswith('0') and len(cleaned) >= 10:
        cleaned = cleaned[1:]
    # If nothing remains after stripping, treat the OTP as absent rather than empty.
    return cleaned if len(cleaned) > 0 else None


def extract_fields(
    subject:str,
    body:str,
    existing_state:dict[str, Any],
    workflow_id: str="",
    email_id: str="",
    parent_context: dict[str, str] | None = None,
) -> dict[str, Any]:
    """ Extract missing fields from an email using Gemini . 
    
    only extract fields that are still None/empty in existing_state. 
    Never overwrite existing values. 
    
    Returns:
        Dict with only the newly extracted fields (empty dict if nothing missing).
    """

    # 1 - figuring out what is missing 

    fields_to_extract = [
        f for f in _EXTRACTABLE_FIELDS 
        if not existing_state.get(f)
    ]

    # Nothing missing: skip the LLM entirely — existing validated values are never overwritten.
    if not fields_to_extract:
        logger.info("All fields already extracted , nothing to do.")
        return {}
    
    # 2 - building the prompt 

    # Prompt in French + Algerian Darija (support language); the LLM is instructed
    # to extract only, never to guess values or perform validation.
    system_instruction = (
        "Tu es un assistant d'extraction pour les emails de réclamation SNOC. "
        "Les emails sont rédigés en français ou en darija algérienne (mélange d'arabe et de français). "
        "Ton rôle : extraire UNIQUEMENT les champs demandés avec la plus grande précision.\n\n"
        "RÈGLES STRICTES — NE JAMAIS ENFREINDRE CES RÈGLES :\n"
        "1. N'invente JAMAIS une valeur. Si tu n'es pas certain à 100%, retourne null.\n"
        "2. Ne devine JAMAIS. Ne fais JAMAIS de correspondance partielle.\n"
        "3. N'extrais JAMAIS de données provenant des signatures d'email, des pieds de page, "
        "des en-têtes de réponse/transfert, des informations de l'expéditeur, "
        "des numéros de téléphone personnels, des rôles, des titres, des adresses email.\n"
        "   Les signatures contiennent souvent : '---', '________________________________', "
        "'Envoyé depuis', 'Sent from', 'Obtenir Outlook', 'De :', 'From:', 'Envoyé :', 'Sent:', "
        "'Objet :', 'Subject:', 'Mobile:', 'M:', 'Tél:', 'POS Representative', 'Pos Supervisor', "
        "'POS REPRESENTATIVE', 'Whls Bu', 'Contact Center Advisor', 'Help Desk'.\n"
        "4. N'extrais que du corps PRINCIPAL du message (la dernière réponse en haut). "
        "Ignore les anciens messages cités plus bas dans le fil de discussion.\n"
        "5. Si tu vois plusieurs nombres d'un type (ex. deux numéros OTP), "
        "prends le PREMIER dans l'ordre de lecture pour les nouveaux emails, "
        "ou le NOUVEAU (marqué 'Nouveau', 'New', 'vers le', 'par le numéro') pour les changements.\n"
        "6. Si tu ne trouves AUCUN champ extractible, retourne null pour tous les champs demandés.\n"
        "7. Retourne null pour les champs que tu ne trouves pas.\n"
    )

    user_prompt = (
        f"Sujet : {subject}\n\n"
        f"Corps du message :\n{body}\n\n"
    )

    # Replies get the original request as extra context so bare values
    # (e.g. a lone POS code) can be resolved against the parent email.
    if parent_context:
        user_prompt += (
            "--- CONTEXTE DE LA DEMANDE ORIGINALE (réponse à cet email) ---\n"
            f"Sujet original : {parent_context.get('subject', '')}\n"
            f"Corps original :\n{parent_context.get('body', '')}\n"
            "--- FIN DU CONTEXTE ---\n\n"
            "INSTRUCTION SPÉCIALE : Ce message est une RÉPONSE à l'email ci-dessus. "
            "Utilise le contexte de l'email original pour comprendre le sens des informations "
            "fournies dans cette réponse. Par exemple, si l'email original demandait un VPN "
            "et que la réponse contient juste un numéro, ce numéro est probablement le pos_code.\n\n"
        )

    user_prompt += (
        f"Extrais ces champs : {', '.join(fields_to_extract)}\n\n"
        "INSTRUCTIONS DÉTAILLÉES POUR CHAQUE CHAMP :\n\n"

        "--- request_type ---\n"
        "L'un de ces 4 types exactement. Traduis les expressions darija vers le type approprié :\n"
        "  - VPN : 'VPN', 'accès VPN', 'création VPN', 'session Snoc', 'accès Snoc', "
        "'nouveau VPN', 'حابس VPN', 'VPN nouveau', 'accès Web vpn', 'Création S-NOC', "
        "'Création compte SNOC', 'Nouvelle POS', 'New snoc', 'accès new snoc'\n"
        "  - OTP Update : 'changement OTP', 'changement token', 'changement numéro', "
        "'mise à jour OTP', 'MJ OTP', 'OTP تبديل', 'changement n réception', "
        "'changement msisdn', 'changement num qui reçoit', 'changement N réception', "
        "'changement numéro de réception', 'Changement du Num', 'Otp', 'OTP'\n"
        "  - Password Reset : 'mot de passe', 'password', 'réinitialisation', 'réinitialiser', "
        "'mdp', 'الباسوور', 'cod pin', 'Cod pin', 'code pin', 'réinitialisation pw', "
        "'réinitialisation snoc', 'créer un mot de passe', 'création mot de passe'\n"
        "  - Unlock Account : 'bloqué', 'locked', 'débloquer', 'déverrouiller', 'compte bloqué', "
        "'compte مبلوك', 'compte bloquer', 'compte loked', 'compte locked', "
        "'réactivation compte', 'votre compte est bloqué', 'Accont locked', "
        "'Account is locked', 'Account Locked', 'Pb accès snoc', 'Problème snoc', "
        "'Problème d'accès snoc', 'Snoc bloqué', 'Snoc locked', 'Compte SNOC bloquer'\n\n"
        "ATTENTION : 'Blocage' en sujet peut être un Password Reset (réinitialisation cod pin) "
        "pas Unlock Account. Lis le corps pour confirmer.\n"
        "ATTENTION : 'Accès snoc' sans 'VPN' explicite est souvent une demande VPN. "
        "Vérifie si le corps demande un accès.\n"
        "ATTENTION : 'Problème New snoc' avec 'Token' et 'account locked' est Unlock Account, "
        "pas OTP Update. Le token est reçu APRÈS déblocage.\n\n"

        "--- pos_code ---\n"
        "Exactement 8 chiffres. Identifiant unique du point de vente (PDV/POS).\n"
        "Règles :\n"
        "  - Souvent étiqueté : PDV, POS, pdv, pos, code, Code, Code PDV, Code pdv, "
        "code pdv, Code Pos, Code pos, Code PDVA\n"
        "  - Parfois c'est juste un nombre ISOLÉ de 8 chiffres dans l'email "
        "(sans étiquette mais c'est le pos_code).\n"
        "  - Si tu vois UN SEUL nombre de 8 chiffres dans tout l'email, "
        "c'est presque certainement le pos_code (même sans étiquette explicite).\n"
        "  - Si tu vois PLUSIEURS nombres de 8 chiffres, prends celui associé à "
        "PDV/POS/code. Si aucun n'est étiqueté, prends le PREMIER.\n"
        "  - Les chiffres arabes (٠١٢٣٤٥٦٧٨٩) → convertis en chiffres latins.\n"
        "  - NE confonds PAS avec l'otp_number : un nombre de 8 chiffres est TOUJOURS "
        "potentiellement un pos_code ; un nombre de 9-10 chiffres est un otp_number.\n\n"

        "--- pos_name ---\n"
        "Nom du POS (point de vente) ou nom du propriétaire GSM.\n"
        "Règles :\n"
        "  - Souvent après : 'GSM', 'Raison Social', 'Raison Sociale', 'Nom:', 'nom'\n"
        "  - Exemples de VRAIS pos_name : 'GSM Zenati', 'GSM KARA SLIMANE', "
        "'GSM Omara bilal', 'GSM mazhoud', 'GSM zouaghi Ahmed', 'GSM Boulkraa salim', "
        "'GSM MOURAD HEDDI', 'GSM fercha', 'GSM LAOUAR', 'GSM KRIKA', 'GSM RAGHEB', "
        "'GSM BEN KHELIFA', 'GSM HAICHOUR', 'GSM BOUSSAHLE YOUSSRI', 'GSM Zabat', "
        "'GSM ZERARI', 'GSM LOUAZANI', 'GSM MAADANI', 'Kiosque Al Djazair', "
        "'Kiosque Centre', 'GSM LADJROUD SOFIANE', 'GSM HAOUAM', 'GSM place phone', "
        "'GSM SAAD', 'GSM SABRI'\n"
        "  - NE retourne JAMAIS le nom de l'expéditeur (la personne qui envoie l'email). "
        "Les signatures contiennent souvent ces NOMS D'EXPÉDITEURS à ignorer : "
        "'Mohamed BELKHEIRI', 'LAKHDAR TALEM', 'Ayyoub', 'Kamel TIAR', "
        "'Abdelhamid AMIRI', 'Houcem IRKI', 'Sairi Noureddine', 'Arslane AYAT', "
        "'FELLAHI MOHAMED LAMINE', 'Habib SEGHIER', 'KHALED IDIR', 'Hamza Terik', "
        "'Aboubakeur benhaouache', 'Marzouk Dermache', 'Lila ZENIBAA', 'Brahim LAMRANI', "
        "'Mohammed El Amine AMARI', 'Abderraouf', 'Sabaa ammar', 'Harabi mohamed'\n"
        "  - REGARDE attentivement : si le nom apparaît dans une signature "
        "(après '---', '________________________________', 'Envoyé depuis', 'Sent from', "
        "'Obtenir Outlook', 'Cdt', 'Cordialement', 'Salutations', 'Slts', "
        "'POS Representative', 'Pos Supervisor', 'Whls Bu', 'Contact Center Advisor'), "
        "ce N'EST PAS le pos_name.\n"
        "  - Les vrais pos_name apparaissent DANS le corps du message (souvent près "
        "de 'GSM', 'Raison Social', 'Nom'), pas tout à la fin après la formule de politesse.\n\n"

        "--- otp_number ---\n"
        "Numéro de téléphone Djezzy pour recevoir l'OTP (token). "
        "Retourne les CHIFFRES BRUTS sans espaces, tirets, +, parenthèses.\n"
        "Règles :\n"
        "  - Souvent après : 'OTP', 'N OTP', 'N° OTP', 'Nouveau N otp', "
        "'Nouveau numéro', 'Nouveau numéro OTP', 'numéro otp', 'numéro token', "
        "'Nouveau numéro token', 'Nouveau N', 'numéro pour la réception', "
        "'N réception OTP', 'N réception token', 'New num', 'N u p Otp', "
        "'Num OTP', 'Token', 'N TOKEN', 'N token', 'Numero token', 'Num sms token', "
        "'Nouveau N°', 'New msisdn otp', 'MSISDN', 'Contact OTP'\n"
        "  - Pour les emails de type 'Changement OTP' : retourne le NOUVEAU numéro, "
        "PAS l'ancien. Cherche les mots : 'Nouveau', 'New', 'vers', 'vers le numéro', "
        "'par le numéro', 'Nouveau N°', 'new msisdn'.\n"
        "  - Si tu vois 'Ancien : XXXXX' et 'Nouveau : YYYYY' ou "
        "'Ancien Otp : XXX' et 'Nouveau Otp : YYY', prends YYYYY.\n"
        "  - Exemples de vrais numéros OTP (retourne les chiffres uniquement) :\n"
        "      '055123456' → '055123456'\n"
        "      '+213551234567' → '+213551234567' (le code normalisera)\n"
        "      '7024842259' → '7024842259'\n"
        "      '775 80 25 14' → '775802514'\n"
        "      '6038-91-82-23' → '6038918223'\n"
        "      '671 62 36 51' → '671623651'\n"
        "      '700 10 42 35' → '700104235'\n"
        "  - NE JAMAIS extraire les numéros des SIGNATURES expéditeur :\n"
        "      '+213 5XX XX XX XX', '+213 6XX XX XX XX', '+213 7XX XX XX XX',\n"
        "      '+888 477 168 902', '+530 805 719 714', '+388 161 134 377',\n"
        "      '+809 481 717588', '+886 702 253019', '+523 928 228315',\n"
        "      '+126 459 51 90 96', '+746 363 2...', '+550930904792',\n"
        "      '+645 964 421 626', '+852 466 837 330', '+335 430 51 64 27',\n"
        "      '+517 442 226 824', '+245 199 438 722', '+103 355 470 538'\n"
        "  - NE JAMAIS extraire les numéros après 'Mobile:', 'M:', 'Tél:', 'Tel:', "
        "'Num telephone :', 'Num :' dans les signatures.\n"
        "  - NE confonds PAS le pos_code (8 chiffres) avec l'otp_number (9-10 chiffres).\n\n"

        "--- error_message ---\n"
        "Le message d'erreur TEXTE EXACT que le client a rencontré "
        "(dans sa langue d'origine).\n"
        "Règles :\n"
        "  - Souvent après : 'Message d erreur', 'erreur', 'message d erreur'\n"
        "  - Erreurs courantes (texte exact) :\n"
        "      'your account is locked'\n"
        "      'your account is locked please contact admin'\n"
        "      'Your account is locked Please contact admin'\n"
        "      'your account is locked please contact your admin'\n"
        "      'Account locked'\n"
        "      'account locked'\n"
        "      'Access was denied by the policy'\n"
        "      'Erreur 403'\n"
        "      '403 Accès refusé'\n"
        "      'compte locked'\n"
        "      'compte bloqué'\n"
        "  - Si client écrit en darija (ex. 'راني حابس', 'ما يقدرش يدخل', "
        "'compte مبلوك', 'mdp غالط'), traduis en français.\n"
        "  - Si client ne mentionne AUCUN problème, retourne null.\n"
    )

    # 3- Call LLM with retries 
    last_error = None 

    for attempt in range(1, MAX_RETRIES + 1):

        # Only the Gemini path is rate-limited; the local endpoint is not throttled.
        if not USE_LOCAL_LLM:
            _rate_limiter.acquire() 
        start = time.time()

        try: 
            # Local path: OpenAI chat-completions with JSON mode and a low
            # temperature for deterministic output.
            if USE_LOCAL_LLM:
                response = _client.chat.completions.create(
                    model=_model,
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                    max_tokens=500,
                )
                duration_ms = int((time.time() - start) * 1000)
                data = json.loads(response.choices[0].message.content)
                result = ExtractionResult(**data)
            # Gemini path: structured output enforced via response_schema (ExtractionResult).
            else:
                response = _client.models.generate_content(
                    model=_model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=ExtractionResult,
                    )
                )
                duration_ms = int((time.time() - start) * 1000)
                result: ExtractionResult = response.parsed

            # Gemini may return parsed=None (e.g. empty response): log a failure
            # and return {} rather than raising.
            if result is None:
                log_event(logger, {
                    "workflow_id": workflow_id,
                    "email_id": email_id,
                    "node": "extraction_llm",
                    "action": "extract fields",
                    "status": "failure",
                    "duration_ms": duration_ms,
                    "message": "LLM returned empty response",
                    "details": {
                        "fields_requested": fields_to_extract,
                        "fields_extracted": [],
                    },
                })
                return {}

            # 4 - post-process and convert to dict, keep only non-null values
            # Convert the Pydantic result back to a plain dict for post-processing.
            raw = result.model_dump()
            # Normalize the OTP to raw digits (drop country code / leading zeros) before returning.
            if raw.get("otp_number") is not None:
                raw["otp_number"] = _normalize_otp(raw["otp_number"])
            # Keep only requested, non-null fields — anything else could
            # overwrite existing validated state on reply handling.
            extracted = {
                k: v for k, v in raw.items()
                if v is not None and k in fields_to_extract
            }
    
            # 5. Log success 
            log_event(logger, {
                "workflow_id": workflow_id,
                "email_id": email_id,
                "node": "extraction_llm",
                "action": "extract fields",
                "status": "success",
                "duration_ms": duration_ms,
                "message": f"Extracted {len(extracted)} field(s) from email",
                "details": {
                    "fields_requested": fields_to_extract,
                    "fields_extracted": list(extracted.keys()),
                },
            })
            return extracted

        except Exception as exc:
            duration_ms = int((time.time() - start) * 1000)
            last_error = exc
            logger.warning(
                "LLM call failed (attempt %d/%d): %s",
                attempt, MAX_RETRIES, exc,
            )
            if attempt < MAX_RETRIES:
                wait = 2 ** (attempt - 1)  # 1s, 2s, 4s
                time.sleep(wait)

    # All retries exhausted 
    log_event(logger, {
        "workflow_id": workflow_id,
        "email_id": email_id,
        "node": "extraction_llm",
        "action": "extract fields",
        "status": "failure",
        "duration_ms": 0,
        "message": f"Failed after {MAX_RETRIES} retries: {last_error}",
        "details": {"fields_requested": fields_to_extract},
    })
    # Retry exhaustion: raise so the workflow node can escalate
    # (extraction failure escalates per the architecture).
    raise RuntimeError(f"Extraction failed after {MAX_RETRIES} retries: {last_error}")
  