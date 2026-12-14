"""Pure static extraction of inter-service data exchanges & exposed APIs.

Reads only static source/config strings (never executes target code, never calls LLMs).
Emits ONLY verified interactions with real source code evidence — no speculative fallbacks.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from smartregression.contracts.architecture_system import (
    ServiceInteraction,
    SystemComponent,
    SystemRelationship,
)
from smartregression.contracts.explorer import GraphEvidence

_CODE_EXTS = frozenset(
    {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py", ".java", ".kt", ".go", ".cs"}
)
_CONFIG_EXTS = frozenset({".conf", ".nginx", ".yml", ".yaml", ".properties", ".toml", ".sql"})
_TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|specs?|fixtures?|mocks?)/"
    r"|(?:\.test\.|\.spec\.|^test_[^/]+\.py$|/test_[^/]+\.py$)",
    re.I,
)
_GENERIC_WRAPPER_DIRS = frozenset(
    {"src", "services", "microservices", "apps", "packages", "modules", "backend", "frontend"}
)
_NOISE_FIELDS = frozenset(
    {
        "data",
        "json",
        "text",
        "ok",
        "status",
        "statusCode",
        "status_code",
        "headers",
        "length",
        "map",
        "filter",
        "forEach",
        "find",
        "reduce",
        "some",
        "every",
        "includes",
        "push",
        "slice",
        "join",
        "split",
        "trim",
        "toString",
        "valueOf",
        "get",
        "set",
        "keys",
        "values",
        "then",
        "catch",
        "finally",
        "raise_for_status",
        "body",
        "params",
        "query",
        "method",
        "url",
        "timeout",
        "signal",
        "error",
        "message",
        "detail",
        "res",
        "response",
        "resp",
        "req",
        "request",
        "err",
        "console",
        "log",
        "warn",
        "info",
        "debug",
        "append",
        "pop",
        "update",
        "copy",
        "lower",
        "upper",
        "strip",
        "true",
        "false",
        "null",
        "undefined",
        "none",
        "isArray",
        "stringify",
        "parse",
        "from",
        "toLowerCase",
        "toUpperCase",
        "replace",
        "startsWith",
        "endsWith",
        "searchParams",
        "IsSuccessStatusCode",
        "Content",
        "ReadAsStringAsync",
        "ReadFromJsonAsync",
    }
)
_SQL_IGNORE_TABLES = frozenset(
    {
        "select",
        "where",
        "values",
        "set",
        "from",
        "into",
        "table",
        "if",
        "not",
        "exists",
        "public",
        "dual",
        "information_schema",
        "pg_catalog",
        "temp",
        "current_timestamp",
        "current_date",
        "current_time",
        "now",
        "null",
        "default",
        "cascade",
        "restrict",
        "index",
        "primary",
        "foreign",
        "constraint",
        "node",
        "amqplib",
        "mysql2",
        "pg",
        "express",
        "dotenv",
        "crypto",
        "fs",
        "path",
        "url",
        "http",
        "https",
        "redis",
        "ioredis",
        "axios",
        "httpx",
        "requests",
        "fastapi",
        "sqlalchemy",
        "pydantic",
        "mongoose",
        "sequelize",
        "prisma",
    }
)
_IMPORT_LINE_RE = re.compile(r"^\s*(?:import|export|from)\b", re.I)
_SQL_CONTEXT_RE = re.compile(
    r"\b(?:SELECT|INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET|"
    r"CREATE\s+TABLE|ALTER\s+TABLE|DROP\s+TABLE|INNER\s+JOIN|LEFT\s+JOIN|RIGHT\s+JOIN)\b",
    re.I,
)
_SQL_TABLE_CLAUSE_RE = re.compile(
    r"(?:\b(?:FROM|JOIN|INTO|UPDATE|CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?|"
    r"ALTER\s+TABLE)\s+[`\"']?(?:public\.)?([a-zA-Z_][a-zA-Z0-9_]{1,48})[`\"']?)",
    re.I,
)
_ORM_TABLE_RE = re.compile(
    r"(?:__tablename__\s*=\s*[\"']([a-zA-Z_][a-zA-Z0-9_]{1,48})[\"']"
    r"|mongoose\.model\s*\(\s*[\"']([a-zA-Z_][a-zA-Z0-9_]{1,48})[\"']"
    r"|sequelize\.define\s*\(\s*[\"']([a-zA-Z_][a-zA-Z0-9_]{1,48})[\"']"
    r"|@Table\s*\(\s*(?:name\s*=\s*)?[\"']([a-zA-Z_][a-zA-Z0-9_]{1,48})[\"']"
    r"|ToTable\s*\(\s*[\"']([a-zA-Z_][a-zA-Z0-9_]{1,48})[\"']"
    r"|prisma\.([a-zA-Z_][a-zA-Z0-9_]{1,40})\."
    r"(?:findMany|findUnique|findFirst|create|update|delete|upsert))",
    re.I,
)
_REDIS_OPS_RE = re.compile(
    r"\b(?:redis|cache|redisClient|redis_client|client|r)\s*\.\s*"
    r"(get|set|setex|setEx|psetex|del|delete|hget|hset|hgetall|hGetAll|"
    r"hdel|expire|incr|decr|mget|mset|lpush|rpush|sadd|smembers)\s*\(",
    re.I,
)
_REDIS_KEY_PREFIX_RE = re.compile(r"""[`"']([a-zA-Z][a-zA-Z0-9_-]{1,30}):""")
_MQ_PUB_RE = re.compile(
    r"(?:\b(?:sendToQueue|publish|basic_publish|send_message|emit|produce)\s*\([^)\n]{0,220})"
    r"|\bproducer\.send\s*\([^)\n]{0,220}",
    re.I,
)
_MQ_SUB_RE = re.compile(
    r"(?:\b(?:consume|basic_consume|subscribe|on_message|assertQueue|"
    r"queue_declare|bindQueue|queue_bind)\s*\([^)\n]{0,220})"
    r"|@(?:KafkaListener|RabbitListener|EventPattern|MessagePattern)\s*\([^)\n]{0,220}",
    re.I,
)
_EVENT_NAME_RE = re.compile(r"""["'`]([a-zA-Z][a-zA-Z0-9_.:-]{2,64})["'`]""")
_STRING_CONST_RE = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var|final\s+String|private\s+const\s+string|"
    r"public\s+const\s+string)?\s*([A-Z][A-Z0-9_]{2,64})\s*=\s*[\"']([^\"'\n]{2,120})[\"']"
)
_EXPRESS_ROUTE_RE = re.compile(
    r"\b(?:app|router)\.(get|post|put|patch|delete)\s*\(\s*[\"'`]([^\"'`\n]{1,120})[\"'`]",
    re.I,
)
_PY_ROUTE_RE = re.compile(
    r"@\s*(?:app|router|bp|blueprint)\.(get|post|put|patch|delete)\s*\(\s*[\"']([^\"'\n]{1,120})[\"']",
    re.I,
)
_SPRING_ROUTE_RE = re.compile(
    r"@(Get|Post|Put|Patch|Delete)Mapping\s*\(\s*(?:(?:value|path)\s*=\s*)?[\"']([^\"'\n]{1,120})[\"']",
)
_CSHARP_ROUTE_RE = re.compile(
    r"\[Http(Get|Post|Put|Patch|Delete)(?:\s*\(\s*\"([^\"\n]{0,120})\"\s*\))?\]",
)
_ENCLOSING_FN_RE = re.compile(
    r"(?:^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]{1,60})\s*\("
    r"|^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]{1,60})\s*=\s*"
    r"(?:async\s+)?(?:\([^)]*\)|[A-Za-z_][A-Za-z0-9_]*)\s*=>"
    r"|^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]{1,60})\s*\("
    r"|^\s*(?:public|private|internal|protected)\s+(?:static\s+)?(?:async\s+)?"
    r"[A-Za-z0-9_<>,?\[\]\s]+\s+([A-Za-z_][A-Za-z0-9_]{1,60})\s*\()",
)
_HTTP_CALL_LINE_RE = re.compile(
    r"\b(?:fetch|axios(?:\.(?:get|post|put|patch|delete|request))?|"
    r"httpx(?:\.(?:get|post|put|patch|delete|request))?|"
    r"requests\.(?:get|post|put|patch|delete|request)|"
    r"[A-Za-z_][A-Za-z0-9_]*(?:Client|Api|Service|Http|Session)\."
    r"(?:get|post|put|patch|delete|request|GetAsync|PostAsync|PutAsync|"
    r"DeleteAsync|PatchAsync|PostAsJsonAsync|GetFromJsonAsync|SendAsync))\s*\(",
    re.I,
)
_EXTERNAL_DOMAINS: dict[str, tuple[str, ...]] = {
    "stripe": ("api.stripe.com", "stripe"),
    "paypal": ("paypal.com", "paypal"),
    "payos": ("api-merchant.payos.vn", "payos"),
    "vnpay": ("vnpayment.vn", "vnpay"),
    "momo": ("momo.vn", "momo"),
    "sendgrid": ("api.sendgrid.com", "sendgrid", "sgmail"),
    "mailgun": ("api.mailgun.net", "mailgun"),
    "twilio": ("api.twilio.com", "twilio"),
    "github": ("api.github.com", "github.com/login/oauth"),
    "google": ("oauth2.googleapis.com", "accounts.google.com"),
    "nvidia": ("integrate.api.nvidia.com", "nvidia"),
    "openai": ("api.openai.com", "openai"),
    "smtp": ("nodemailer", "smtplib", "smtp"),
}


