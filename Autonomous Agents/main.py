"""
main.py
-------
FastAPI app exposing POST /agent.

Flow per request:
  1. Validate the incoming request (Pydantic + basic guardrails)
  2. PLAN    -> agent.plan() generates its own task list
  3. EXECUTE -> agent.execute() drafts content, deciding on tool calls
  4. REFLECT -> agent.reflect() self-checks the draft, may revise it
  5. BUILD   -> doc_builder.build_document() renders the final .docx
  6. Return JSON: plan, tool calls made, reflection notes, and a download link
"""

import os
import uuid
import traceback

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator

import agent
from doc_builder import build_document

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "generated_docs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = FastAPI(
    title="Autonomous Document Agent",
    description="Takes a natural language request, plans its own steps, "
                 "optionally calls tools, self-checks its draft, and produces a .docx.",
    version="1.0.0",
)


class AgentRequest(BaseModel):
    request: str

    @field_validator("request")
    @classmethod
    def validate_request(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("Request is too short to act on meaningfully (minimum 5 characters).")
        if len(v) > 4000:
            raise ValueError("Request is too long (max 4000 characters).")
        return v


@app.post("/agent")
def run_agent(payload: AgentRequest):
    request_text = payload.request

    try:
        # --- Stage 1: Plan ---
        plan_result = agent.plan(request_text)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Planning stage failed: {e}")

    try:
        # --- Stage 2: Execute (tool calling happens inside here) ---
        draft_content, tool_call_log = agent.execute(request_text, plan_result)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Execution stage failed: {e}")

    try:
        # --- Stage 3: Reflect (self-check) ---
        reflection = agent.reflect(request_text, draft_content)
    except Exception as e:
        # Reflection failing shouldn't kill the whole request -- fall back to draft as-is
        reflection = {"approved": True, "notes": f"Reflection step errored ({e}); used original draft.", "revised_content": None}

    final_content = reflection.get("revised_content") or draft_content

    try:
        # --- Stage 4: Build the .docx ---
        filename = f"{uuid.uuid4().hex[:10]}.docx"
        output_path = os.path.join(OUTPUT_DIR, filename)
        build_document(final_content, output_path)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Document generation failed: {e}")

    return {
        "status": "success",
        "document_type": plan_result.get("document_type"),
        "plan": {
            "tasks": plan_result.get("tasks", []),
            "assumptions": plan_result.get("assumptions", []),
        },
        "tool_calls": tool_call_log,
        "reflection": {
            "approved": reflection.get("approved"),
            "notes": reflection.get("notes"),
            "revised": reflection.get("revised_content") is not None,
        },
        "document": {
            "title": final_content.get("title"),
            "filename": filename,
            "download_url": f"/download/{filename}",
        },
    }


@app.get("/download/{filename}")
def download_document(filename: str):
    # Basic path traversal guard
    safe_name = os.path.basename(filename)
    file_path = os.path.join(OUTPUT_DIR, safe_name)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(
        file_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=safe_name,
    )


@app.get("/")
def health_check():
    return {"status": "ok", "service": "Autonomous Document Agent"}
