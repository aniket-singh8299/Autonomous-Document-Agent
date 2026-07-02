# Autonomous Document Agent

A FastAPI-based autonomous agent that takes a natural language business
request, plans its own steps, drafts content (calling tools when it
decides it needs to), self-checks its own draft, and produces a polished
Word document.

## Setup

```bash
pip install -r requirements.txt
export GROQ_API_KEY="your_key_here"     # get a free key at console.groq.com
uvicorn main:app --reload
```

Server runs at `http://127.0.0.1:8000`. Interactive API docs at
`http://127.0.0.1:8000/docs`.

## Usage

```bash
curl -X POST http://127.0.0.1:8000/agent \
  -H "Content-Type: application/json" \
  -d '{"request": "Create a project plan for launching a new mobile app. We have 3 phases: design, development, testing. Estimated base cost is $90,000."}'
```

Response includes the generated plan, any tool calls made, reflection
notes, and a `download_url` for the .docx file.

Or run both required test cases at once:
```bash
python test_requests.py
```

## Architecture

```
Request -> [1. PLAN] -> [2. EXECUTE + TOOL CALLING] -> [3. REFLECT] -> [4. BUILD DOCX] -> Response
```

**1. Plan (`agent.plan`)**
The LLM reads the raw request and decides, on its own: what type of
document fits, what tasks are needed to produce it, and what
assumptions it must make if the request is vague or incomplete. No
hardcoded if/else routing -- the model decides the document type and
task breakdown itself.

**2. Execute with Tool Calling (`agent.execute`)** -- *mandatory improvement*
The LLM drafts the document content. It has four tools available
(`get_current_date`, `lookup_client_data`, `calculate_budget`,
`estimate_timeline`) and decides for itself whether and when to call
them, based on what the request actually needs. This is real
function-calling via Groq's native tool-use API -- the model emits a
tool call, the Python code executes the actual function, the result
is fed back to the model, and the model continues (potentially calling
more tools) until it produces final JSON content.

Why tool calling: it's the clearest demonstration of autonomous
decision-making in the whole pipeline -- the model isn't just generating
text, it's choosing when external information is needed and acting on
that choice. It also maps directly to the "Tool orchestration" line in
the evaluation criteria.

**3. Reflect / self-check (`agent.reflect`)** -- *bonus improvement*
A third LLM call reviews the drafted content against the original
request, checking for missing sections, inconsistencies, or vague
placeholder content. If it finds something worth fixing, it returns a
revised version; otherwise it approves the draft as-is. This catches
mistakes before they reach the final document, the same way a human
editor would proofread before sending.

**4. Build (`doc_builder.build_document`)**
Converts the final structured content (title, sections, paragraphs,
bullets, tables) into an actual `.docx` file using `python-docx`.

**5. API layer (`main.py`)**
FastAPI with Pydantic-based request validation (length guardrails,
required fields) and clear error handling at each pipeline stage
(planning, execution, reflection, document generation each fail
independently with meaningful HTTP error codes rather than crashing
the whole request).

## Files

- `main.py` -- FastAPI app, `/agent` and `/download/{filename}` endpoints
- `agent.py` -- planning, tool-calling execution loop, reflection
- `tools.py` -- mock tool functions + their JSON schemas for the LLM
- `doc_builder.py` -- python-docx document rendering
- `test_requests.py` -- the two required test inputs (standard + ambiguous)

## Test Cases

1. **Standard**: "Create a project plan for launching a new mobile app...
   Estimated base cost is $90,000." -- clear request, agent should call
   `calculate_budget` and `estimate_timeline`.

2. **Ambiguous**: "Our relationship with Acme Corp has been rocky lately...
   We need to write something up..." -- no document type specified, no
   structure given. Agent must infer the document type (likely an
   internal report or client remediation memo), state its assumptions,
   and likely call `lookup_client_data` since a specific client is named.