def _normalize_endpoint_path(raw: str) -> str:
    path = (raw or "").strip()
    if not path:
        return ""
    path = re.sub(r"^https?://[^/]+", "", path, flags=re.I)
    path = re.sub(r"^\$?\{[A-Za-z0-9_.()/'\"\\ -]+\}", "", path)
    path = path.split("?", 1)[0].strip()
    path = re.sub(
        r"\$\{\s*(?:encodeURIComponent\s*\(\s*)?(?:[A-Za-z0-9_]+\.)*([A-Za-z_][A-Za-z0-9_]*)\s*\)?\s*\}",
        r":\1",
        path,
    )
    path = re.sub(
        r"\{\s*(?:[A-Za-z0-9_]+\.)*([A-Za-z_][A-Za-z0-9_]*)\s*\}",
        r":\1",
        path,
    )
    if not path.startswith("/"):
        return ""
    path = re.sub(r"/{2,}", "/", path)
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return path[:120]


def _route_signature(path: str) -> tuple[str, ...]:
    parts = [p for p in _normalize_endpoint_path(path).split("/") if p]
    if parts and parts[0].casefold() == "api":
        parts = parts[1:]
    if parts and re.fullmatch(r"v\d+", parts[0].casefold()):
        parts = parts[1:]
    return tuple("*" if p.startswith(":") else p.casefold() for p in parts)


