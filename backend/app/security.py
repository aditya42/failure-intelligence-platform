"""API-key role enforcement and best-effort evidence minimization."""
import hmac
import re
from urllib.parse import urlsplit, urlunsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.config import settings

SECRET_KEY = re.compile(r"password|passwd|secret|token|authorization|cookie|api.?key|credential", re.I)
BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+")
SECRET_TEXT = re.compile(r'(?i)((?:password|passwd|secret|token|api[_-]?key|authorization|cookie)["\']?\s*[:=]\s*)(?:"[^"]*"|\'[^\']*\'|[^\s,;]+)')
URL = re.compile(r'https?://[^\s<>"\']+')
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def safe_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return "[redacted-url]"
        return urlunsplit((parsed.scheme, parsed.hostname, parsed.path, "", ""))
    except ValueError:
        return "[redacted-url]"


def redact_text(value: str) -> str:
    value = URL.sub(lambda match: safe_url(match.group(0)), value[:12000])
    value = BEARER.sub(lambda match: match.group(1) + "[REDACTED]", value)
    value = SECRET_TEXT.sub(lambda match: match.group(1) + "[REDACTED]", value)
    return EMAIL.sub("[REDACTED-EMAIL]", value)


def redact_evidence(value, depth: int = 0):
    if depth > 8:
        return None
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, list):
        return [redact_evidence(item, depth + 1) for item in value[:200]]
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if SECRET_KEY.search(key) else redact_evidence(item, depth + 1))
            for key, item in list(value.items())[:100] if isinstance(key, str)
        }
    return value


def roles():
    return {"admin": settings.admin_api_key, "analyst": settings.analyst_api_key,
            "ingest": settings.ingest_api_key, "viewer": settings.viewer_api_key}


def validate_security_config():
    if settings.auth_required:
        values = list(roles().values())
        if any(len(key) < 24 for key in values) or len(set(values)) != len(values):
            raise RuntimeError("AUTH_REQUIRED requires four distinct API keys of at least 24 characters")


def permitted(role: str, method: str, path: str) -> bool:
    if role == "admin":
        return True
    if role == "ingest":
        return method == "POST" and path in {"/api/v1/failure-jobs", "/api/v1/failures", "/api/v1/executions"}
    if role == "viewer":
        return method == "GET" and (path.startswith("/api/v1/") or path == "/metrics")
    if role == "analyst":
        return method == "GET" or (method == "POST" and path.startswith("/api/v1/failures/") and path.rsplit("/", 1)[-1] in {"reanalyze", "feedback", "enrich"})
    return False


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path.rstrip("/") or "/"
        if request.method == "OPTIONS" or path in {"/health", "/ready"}:
            return await call_next(request)
        if not settings.auth_required:
            request.state.role = "development"
            return await call_next(request)
        supplied = request.headers.get("X-API-Key", "")
        role = next((role for role, key in roles().items() if key and hmac.compare_digest(supplied.encode(), key.encode())), None)
        if role is None:
            return JSONResponse({"detail": "Valid X-API-Key required"}, status_code=401)
        if not permitted(role, request.method, path):
            return JSONResponse({"detail": "Role not permitted"}, status_code=403)
        request.state.role = role
        return await call_next(request)
