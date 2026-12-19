"""OpenAI API route check, step by step. Nothing is sent unless a step is named explicitly.

    pyw -3 -E -s -B -m ai_lab.windows_credentials --register openai     (key entry, masked window)
    python -E -s -B -m ai_lab.openai_check status                       (offline: is a key registered?)
    python -E -s -B -m ai_lab.openai_check model gpt-6.1-terra          (GET /v1/models/<id>: not billed)
    python -E -s -B -m ai_lab.openai_check respond gpt-6.1-terra        (1 Responses call, tiny prompt: billed)

`respond` goes through ai_lab.personal_api.PersonalApi (the route the raters and later experiments use):
one free input-token count (/v1/responses/input_tokens) and one generation, under its own budget
(1 call, 0.05 USD, 120 s). Each step writes results/openai-check/<time>-<step>.json with the HTTP status,
the request body as sent (message text replaced by its hash), usage and API-equivalent cost. The key is
read from Windows Credential Manager only, never printed or written; every record is checked for it
before it is saved. Error bodies from the server are not kept (only status codes and fixed codes).
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import ssl
import sys

from . import personal_api as api
from .windows_credentials import CredentialError, CredentialMissing, WindowsCredentials

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "openai-check"
JST = timezone(timedelta(hours=9))
PROMPT = "接続確認です。「OK」とだけ答えてください。"
RESPOND_LIMITS = api.Limits(1, Decimal("0.05"), 120)
RESPOND_MAX_OUTPUT = 256


def now():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def save(step, record, key=None):
    text = json.dumps(record, ensure_ascii=False, indent=2)
    if key and key in text:
        raise CredentialError("credential_in_record")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{datetime.now(JST).strftime('%Y%m%dT%H%M%S')}-{step}.json"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return path


def status():
    try:
        WindowsCredentials().get("openai")
        return {"step": "status", "jst": now(), "openai_key": "registered"}
    except CredentialMissing:
        return {"step": "status", "jst": now(), "openai_key": "missing"}


def model(model_id):
    """Retrieve one model (a free metadata request): tells whether this key may use the model."""
    key = WindowsCredentials().get("openai")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = HTTPSConnection(api.HOSTS["openai"], timeout=30, context=context)
    record = {"step": "model", "jst": now(), "request": f"GET /v1/models/{model_id}"}
    try:
        conn.request("GET", f"/v1/models/{model_id}", headers={"Authorization": f"Bearer {key}"})
        with conn.getresponse() as response:
            record["http_status"] = response.status
            if response.status == 200:
                data = json.loads(response.read(64 * 1024))
                record["model"] = {k: data.get(k) for k in ("id", "object", "owned_by")}
            else:
                record["error"] = api._http_error(response.status)
    except (OSError, HTTPException, ValueError) as error:
        record["error"] = f"transport_or_response_error:{type(error).__name__}"
    finally:
        conn.close()
    record["available"] = record.get("http_status") == 200
    return record, key


def respond(model_id):
    """One minimal generation through PersonalApi; records what was sent and the measured usage."""
    sent = []
    original = api._http

    def recording(provider, key, path, payload, deadline, parser=None):
        body = {k: v for k, v in payload.items() if k not in ("input", "messages")}
        for k in ("input", "messages"):
            if k in payload:
                body[k] = [{"role": m["role"], "content_sha256": sha256(m["content"].encode()).hexdigest()}
                           for m in payload[k]]
        sent.append({"jst": now(), "path": path, "body": body})
        return original(provider, key, path, payload, deadline, parser)

    client = api.PersonalApi("openai", RESPOND_LIMITS)
    record = {"step": "respond", "jst": now(), "prompt": PROMPT, "max_output": RESPOND_MAX_OUTPUT,
              "limits": {"calls": RESPOND_LIMITS.calls, "usd": str(RESPOND_LIMITS.usd),
                         "seconds": RESPOND_LIMITS.seconds}}
    api._http = recording
    try:
        result, cost = client.complete(model_id, [{"role": "user", "content": PROMPT}], RESPOND_MAX_OUTPUT)
        text = "".join(c.get("text", "") for o in result.get("output", []) if o.get("type") == "message"
                       for c in o.get("content", []) if c.get("type") == "output_text")
        record.update({"ok": True, "model": result.get("model"), "status": result.get("status"),
                       "service_tier": result.get("service_tier"), "reasoning": result.get("reasoning"),
                       "usage": result.get("usage"), "usd": str(cost), "text": text})
    except (api.ApiError, CredentialError) as error:
        record.update({"ok": False, "error": str(error)})
    finally:
        api._http = original
    record["sent"] = sent
    return record


def main(argv):
    if argv == ["status"]:
        print(json.dumps(status(), ensure_ascii=False))
        return 0
    if len(argv) == 2 and argv[0] == "model":
        record, key = model(argv[1])
        print(save("model", record, key))
        print(json.dumps(record, ensure_ascii=False))
        return 0 if record["available"] else 1
    if len(argv) == 2 and argv[0] == "respond":
        if argv[1] not in api.RATES["openai"]:
            print("model_not_priced_for_provider")
            return 2
        record = respond(argv[1])
        key = WindowsCredentials().get("openai")
        print(save("respond", record, key))
        print(json.dumps({k: record.get(k) for k in ("ok", "model", "status", "usage", "usd", "text", "error")},
                         ensure_ascii=False))
        return 0 if record["ok"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