def _route_matches(call_path: str, route_path: str) -> bool:
    c_sig = _route_signature(call_path)
    r_sig = _route_signature(route_path)
    if not c_sig or not r_sig:
        return False
    if len(c_sig) == len(r_sig):
        return all(a == b or a == "*" or b == "*" for a, b in zip(c_sig, r_sig, strict=False))
    # Handle gateway prefix stripped on service router (e.g. /users/internal/... vs /internal/...)
    if len(c_sig) == len(r_sig) + 1:
        return all(a == b or a == "*" or b == "*" for a, b in zip(c_sig[1:], r_sig, strict=False))
    return False


def _filter_fields(raw_fields: list[str], limit: int = 8) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_fields:
        name = item.strip()
        if not name or len(name) > 40:
            continue
        if name in _NOISE_FIELDS or name.casefold() in _NOISE_FIELDS:
            continue
        if name.startswith("_") or (name.isupper() and len(name) > 4):
            continue
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            out.append(name)
        if len(out) >= limit:
            break
    return out


def _extract_object_keys(snippet: str) -> list[str]:
    keys: list[str] = []
    for m in re.finditer(r"""["']([A-Za-z_][A-Za-z0-9_]{1,36})["']\s*:""", snippet):
        keys.append(m.group(1))
    for m in re.finditer(r"(?:^|[{,\s])([A-Za-z_][A-Za-z0-9_]{1,36})\s*(?=[,}:])", snippet):
        keys.append(m.group(1))
    return _filter_fields(keys, limit=8)


def _extract_response_keys_near_route(lines: list[str], line_idx: int) -> list[str]:
    route_lines = [lines[line_idx]]
    for raw in lines[line_idx + 1 : min(len(lines), line_idx + 28)]:
        if (
            _EXPRESS_ROUTE_RE.search(raw)
            or _PY_ROUTE_RE.search(raw)
            or _SPRING_ROUTE_RE.search(raw)
            or _CSHARP_ROUTE_RE.search(raw)
        ):
            break
        route_lines.append(raw)
    window = "\n".join(route_lines)
    keys: list[str] = []
    for m in re.finditer(r"res(?:\.status\(\d+\))?\.json\s*\(\s*(\{[\s\S]{0,260}?\})\s*\)", window):
        keys.extend(_extract_object_keys(m.group(1)))
    for m in re.finditer(r"\breturn\s+(\{[\s\S]{0,260}?\})", window):
        keys.extend(_extract_object_keys(m.group(1)))
    return _filter_fields(keys, limit=6)


def _extract_exposed_endpoints(
    files: list[tuple[str, str]],
) -> tuple[list[str], dict[tuple[str, str], list[str]]]:
    display: list[str] = []
    seen_display: set[str] = set()
    route_fields: dict[tuple[str, str], list[str]] = {}
    for path, content in files:
        if _TEST_PATH_RE.search(path):
            continue
        ext = PurePosixPath(path).suffix.casefold()
        if ext not in _CODE_EXTS:
            continue
        lines = content.splitlines()
        ctrl_prefix = ""
        m_ctrl = re.search(r'\[Route\s*\(\s*"([^"\n]+)"\s*\)\]', content)
        if m_ctrl:
            ctrl_prefix = "/" + m_ctrl.group(1).strip("/")
        for idx, line in enumerate(lines):
            method = ""
            route = ""
            m_js = _EXPRESS_ROUTE_RE.search(line)
            if m_js:
                method, route = m_js.group(1).upper(), _normalize_endpoint_path(m_js.group(2))
            else:
                m_py = _PY_ROUTE_RE.search(line)
                if m_py:
                    method, route = m_py.group(1).upper(), _normalize_endpoint_path(m_py.group(2))
                else:
                    m_sp = _SPRING_ROUTE_RE.search(line)
                    if m_sp:
                        method = m_sp.group(1).upper()
                        route = _normalize_endpoint_path(m_sp.group(2))
                    else:
                        m_cs = _CSHARP_ROUTE_RE.search(line)
                        if m_cs:
                            method = m_cs.group(1).upper()
                            sub = (m_cs.group(2) or "").strip("/")
                            raw_r = f"{ctrl_prefix}/{sub}" if sub else (ctrl_prefix or "/")
                            route = _normalize_endpoint_path(raw_r)
            if not method or not route or route in {"/health", "/healthz", "/ready", "/metrics"}:
                continue
            resp_keys = _extract_response_keys_near_route(lines, idx)
            route_fields.setdefault((method, route), [])
            if resp_keys:
                route_fields[(method, route)] = _filter_fields(
                    [*route_fields[(method, route)], *resp_keys], limit=6
                )
            key = f"{method} {route}"
            if key not in seen_display:
                seen_display.add(key)
                display.append(key[:140])
            if len(display) >= 20:
                break
        if len(display) >= 20:
            break
    return display, route_fields


