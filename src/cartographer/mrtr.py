import base64
import hashlib
import hmac
import json
import os
import secrets
import time

SECRET_VARIABLE = "CARTOGRAPHER_STATE_SECRET"
TTL_SECONDS = 300
SIGNATURE_BYTES = 32

PROCESS_SECRET = secrets.token_bytes(32)


class StateError(Exception):
    pass


def secret() -> bytes:
    shared = os.environ.get(SECRET_VARIABLE)
    return shared.encode() if shared else PROCESS_SECRET


def request_digest(method: str, arguments: dict[str, object]) -> str:
    canonical = json.dumps([method, arguments], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def seal(payload: dict[str, object], *, request: str, now: float | None = None) -> str:
    issued = time.time() if now is None else now
    body = json.dumps(
        {"payload": payload, "request": request, "expires": issued + TTL_SECONDS},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    signature = hmac.new(secret(), body, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(signature + body).decode()


def unseal(state: str, *, request: str, now: float | None = None) -> dict[str, object]:
    if not state:
        raise StateError(
            "this call answered the question without echoing request_state, so the "
            "answer cannot be trusted; call again with an empty request_state to start over"
        )
    try:
        raw = base64.urlsafe_b64decode(state)
    except ValueError:
        raise StateError("request state is not decodable and was rejected") from None
    signature, body = raw[:SIGNATURE_BYTES], raw[SIGNATURE_BYTES:]
    expected = hmac.new(secret(), body, hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise StateError("request state failed its signature check and was rejected")
    envelope = json.loads(body)
    if envelope["request"] != request:
        raise StateError(
            "request state was issued for a different request; call again with an "
            "empty request_state to start over"
        )
    if (time.time() if now is None else now) > envelope["expires"]:
        raise StateError("request state expired; call again with an empty request_state")
    payload: dict[str, object] = envelope["payload"]
    return payload


def input_required(question: str, options: list[str], state: str) -> str:
    listed = "\n".join(f"  {option}" for option in options)
    return (
        f"input required: {question}\n\n{listed}\n\n"
        f"Ask the person which one, then call this tool again with the same arguments, "
        f"commit set to their answer, and request_state set to exactly this string:\n"
        f"{state}"
    )
