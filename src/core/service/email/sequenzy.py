"""Zero-dependency HTTP client for the Sequenzy transactional email API."""

from __future__ import annotations

import base64
import html
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_SEQUENZY_API_URL = "https://api.sequenzy.com/api/v1/transactional/send"


def send_via_sequenzy(
    *,
    api_key: str,
    from_email: str,
    to: str | list[str],
    subject: str,
    body: str,
    body_type: str = "html",
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
    attachment_paths: list[str] | None = None,
    api_url: str | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Send a transactional email through the Sequenzy HTTP API."""
    endpoint = (api_url or "").strip() or DEFAULT_SEQUENZY_API_URL
    html_body = body if body_type == "html" else f"<pre>{html.escape(body)}</pre>"
    payload: dict[str, Any] = {
        "to": to,
        "from": from_email,
        "subject": subject,
        "body": html_body,
    }
    if cc:
        payload["cc"] = cc
    if bcc:
        payload["bcc"] = bcc
    if attachment_paths:
        attachments = []
        for raw_path in attachment_paths:
            path = Path(raw_path)
            attachments.append(
                {
                    "filename": path.name,
                    "content": base64.b64encode(path.read_bytes()).decode("ascii"),
                }
            )
        payload["attachments"] = attachments

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status if getattr(resp, "status", None) is not None else resp.getcode()
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_raw = exc.read().decode("utf-8", errors="replace")
        err_msg = err_raw
        try:
            parsed = json.loads(err_raw)
            if isinstance(parsed, dict) and parsed.get("error"):
                err_msg = str(parsed["error"])
        except ValueError:
            pass
        raise RuntimeError(f"Sequenzy API error ({exc.code}): {err_msg}") from None

    parsed_body: dict[str, Any] = {}
    if raw:
        try:
            decoded = json.loads(raw)
            if isinstance(decoded, dict):
                parsed_body = decoded
        except ValueError:
            pass

    if not (200 <= int(status) < 300) or parsed_body.get("success") is False:
        err = parsed_body.get("error") or "Request failed"
        raise RuntimeError(f"Sequenzy API error ({status}): {err}")

    return parsed_body