def _build_service_file_map(
    clean: dict[str, str],
    components: dict[str, SystemComponent],
    proofs: dict[str, GraphEvidence],
) -> dict[str, list[tuple[str, str]]]:
    prefixes: list[tuple[str, str]] = []
    seen_prefix: set[str] = set()
    app_comps = {
        cid: c
        for cid, c in components.items()
        if c.environment == "application"
        and c.technology not in {"Logical module", "Logical service", "Documentation", "Terraform"}
    }

    for cid, comp in app_comps.items():
        if comp.category in {"database", "messaging", "external"}:
            continue
        candidate_prefixes: list[str] = []
        for eid in comp.evidence_ids:
            ev = proofs.get(eid)
            if not ev or "/" not in ev.path:
                continue
            parts = ev.path.split("/")
            if len(parts) >= 3 and parts[0].casefold() in _GENERIC_WRAPPER_DIRS:
                candidate_prefixes.append(f"{parts[0]}/{parts[1]}/")
            elif len(parts) >= 2 and parts[0].casefold() not in _GENERIC_WRAPPER_DIRS:
                candidate_prefixes.append(f"{parts[0]}/")
        label_slug = re.sub(r"[^a-z0-9]+", "-", comp.label.casefold()).strip("-")
        if label_slug:
            for path in clean:
                parts = path.split("/")
                if (
                    len(parts) >= 2
                    and re.sub(r"[^a-z0-9]+", "-", parts[0].casefold()).strip("-") == label_slug
                ):
                    candidate_prefixes.append(f"{parts[0]}/")
                    break
                if (
                    len(parts) >= 3
                    and parts[0].casefold() in _GENERIC_WRAPPER_DIRS
                    and re.sub(r"[^a-z0-9]+", "-", parts[1].casefold()).strip("-") == label_slug
                ):
                    candidate_prefixes.append(f"{parts[0]}/{parts[1]}/")
                    break
        for pref in candidate_prefixes:
            if pref not in seen_prefix:
                seen_prefix.add(pref)
                prefixes.append((pref, cid))

    prefixes.sort(key=lambda item: len(item[0]), reverse=True)
    files_by_cid: dict[str, list[tuple[str, str]]] = {cid: [] for cid in app_comps}
    for path, content in clean.items():
        ext = PurePosixPath(path).suffix.casefold()
        name = PurePosixPath(path).name.casefold()
        if ext not in _CODE_EXTS and ext not in _CONFIG_EXTS and name != "nginx.conf":
            continue
        owner = next((cid for pref, cid in prefixes if path.startswith(pref)), None)
        if owner:
            files_by_cid[owner].append((path, content))
    return files_by_cid


def _target_aliases(target: SystemComponent) -> list[str]:
    raw = target.label.strip()
    low = raw.casefold()
    aliases: list[str] = []
    if low:
        aliases.append(low)
    slug = re.sub(r"[^a-z0-9]+", "-", low).strip("-")
    if slug and slug not in aliases:
        aliases.append(slug)
    snake = slug.replace("-", "_")
    if snake and snake not in aliases:
        aliases.append(snake)
    stem = re.sub(r"-(?:service|svc|api|ms|microservice|backend)$", "", slug)
    if stem and len(stem) >= 3:
        for variant in (
            f"{stem}_service_url",
            f"{stem}_url",
            f"{stem}_api_url",
            f"{stem}_api",
            f"{stem}serviceurl",
            f"{stem}url",
            f"{stem}client",
            f"{stem}_client",
            f"{stem}service",
            f"//{slug}",
            f"//{stem}",
        ):
            if variant not in aliases:
                aliases.append(variant)
    if target.category == "external":
        for key, doms in _EXTERNAL_DOMAINS.items():
            if key in low or key in (target.technology or "").casefold():
                aliases.extend(doms)
    return aliases


def _collect_string_constants(content: str) -> dict[str, str]:
    consts: dict[str, str] = {}
    for line in content.splitlines():
        m = _STRING_CONST_RE.match(line)
        if m:
            consts[m.group(1)] = m.group(2)
    return consts


def _collect_target_var_names(content: str, aliases: list[str]) -> set[str]:
    var_names: set[str] = set()
    assign_re = re.compile(
        r"^\s*(?:export\s+)?(?:const|let|var|string|Uri)?\s*"
        r"([A-Za-z_][A-Za-z0-9_]{1,50})\s*=\s*(.+)$"
    )
    for line in content.splitlines():
        m = assign_re.match(line)
        if not m:
            continue
        lhs, rhs = m.group(1), m.group(2)
        rhs_low = rhs.casefold()
        lhs_low = lhs.casefold()
        if any(a in rhs_low or a in lhs_low for a in aliases if len(a) >= 4):
            var_names.add(lhs)
    # Second pass: variables derived from target vars (`const endpoint = new URL(...)`)
    if var_names:
        for line in content.splitlines():
            m = assign_re.match(line)
            if not m:
                continue
            lhs, rhs = m.group(1), m.group(2)
            if any(re.search(rf"\b{re.escape(v)}\b", rhs) for v in var_names):
                var_names.add(lhs)
    return var_names


def _find_enclosing_fn(lines: list[str], line_idx: int) -> str:
    for i in range(line_idx, max(-1, line_idx - 45), -1):
        m = _ENCLOSING_FN_RE.match(lines[i])
        if m:
            name = next((g for g in m.groups() if g), "")
            if name and name not in {"if", "for", "while", "switch", "catch", "return"}:
                return name
    return ""


