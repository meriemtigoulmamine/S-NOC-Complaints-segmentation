"""Tools package — the integration boundary of the SNOC workflow.

Each module wraps exactly one external system:
- ad_service.py:      mock Active Directory (CSV whitelist + region lookup)
- snoc_service.py:    REST client for the SNOC business API (VPN, OTP,
                      password reset, account unlock, escalation)
- gmail_service.py:   SMTP sender for feedback emails
- extraction_llm.py:  LLM field extraction (Gemini or local
                      OpenAI-compatible endpoint)

Per the architecture, external calls are confined to these modules;
workflow nodes only import tools and never call external services directly.
"""

