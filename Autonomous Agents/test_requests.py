"""
test_requests.py
-----------------
Two test inputs required by the assignment:
  1. A standard, clear business request
  2. A complex/ambiguous request requiring the agent to make assumptions

Run the server first (uvicorn main:app --reload), then run this script.
"""

import json
import requests

BASE_URL = "http://127.0.0.1:8000"

STANDARD_REQUEST = (
    "Create a project plan for launching a new mobile app. "
    "We have 3 phases: design, development, and testing. Estimated base cost is $90,000."
)

AMBIGUOUS_REQUEST = (
    "Our relationship with Acme Corp has been rocky lately, there have been some delivery "
    "issues and they're not happy. We need to write something up to send to management "
    "and possibly to the client too."
)


def run_test(name: str, request_text: str):
    print(f"\n{'='*70}\nTEST: {name}\nREQUEST: {request_text}\n{'='*70}")
    resp = requests.post(f"{BASE_URL}/agent", json={"request": request_text})
    print(f"Status code: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        print(json.dumps(data, indent=2))
        print(f"\n>>> Document ready at: {BASE_URL}{data['document']['download_url']}")
    else:
        print(resp.text)


if __name__ == "__main__":
    run_test("Standard business request", STANDARD_REQUEST)
    run_test("Complex / ambiguous request", AMBIGUOUS_REQUEST)