def _resolve_endpoint_from_call_or_prev_lines(
    lines: list[str], call_idx: int, call_block: str, consts: dict[str, str]
) -> str:
    """Find normalized endpoint path in call_block, or trace back variable assignments above."""
    str_re = re.compile(r"""(?:f|\$)?([`"'])([^`"'\n]{1,180})\1""")
    for m in str_re.finditer(call_block):
        cand = _normalize_endpoint_path(m.group(2))
        if cand and cand != "/":
            return cand

    # Check if the first argument to fetch/axios/GetAsync is a local variable or constant
    m_arg = re.search(
        r"\b(?:fetch|get|post|put|patch|delete|request|GetAsync|PostAsync|"
        r"PutAsync|DeleteAsync|PostAsJsonAsync|GetFromJsonAsync)\s*\(\s*([A-Za-z_][A-Za-z0-9_]{1,50})\b",
        lines[call_idx],
        re.I,
    )
    if m_arg:
        var_name = m_arg.group(1)
        if var_name in consts:
            cand = _normalize_endpoint_path(consts[var_name])
            if cand and cand != "/":
                return cand
        for j in range(call_idx - 1, max(-1, call_idx - 12), -1):
            if re.search(rf"\b{re.escape(var_name)}\s*=", lines[j]):
                prev_win = "\n".join(lines[j : min(call_idx, j + 3)])
                for m in str_re.finditer(prev_win):
                    cand = _normalize_endpoint_path(m.group(2))
                    if cand and cand != "/":
                        return cand
                break

    # Also check HttpRequestMessage(HttpMethod.Post, "...") a few lines before SendAsync(request)
    for j in range(call_idx - 1, max(-1, call_idx - 8), -1):
        if "HttpRequestMessage" in lines[j] or "new URL(" in lines[j] or "Uri(" in lines[j]:
            for m in str_re.finditer(lines[j]):
                cand = _normalize_endpoint_path(m.group(2))
                if cand and cand != "/":
                    return cand
    return ""


def _extract_fields_around_call(
    lines: list[str], call_idx: int, *, method: str
) -> tuple[list[str], list[str]]:
    call_window = "\n".join(lines[call_idx : min(len(lines), call_idx + 5)])
    after_window = "\n".join(lines[call_idx : min(len(lines), call_idx + 16)])

    sent: list[str] = []
    if method in {"POST", "PUT", "PATCH"}:
        for m in re.finditer(r"JSON\.stringify\s*\(\s*(\{[\s\S]{0,240}?\})\s*\)", call_window):
            sent.extend(_extract_object_keys(m.group(1)))
        for m in re.finditer(r"\b(?:json|data|params)\s*=\s*(\{[\s\S]{0,240}?\})", call_window):
            sent.extend(_extract_object_keys(m.group(1)))
        for m in re.finditer(
            r"\.(?:post|put|patch|PostAsJsonAsync)\s*\([^,\n]+,\s*(?:new\s*)?(\{[\s\S]{0,240}?\})",
            call_window,
            re.I,
        ):
            sent.extend(_extract_object_keys(m.group(1)))

    read: list[str] = []
    resp_vars: set[str] = set()
    first_line = lines[call_idx]
    m_lhs = re.search(
        r"(?:const|let|var)?\s*(?:\{\s*([^}\n]{1,140})\s*\}|([A-Za-z_][A-Za-z0-9_]{1,40}))\s*=",
        first_line,
    )
    if m_lhs:
        if m_lhs.group(1):
            for part in m_lhs.group(1).split(","):
                name = part.split(":", 1)[0].split("=", 1)[0].strip()
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                    read.append(name)
        elif m_lhs.group(2):
            resp_vars.add(m_lhs.group(2))

    # Secondary JSON variable: `const body = await response.json()` / `cart = resp.json()`
    for var in list(resp_vars):
        m_json = re.search(
            rf"(?:const|let|var)?\s*(?:\{{\s*([^}}\n]{{1,140}})\s*\}}|"
            rf"([A-Za-z_][A-Za-z0-9_]{{1,40}}))\s*=\s*(?:await\s+)?{re.escape(var)}"
            rf"(?:\.json\s*\(\s*\)|\.data\b|\.Content\.ReadFromJsonAsync)",
            after_window,
        )
        if m_json:
            if m_json.group(1):
                for part in m_json.group(1).split(","):
                    name = part.split(":", 1)[0].split("=", 1)[0].strip()
                    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                        read.append(name)
            elif m_json.group(2):
                resp_vars.add(m_json.group(2))

    # Third hop: `const profile = Array.isArray(body.items) ? body.items[0] : null`
    for var in list(resp_vars):
        m_elem = re.search(
            rf"(?:const|let|var)?\s*([A-Za-z_][A-Za-z0-9_]{{1,40}})\s*=[^\n]*\b{re.escape(var)}\.([A-Za-z_][A-Za-z0-9_]{{1,36}})\[0\]",
            after_window,
        )
        if m_elem:
            read.append(m_elem.group(2))
            resp_vars.add(m_elem.group(1))

    for var in resp_vars:
        for m_prop in re.finditer(
            rf"\b{re.escape(var)}(?:\.data)?\.([A-Za-z_][A-Za-z0-9_]{{1,36}})\b", after_window
        ):
            read.append(m_prop.group(1))
        for m_idx in re.finditer(
            rf"""\b{re.escape(var)}(?:\.data)?(?:\s*\[\s*["']([A-Za-z_][A-Za-z0-9_]{{1,36}})["']\s*\]"""
            rf"""|\.get\s*\(\s*["']([A-Za-z_][A-Za-z0-9_]{{1,36}})["'])""",
            after_window,
        ):
            read.append(m_idx.group(1) or m_idx.group(2) or "")

    return _filter_fields(read, limit=6), _filter_fields(sent, limit=6)


