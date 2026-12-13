"""
Tool definitions and dispatcher for the chat assistant's Gemini function calling.

TOOL_DEFINITIONS declares the JSON schema exposed to the LLM (French descriptions);
execute_tool() dispatches an invoked function to the corresponding SNOC query.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from google.genai import types as genai_types
from sqlalchemy.orm import Session

from workflow.chat.snoc_service import (
    get_account_by_pos_code,
    get_account_stats,
    get_escalations,
    get_kpis,
    get_operations_by_type,
    get_recent_operations,
)

# Gemini function-calling schema: every declared tool maps to one SNOC database query.
TOOL_DEFINITIONS = [
    genai_types.Tool(function_declarations=[
        genai_types.FunctionDeclaration(
            name="get_account_stats",
            description="Retourne les statistiques globales des comptes POS : total, actifs, verrouillés",
        ),
        genai_types.FunctionDeclaration(
            name="get_kpis",
            description="Retourne les KPIs du jour : emails traités, taux de succès IA, opérations, escalades en attente",
        ),
        genai_types.FunctionDeclaration(
            name="get_recent_operations",
            description="Retourne les opérations récentes (limité à 10)",
            parameters=genai_types.Schema(
                type=genai_types.Type.OBJECT,
                properties={
                    "limit": genai_types.Schema(type=genai_types.Type.INTEGER, description="Nombre d'opérations à retourner (max 20)"),
                },
            ),
        ),
        genai_types.FunctionDeclaration(
            name="get_operations_by_type",
            description="Retourne le nombre d'opérations regroupées par type",
        ),
        genai_types.FunctionDeclaration(
            name="get_account_by_pos_code",
            description="Recherche un compte POS par son code à 8 chiffres",
            parameters=genai_types.Schema(
                type=genai_types.Type.OBJECT,
                properties={
                    "pos_code": genai_types.Schema(type=genai_types.Type.STRING, description="Code POS à 8 chiffres"),
                },
                required=["pos_code"],
            ),
        ),
        genai_types.FunctionDeclaration(
            name="get_escalations",
            description="Retourne la liste des escalades en attente",
        ),
        genai_types.FunctionDeclaration(
            name="get_system_time",
            description="Retourne la date et l'heure actuelles du système",
        ),
    ]),
]


def execute_tool(name: str, args: dict, db: Session) -> dict:
    # Dispatch a function call requested by the model to the matching SNOC query.
    if name == "get_account_stats":
        return get_account_stats(db)
    elif name == "get_kpis":
        return get_kpis(db)
    elif name == "get_recent_operations":
        # Cap the requested limit at 20 to keep responses bounded.
        limit = min(args.get("limit", 10), 20)
        ops = get_recent_operations(db, limit)
        return [
            {
                "id": str(op.id),
                "type": op.operation_type,
                "status": op.status,
                "performed_by": op.performed_by,
                "created_at": op.created_at.isoformat() if op.created_at else None,
                "details": op.details,
            }
            for op in ops
        ]
    elif name == "get_operations_by_type":
        return get_operations_by_type(db)
    elif name == "get_account_by_pos_code":
        # Missing accounts produce an error payload instead of raising.
        account = get_account_by_pos_code(db, args["pos_code"])
        if not account:
            return {"error": f"Aucun compte trouvé avec le code {args['pos_code']}"}
        return {
            "pos_code": account.pos_code,
            "pos_name": account.pos_name,
            "region": account.region,
            "phone": account.phone,
            "email": account.email,
            "status": account.status,
            "created_at": account.created_at.isoformat() if account.created_at else None,
            "updated_at": account.updated_at.isoformat() if account.updated_at else None,
        }
    elif name == "get_escalations":
        es = get_escalations(db)
        # Deep-copy the result with non-serializable values (UUID, datetime) stringified.
        return json.loads(json.dumps(es, default=str))
    elif name == "get_system_time":
        return {"datetime": datetime.now(timezone.utc).isoformat()}
    # Unknown tool names produce an error payload rather than raising.
    return {"error": f"Outil inconnu : {name}"}
