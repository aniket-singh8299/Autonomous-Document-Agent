"""
agent.py
--------
The autonomous agent's brain. Three stages, each a real decision point
made by the LLM (not hardcoded branching logic):

  1. PLAN       -> LLM reads the raw request and produces its own task list
  2. EXECUTE    -> LLM drafts structured document content, deciding on its
                   own whether to call tools (lookup_client_data,
                   calculate_budget, estimate_timeline, get_current_date)
  3. REFLECT    -> LLM re-reads its own draft against the original request
                   and either approves it or revises it (self-check)

This is the "engineering improvement" pair: Tool Calling (primary,
mandatory requirement) + Reflection/self-check (secondary, bonus).
"""

import os
import json
from groq import Groq
from tools import AVAILABLE_FUNCTIONS, TOOL_SCHEMAS

MODEL = "llama-3.3-70b-versatile"

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


# ---------------------------------------------------------------------------
# Stage 1: PLAN
# ---------------------------------------------------------------------------

PLAN_SYSTEM_PROMPT = """You are an autonomous AI agent that turns natural language \
business requests into a structured plan for producing a Word document.

Given a user's request, decide:
1. What TYPE of business document best fits (proposal, meeting minutes, project \
plan, business report, technical design, SOP, product specification, etc.)
2. A short ordered list of TASKS you will perform to produce it.
3. Any ASSUMPTIONS you need to make because the request is vague, ambiguous, \
incomplete, or has conflicting requirements. If the request is already clear, \
return an empty assumptions list.

Respond ONLY with valid JSON, no markdown fences, no preamble, in this exact shape:
{
  "document_type": "string",
  "tasks": ["task 1", "task 2", "..."],
  "assumptions": ["assumption 1", "..."]
}
"""


def plan(request: str) -> dict:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {"role": "user", "content": request},
        ],
        temperature=0.3,
    )
    raw = response.choices[0].message.content.strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(raw)


# ---------------------------------------------------------------------------
# Stage 2: EXECUTE (with tool calling)
# ---------------------------------------------------------------------------

EXECUTE_SYSTEM_PROMPT = """You are an autonomous AI agent drafting the content for a \
business document. You have access to tools (get_current_date, lookup_client_data, \
calculate_budget, estimate_timeline). Decide for YOURSELF whether any tool would \
improve the accuracy or realism of the document -- call a tool only when it is \
genuinely useful for the content (e.g. call lookup_client_data only if the request \
names or clearly implies a specific client; call calculate_budget or \
estimate_timeline only if the document would reasonably include costs or a schedule).

Once you have all the information you need (from tools and/or your own reasoning), \
produce the FINAL document content as JSON in this exact shape, and respond with \
ONLY that JSON, no markdown fences, no preamble:

{
  "title": "string",
  "subtitle": "string or null",
  "meta": {"Date": "string", "Prepared For": "string or null"},
  "sections": [
    {
      "heading": "string",
      "paragraphs": ["string", "..."],
      "bullets": ["string", "..."] or [],
      "table": {"headers": ["..."], "rows": [["..."]]} or null
    }
  ]
}

Write real, specific, professional content -- not placeholders. Use any tool \
results you gathered to make numbers and dates concrete and realistic.
"""


def execute(request: str, plan_result: dict) -> tuple[dict, list]:
    """
    Runs the tool-calling execution loop. Returns (final_content_dict, tool_call_log).
    tool_call_log is a list of {"tool": name, "arguments": {...}, "result": ...}
    used for transparency in the API response and for the demo video.
    """
    tool_call_log = []

    task_summary = "\n".join(f"- {t}" for t in plan_result.get("tasks", []))
    user_content = (
        f"Original request: {request}\n\n"
        f"Document type decided: {plan_result.get('document_type')}\n\n"
        f"Planned tasks:\n{task_summary}\n\n"
        f"Assumptions made: {plan_result.get('assumptions') or 'none'}\n\n"
        f"Now draft the full document content. Use tools if they would help."
    )

    messages = [
        {"role": "system", "content": EXECUTE_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    # Tool-calling loop: keep going while the model wants to call tools,
    # capped to avoid infinite loops on a misbehaving response.
    for _ in range(5):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.4,
        )
        msg = response.choices[0].message

        if msg.tool_calls:
            # The LLM decided, on its own, that it needs one or more tools.
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in msg.tool_calls
                ],
            })
            for tc in msg.tool_calls:
                fn_name = tc.function.name
                try:
                    fn_args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    fn_args = {}

                fn = AVAILABLE_FUNCTIONS.get(fn_name)
                if fn is None:
                    result = json.dumps({"error": f"unknown tool {fn_name}"})
                else:
                    try:
                        result = fn(**fn_args)
                    except Exception as e:
                        result = json.dumps({"error": str(e)})

                tool_call_log.append({"tool": fn_name, "arguments": fn_args, "result": json.loads(result) if _is_json(result) else result})

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })
            continue  # let the model see tool results and decide next step

        # No more tool calls -> this is the final content
        raw = (msg.content or "").strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            content = json.loads(raw)
        except json.JSONDecodeError:
            content = {
                "title": plan_result.get("document_type", "Document").title(),
                "subtitle": None,
                "meta": {},
                "sections": [{"heading": "Content", "paragraphs": [raw], "bullets": [], "table": None}],
            }
        return content, tool_call_log

    # Fallback if loop cap hit
    return {
        "title": plan_result.get("document_type", "Document").title(),
        "subtitle": None,
        "meta": {},
        "sections": [{"heading": "Content", "paragraphs": ["Content generation incomplete."], "bullets": [], "table": None}],
    }, tool_call_log


def _is_json(s: str) -> bool:
    try:
        json.loads(s)
        return True
    except (json.JSONDecodeError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Stage 3: REFLECT (self-check)
# ---------------------------------------------------------------------------

REFLECT_SYSTEM_PROMPT = """You are reviewing a drafted business document against the \
original request that prompted it. Check for:
- Missing sections the request implied were needed
- Content that contradicts or ignores stated requirements
- Vague placeholder content that should be more specific
- Internal inconsistencies (e.g. dates, numbers that don't add up)

Respond ONLY with valid JSON, no markdown fences, no preamble, in this exact shape:
{
  "approved": true or false,
  "notes": "short explanation of what you checked and found",
  "revised_content": null OR the full corrected content object in the same shape \
as the input if you found something worth fixing (same shape: title, subtitle, \
meta, sections[])
}

If the draft is solid, set approved=true, notes explaining why, revised_content=null.
Only produce revised_content if you found a genuine, fixable issue.
"""


def reflect(request: str, draft_content: dict) -> dict:
    user_content = (
        f"Original request: {request}\n\n"
        f"Drafted document content (JSON):\n{json.dumps(draft_content, indent=2)}\n\n"
        f"Review this draft against the original request."
    )
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": REFLECT_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        temperature=0.2,
    )
    raw = response.choices[0].message.content.strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"approved": True, "notes": "Reflection step failed to parse; proceeding with original draft.", "revised_content": None}