def _human_http_action_vi(
    method: str, endpoint: str, fields_read: list[str], fields_sent: list[str]
) -> str:
    ep_low = endpoint.casefold()
    if fields_read and fields_sent:
        return f"gửi {', '.join(fields_sent[:3])} và nhận {', '.join(fields_read[:4])}"
    if fields_read:
        return f"lấy {', '.join(fields_read[:4])}"
    if fields_sent:
        return f"gửi {', '.join(fields_sent[:4])}"
    if "activate" in ep_low:
        return "kích hoạt quyền / ghi danh"
    if "access" in ep_low or "permission" in ep_low or "verify" in ep_low:
        return "kiểm tra quyền truy cập"
    if "purchasable" in ep_low:
        return "kiểm tra thông tin khóa học để thanh toán"
    if "profile" in ep_low:
        return "lấy thông tin hồ sơ người dùng"
    if "draft" in ep_low:
        return "tạo / cập nhật bản nháp"
    if "checkout" in ep_low or "pay" in ep_low:
        return "xử lý thanh toán"
    if "login" in ep_low or "auth" in ep_low or "token" in ep_low:
        return "xác thực tài khoản"
    return {
        "GET": "lấy dữ liệu",
        "POST": "gửi / tạo dữ liệu",
        "PUT": "cập nhật dữ liệu",
        "PATCH": "cập nhật thông tin",
        "DELETE": "xóa dữ liệu",
    }.get(method.upper(), "trao đổi dữ liệu")


def _extract_http_interactions(
    source_files: list[tuple[str, str]],
    target: SystemComponent,
    target_route_fields: dict[tuple[str, str], list[str]],
) -> list[ServiceInteraction]:
    aliases = _target_aliases(target)
    if not aliases:
        return []
    interactions: list[ServiceInteraction] = []
    seen: set[tuple[str, str]] = set()

    for path, content in source_files:
        if _TEST_PATH_RE.search(path):
            continue
        ext = PurePosixPath(path).suffix.casefold()
        if ext not in _CODE_EXTS:
            continue
        low_content = content.casefold()
        var_names = _collect_target_var_names(content, aliases)
        if not var_names and not any(a in low_content for a in aliases if len(a) >= 4):
            continue

        consts = _collect_string_constants(content)
        lines = content.splitlines()
        for idx, line in enumerate(lines):
            if not _HTTP_CALL_LINE_RE.search(line):
                continue
            call_block = "\n".join(lines[idx : min(len(lines), idx + 6)])
            prev_context = "\n".join(lines[max(0, idx - 6) : idx + 1])
            combined_low = (prev_context + "\n" + call_block).casefold()
            hit_var = any(
                re.search(rf"\b{re.escape(v)}\b", prev_context + "\n" + call_block)
                for v in var_names
            )
            hit_alias = any(a in combined_low for a in aliases if len(a) >= 4)
            if not hit_var and not hit_alias:
                continue

            m_method_call = re.search(
                r"\.(get|post|put|patch|delete|GetAsync|PostAsync|PutAsync|"
                r"DeleteAsync|PatchAsync|PostAsJsonAsync|GetFromJsonAsync)\s*\(",
                line,
                re.I,
            )
            m_method_opt = re.search(
                r"""\bmethod\s*[:=]\s*["'`](GET|POST|PUT|PATCH|DELETE)["'`]""",
                call_block,
                re.I,
            )
            m_cs_method = re.search(r"HttpMethod\.(Get|Post|Put|Patch|Delete)\b", prev_context)
            if m_method_call:
                raw_m = m_method_call.group(1).upper()
                method = re.sub(r"(?:ASJSON|FROMJSON)?ASYNC$", "", raw_m)
            elif m_method_opt:
                method = m_method_opt.group(1).upper()
            elif m_cs_method:
                method = m_cs_method.group(1).upper()
            else:
                method = "GET"

            endpoint = _resolve_endpoint_from_call_or_prev_lines(lines, idx, call_block, consts)
            # Skip uncertain calls when static analysis cannot identify a concrete endpoint path
            if not endpoint:
                continue

            fields_read, fields_sent = _extract_fields_around_call(lines, idx, method=method)
            if method == "GET" and not fields_read:
                for (r_method, r_path), r_fields in target_route_fields.items():
                    if r_method == "GET" and r_fields and _route_matches(endpoint, r_path):
                        fields_read = list(r_fields[:5])
                        break

            key = (method, endpoint)
            if key in seen:
                continue
            seen.add(key)

            caller_fn = _find_enclosing_fn(lines, idx)
            action = _human_http_action_vi(method, endpoint, fields_read, fields_sent)
            summary = f"{method} {endpoint} — {action}"[:280]

            interactions.append(
                ServiceInteraction(
                    operation=method,
                    target=endpoint[:160],
                    summary=summary,
                    fields_read=fields_read[:12],
                    fields_sent=fields_sent[:12],
                    caller_fn=caller_fn[:80],
                    source_path=path,
                    line=idx + 1,
                )
            )
            if len(interactions) >= 8:
                return interactions
    return interactions


