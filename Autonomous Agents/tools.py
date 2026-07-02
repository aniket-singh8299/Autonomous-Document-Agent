"""
tools.py
--------
Mock "real-world" functions the agent can choose to call while drafting
a document. These simulate the kind of external systems a production
agent would hit (CRM, finance system, calendar) but return realistic
mock data so the assignment can run with zero external dependencies.

Each function has a corresponding JSON-schema definition in TOOL_SCHEMAS,
which is what gets sent to Groq so the LLM can decide on its own whether
and when to call them (native tool/function calling).
"""

import json
from datetime import datetime, timedelta


def get_current_date() -> str:
    """Returns today's date. Useful for timestamps, deadlines, meeting dates."""
    return datetime.now().strftime("%B %d, %Y")


def lookup_client_data(client_name: str) -> str:
    """
    Mock CRM lookup. In a real system this would hit a database or CRM API
    (e.g. Salesforce, HubSpot). Returns mock account details for any client
    name so the demo works without a real backend.
    """
    mock_db = {
        "default": {
            "account_status": "Active",
            "relationship_length": "2 years",
            "last_contact": "3 weeks ago",
            "satisfaction_score": "6.5/10",
            "open_issues": ["Delayed delivery on Q2 order", "Billing discrepancy on invoice #4521"],
            "account_value": "$148,000/year",
        }
    }
    data = mock_db.get(client_name.lower().strip(), mock_db["default"])
    data["client_name"] = client_name
    return json.dumps(data)


def calculate_budget(base_cost: float, num_phases: int, contingency_percent: float = 15.0) -> str:
    """
    Calculates a simple project budget breakdown given a base cost,
    number of phases, and a contingency percentage. Returns mock-but-
    realistic numbers used to populate budget tables in documents.
    """
    per_phase = base_cost / max(num_phases, 1)
    contingency = base_cost * (contingency_percent / 100)
    total = base_cost + contingency
    return json.dumps({
        "base_cost": round(base_cost, 2),
        "num_phases": num_phases,
        "cost_per_phase": round(per_phase, 2),
        "contingency_percent": contingency_percent,
        "contingency_amount": round(contingency, 2),
        "total_estimated_cost": round(total, 2),
    })


def estimate_timeline(num_phases: int, weeks_per_phase: int = 3) -> str:
    """
    Estimates a project timeline given a number of phases, returning
    start/end dates for each phase starting from today. Useful for
    project plans and proposals that need a schedule.
    """
    today = datetime.now()
    phases = []
    current = today
    for i in range(1, num_phases + 1):
        start = current
        end = start + timedelta(weeks=weeks_per_phase)
        phases.append({
            "phase": i,
            "start_date": start.strftime("%b %d, %Y"),
            "end_date": end.strftime("%b %d, %Y"),
        })
        current = end
    return json.dumps({"phases": phases, "total_weeks": num_phases * weeks_per_phase})


# Python functions the agent can actually invoke, keyed by name
AVAILABLE_FUNCTIONS = {
    "get_current_date": get_current_date,
    "lookup_client_data": lookup_client_data,
    "calculate_budget": calculate_budget,
    "estimate_timeline": estimate_timeline,
}

# JSON schemas describing the tools to the LLM (Groq/OpenAI function-calling format)
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_date",
            "description": "Get today's date. Use when a document needs a date, deadline, or timestamp.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_client_data",
            "description": "Look up account/relationship data for a named client from the CRM. "
                            "Use when the request mentions a specific client or customer relationship "
                            "and the document would benefit from real account context (status, issues, value).",
            "parameters": {
                "type": "object",
                "properties": {
                    "client_name": {"type": "string", "description": "Name of the client or company"}
                },
                "required": ["client_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_budget",
            "description": "Calculate a project budget breakdown including contingency. "
                            "Use when the document needs cost figures (proposals, project plans, business reports).",
            "parameters": {
                "type": "object",
                "properties": {
                    "base_cost": {"type": "number", "description": "Estimated base cost in USD"},
                    "num_phases": {"type": "integer", "description": "Number of project phases"},
                    "contingency_percent": {"type": "number", "description": "Contingency percent, default 15"},
                },
                "required": ["base_cost", "num_phases"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_timeline",
            "description": "Estimate a project schedule with phase start/end dates starting from today. "
                            "Use when the document needs a timeline or schedule (project plans, proposals).",
            "parameters": {
                "type": "object",
                "properties": {
                    "num_phases": {"type": "integer", "description": "Number of project phases"},
                    "weeks_per_phase": {"type": "integer", "description": "Weeks per phase, default 3"},
                },
                "required": ["num_phases"],
            },
        },
    },
]