def _extract_proxy_interactions(
    source_files: list[tuple[str, str]],
    target: SystemComponent,
) -> list[ServiceInteraction]:
    aliases = _target_aliases(target)
    if not aliases:
        return []
    routes: list[tuple[str, str, int]] = []
    seen_routes: set[str] = set()
    for path, content in source_files:
        low_content = content.casefold()
        if not any(a in low_content for a in aliases if len(a) >= 4):
            continue
        lines = content.splitlines()
        cur_location = ""
        for idx, line in enumerate(lines):
            m_loc = re.match(r"^\s*location\s+(?:=\s*|~\*?\s*|\^~\s*)?([^\s{]+)", line)
            if m_loc:
                cur_location = m_loc.group(1).strip()
                continue
            if "proxy_pass" in line.casefold() and any(
                a in line.casefold() for a in aliases if len(a) >= 4
            ):
                route = cur_location or "/"
                if route not in seen_routes:
                    seen_routes.add(route)
                    routes.append((route, path, idx + 1))

        var_names = _collect_target_var_names(content, aliases)
        for idx, line in enumerate(lines):
            if not re.search(r"\b(?:app|router)\.use\s*\(|createProxyMiddleware|proxy\s*\(", line):
                continue
            win = "\n".join(lines[idx : min(len(lines), idx + 5)])
            win_low = win.casefold()
            if not any(a in win_low for a in aliases if len(a) >= 4) and not any(
                re.search(rf"\b{re.escape(v)}\b", win) for v in var_names
            ):
                continue
            m_path = re.search(r"""["'`](/[^"'`\s]{1,80})["'`]""", win)
            route = m_path.group(1) if m_path else "/api/*"
            if route not in seen_routes:
                seen_routes.add(route)
                routes.append((route, path, idx + 1))

    if routes:
        return [
            ServiceInteraction(
                operation="PROXY",
                target=r[:160],
                summary=f"Chuyển tiếp API {r} tới {target.label}"[:280],
                source_path=p,
                line=ln,
            )
            for r, p, ln in routes[:4]
        ]

    # Fallback: if API Gateway forwards via individual HTTP calls (e.g. courseServiceProxy.js),
    # group them cleanly by top-level route prefix instead of repeating 10 proxy functions.
    raw_http = _extract_http_interactions(source_files, target, {})
    if not raw_http:
        return []
    prefixes: list[str] = []
    seen_pref: set[str] = set()
    for ix in raw_http:
        parts = [p for p in ix.target.split("/") if p]
        pref = f"/{parts[0]}/*" if parts else "/api/*"
        if pref not in seen_pref:
            seen_pref.add(pref)
            prefixes.append(pref)
    first = raw_http[0]
    pref_str = ", ".join(prefixes[:3])
    return [
        ServiceInteraction(
            operation="PROXY",
            target=pref_str[:160],
            summary=f"Chuyển tiếp API {pref_str} tới {target.label}"[:280],
            source_path=first.source_path,
            line=first.line,
        )
    ]


def _extract_redis_interactions(source_files: list[tuple[str, str]]) -> list[ServiceInteraction]:
    ops: list[str] = []
    seen_ops: set[str] = set()
    prefixes: list[str] = []
    seen_pref: set[str] = set()
    first_hit: tuple[str, int] | None = None

    for path, content in source_files:
        if _TEST_PATH_RE.search(path) or PurePosixPath(path).suffix.casefold() not in _CODE_EXTS:
            continue
        lines = content.splitlines()
        for idx, line in enumerate(lines):
            m = _REDIS_OPS_RE.search(line)
            if not m:
                continue
            op = m.group(1).upper()
            if op not in seen_ops:
                seen_ops.add(op)
                ops.append(op)
            if first_hit is None:
                first_hit = (path, idx + 1)
            for km in _REDIS_KEY_PREFIX_RE.finditer(line):
                pref = f"{km.group(1)}:*"
                if pref.casefold() not in seen_pref and km.group(1).casefold() not in {
                    "http",
                    "https",
                    "redis",
                }:
                    seen_pref.add(pref.casefold())
                    prefixes.append(pref)
    if not ops:
        return []
    op_text = ", ".join(ops[:5])
    summary = (
        f"Đọc/ghi cache khóa {', '.join(prefixes[:4])} ({op_text})"
        if prefixes
        else f"Đọc/ghi cache ({op_text})"
    )
    return [
        ServiceInteraction(
            operation="REDIS",
            target=", ".join(prefixes[:4]) if prefixes else op_text,
            summary=summary[:280],
            source_path=first_hit[0] if first_hit else "",
            line=first_hit[1] if first_hit else None,
        )
    ]


def _extract_db_interactions(
    source_files: list[tuple[str, str]], target: SystemComponent
) -> list[ServiceInteraction]:
    tables: list[str] = []
    seen_tables: set[str] = set()
    first_hit: tuple[str, int] | None = None
    for path, content in source_files:
        if _TEST_PATH_RE.search(path):
            continue
        ext = PurePosixPath(path).suffix.casefold()
        if ext not in _CODE_EXTS and ext != ".sql":
            continue
        lines = content.splitlines()
        for idx, line in enumerate(lines):
            if _IMPORT_LINE_RE.match(line):
                continue
            # ORM annotations / models are always safe regardless of SQL keywords
            for m in _ORM_TABLE_RE.finditer(line):
                tbl = next((g for g in m.groups() if g), "")
                if (
                    tbl
                    and tbl.casefold() not in _SQL_IGNORE_TABLES
                    and tbl.casefold() not in seen_tables
                ):
                    seen_tables.add(tbl.casefold())
                    tables.append(tbl)
                    if first_hit is None:
                        first_hit = (path, idx + 1)
            # SQL FROM / JOIN / INTO / UPDATE only when SQL statement context exists nearby
            nearby = "\n".join(lines[max(0, idx - 3) : min(len(lines), idx + 2)])
            if ext != ".sql" and not _SQL_CONTEXT_RE.search(nearby):
                continue
            for m in _SQL_TABLE_CLAUSE_RE.finditer(line):
                tbl = m.group(1)
                if tbl.casefold() not in _SQL_IGNORE_TABLES and tbl.casefold() not in seen_tables:
                    seen_tables.add(tbl.casefold())
                    tables.append(tbl)
                    if first_hit is None:
                        first_hit = (path, idx + 1)
    if not tables:
        return []
    tbl_text = ", ".join(tables[:6])
    return [
        ServiceInteraction(
            operation="SQL",
            target=tbl_text[:160],
            summary=f"Đọc/ghi bảng: {tbl_text}"[:280],
            source_path=first_hit[0] if first_hit else "",
            line=first_hit[1] if first_hit else None,
        )
    ]


def _extract_mq_interactions(
    service_files: list[tuple[str, str]], *, is_consumer: bool
) -> list[ServiceInteraction]:
    pattern = _MQ_SUB_RE if is_consumer else _MQ_PUB_RE
    op = "SUB" if is_consumer else "PUB"
    verb = "Nhận sự kiện" if is_consumer else "Phát sự kiện"
    interactions: list[ServiceInteraction] = []
    seen: set[str] = set()
    for path, content in service_files:
        if _TEST_PATH_RE.search(path) or PurePosixPath(path).suffix.casefold() not in _CODE_EXTS:
            continue
        consts = _collect_string_constants(content)
        lines = content.splitlines()
        for idx, line in enumerate(lines):
            m = pattern.search(line)
            if not m:
                continue
            snippet = "\n".join(lines[idx : min(len(lines), idx + 5)])
            call_text = m.group(0)
            ev_names = [
                em.group(1)
                for em in _EVENT_NAME_RE.finditer(call_text)
                if not em.group(1).startswith(("http", "amqp", "/"))
            ]
            # Also resolve uppercase routing-key / queue / topic constants referenced in call
            if not ev_names:
                for cname, cval in consts.items():
                    if re.search(rf"\b{re.escape(cname)}\b", snippet) and not cval.startswith(
                        ("http", "amqp", "/")
                    ):
                        # Prefer routing key / event / queue / topic over generic exchange name
                        if any(
                            k in cname
                            for k in ("ROUTING", "EVENT", "QUEUE", "TOPIC", "KEY", "SUBJECT")
                        ):
                            ev_names.insert(0, cval)
                        else:
                            ev_names.append(cval)
            event_name = ev_names[0] if ev_names else ""
            if not event_name or event_name in seen:
                continue
            seen.add(event_name)
            payload_fields = _extract_object_keys(snippet)
            field_note = f" ({', '.join(payload_fields[:4])})" if payload_fields else ""
            interactions.append(
                ServiceInteraction(
                    operation=op,
                    target=event_name[:160],
                    summary=f"{verb}: {event_name}{field_note}"[:280],
                    fields_sent=[] if is_consumer else payload_fields[:8],
                    fields_read=payload_fields[:8] if is_consumer else [],
                    source_path=path,
                    line=idx + 1,
                )
            )
            if len(interactions) >= 6:
                return interactions
    return interactions


def enrich_static_service_interactions(
    clean: dict[str, str],
    components: dict[str, SystemComponent],
    edges: dict[str, SystemRelationship],
    proofs: dict[str, GraphEvidence],
) -> None:
    """Populate `exposed_endpoints` on components and verified `interactions` on relationships."""
    files_by_cid = _build_service_file_map(clean, components, proofs)

    route_fields_by_cid: dict[str, dict[tuple[str, str], list[str]]] = {}
    for cid, comp in components.items():
        if comp.environment != "application" or comp.category not in {
            "backend",
            "worker",
            "infrastructure",
        }:
            continue
        files = files_by_cid.get(cid, [])
        if not files:
            continue
        endpoints, route_fields = _extract_exposed_endpoints(files)
        if endpoints:
            comp.exposed_endpoints = endpoints[:20]
        route_fields_by_cid[cid] = route_fields

    for edge in edges.values():
        src = components.get(edge.source)
        tgt = components.get(edge.target)
        if not src or not tgt:
            continue
        if src.environment != "application" or tgt.environment != "application":
            continue
        src_files = files_by_cid.get(src.id, [])
        tgt_files = files_by_cid.get(tgt.id, [])
        proto_low = (edge.protocol or "").casefold()
        tgt_tech_low = (tgt.technology or "").casefold()
        tgt_label_low = (tgt.label or "").casefold()

        extracted: list[ServiceInteraction] = []
        if edge.kind == "message" or src.category == "messaging" or tgt.category == "messaging":
            if src.category == "messaging":
                extracted = _extract_mq_interactions(tgt_files, is_consumer=True)
            else:
                extracted = _extract_mq_interactions(src_files, is_consumer=False)
        elif (
            "redis" in proto_low
            or "redis" in tgt_tech_low
            or "redis" in tgt_label_low
            or "cache" in tgt_tech_low
        ):
            extracted = _extract_redis_interactions(src_files)
        elif edge.kind == "storage" or tgt.category == "database":
            extracted = _extract_db_interactions(src_files, tgt)
        elif (
            "proxy" in proto_low
            or src.category == "infrastructure"
            or "gateway" in src.label.casefold()
            or "nginx" in src.label.casefold()
        ):
            extracted = _extract_proxy_interactions(src_files, tgt)
        elif edge.kind in {"request", "integration"}:
            extracted = _extract_http_interactions(
                src_files, tgt, route_fields_by_cid.get(tgt.id, {})
            )

        if extracted:
            edge.interactions = extracted[:16]
