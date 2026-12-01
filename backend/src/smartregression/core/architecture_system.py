"""Read-only source/configuration discovery. No imports or evaluation of target code."""

import ast
import hashlib
import json
import posixpath
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import PurePosixPath

from smartregression.contracts.architecture_system import (
    SystemComponent,
    SystemCoverage,
    SystemDocument,
    SystemFlow,
    SystemGroup,
    SystemRelationship,
    SystemView,
)
from smartregression.contracts.explorer import GraphEvidence
from smartregression.core.architecture_discovery import (
    discover_parts,
    package_roots,
    supporting_source,
)
from smartregression.core.git.snapshots import validate_snapshot_paths
from smartregression.core.retrieval.exclusions import contains_recognized_secret, exclusion_reason

PROFILE = "system-architecture/2"
ANALYZER_VERSION = "reader3-detectors5-python2-ts5.9.3-java0.23.5-context4"
CATEGORIES = {
    "frontend": "Giao diện · Frontend",
    "backend": "Xử lý yêu cầu · Backend",
    "database": "Dữ liệu · Database",
    "security": "Bảo mật & xác thực",
    "external": "Dịch vụ bên ngoài",
    "infrastructure": "Hạ tầng triển khai",
    "worker": "Tác vụ nền",
    "messaging": "Hàng đợi & sự kiện",
    "library": "Thư viện",
    "tooling": "Công cụ & quy trình",
    "mobile": "Ứng dụng di động",
    "cli": "Công cụ dòng lệnh",
    "pipeline": "Xử lý dữ liệu & AI",
    "documentation": "Tài liệu & hướng dẫn",
    "other": "Phần chưa phân loại",
}
SOURCE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
CONFIG_EXT = {".tf", ".yaml", ".yml", ".toml", ".json", ".md", ".cfg"}
IGNORED = {
    ".terraform",
    ".aidd",
    ".kiro",
    ".husky",
    ".agent",
    ".agents",
    "scratch",
    "archived",
    "archive",
}


def identity(*values):
    return "s" + hashlib.sha256("\0".join(values).encode()).hexdigest()[:23]


def candidate_path(path):
    validate_snapshot_paths([path])
    name = PurePosixPath(path).name.casefold()
    if contains_recognized_secret(path):
        return False
    if PurePosixPath(path).suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks"}:
        return False
    if set(path.casefold().split("/")) & IGNORED:
        return False
    if exclusion_reason(str(PurePosixPath(path).with_suffix(".py")), b"") == "forbidden_path":
        return False
    if name.endswith((".tfstate", ".tfplan", "lock.json", "lock.yaml", "lock.yml")):
        return False
    binary = {
        ".png",
        ".svg",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".zip",
        ".gz",
        ".tar",
        ".skill",
        ".mp4",
        ".mp3",
        ".woff",
        ".woff2",
        ".ttf",
        ".exe",
        ".dll",
        ".so",
        ".bin",
        ".pt",
        ".pth",
        ".onnx",
        ".pkl",
        ".parquet",
        ".lock",
    }
    return PurePosixPath(path).suffix.lower() not in binary


def without_comments(text):
    # Preserve strings and original line numbers; examples in comments aren't facts.
    return re.sub(
        "(\"(?:\\\\.|[^\"\\\\])*\"|'(?:\\\\.|[^'\\\\])*'|`(?:\\\\.|[^`"
        "\\\\])*`)|(/\\*[\\s\\S]*?\\*/|//[^\\n]*|\\#[^\\n]*)",
        lambda m: m[1] if m[1] is not None else "\n" * m[0].count("\n"),
        text,
    )


AWS = {
    "aws_dynamodb_table": ("database", "DynamoDB"),
    "aws_db_instance": ("database", "Amazon RDS"),
    "aws_rds_cluster": ("database", "Amazon RDS"),
    "aws_elasticache_cluster": ("database", "ElastiCache"),
    "aws_elasticache_replication_group": ("database", "ElastiCache"),
    "aws_s3_bucket": ("infrastructure", "Amazon S3"),
    "aws_ecs_service": ("infrastructure", "Amazon ECS"),
    "aws_ecs_cluster": ("infrastructure", "ECS Cluster"),
    "aws_ecs_task_definition": ("infrastructure", "ECS Task"),
    "aws_lb": ("infrastructure", "Load Balancer"),
    "aws_alb": ("infrastructure", "Load Balancer"),
    "aws_cloudfront_distribution": ("infrastructure", "CloudFront"),
    "aws_vpc": ("infrastructure", "Amazon VPC"),
    "aws_subnet": ("infrastructure", "Subnet"),
    "aws_apigatewayv2_api": ("infrastructure", "API Gateway"),
    "aws_apigatewayv2_integration": ("infrastructure", "API Integration"),
    "aws_apigatewayv2_route": ("infrastructure", "API Route"),
    "aws_lambda_function": ("worker", "AWS Lambda"),
    "aws_cognito_user_pool": ("security", "Amazon Cognito"),
    "aws_security_group": ("security", "Security Group"),
    "aws_iam_role": ("security", "IAM Role"),
    "aws_wafv2_web_acl": ("security", "AWS WAF"),
    "aws_secretsmanager_secret": ("security", "Secrets Manager"),
    "aws_kms_key": ("security", "AWS KMS"),
    "aws_sqs_queue": ("messaging", "Amazon SQS"),
    "aws_sns_topic": ("messaging", "Amazon SNS"),
    "aws_cloudwatch_metric_alarm": ("infrastructure", "CloudWatch"),
}


def discover_system(url, commit, sources, *, syntax=None, inventory_entries=None, skipped=None):
    clean, omitted = {}, Counter(skipped or {})
    support_count = 0
    for path, source in sorted(sources.items()):
        validate_snapshot_paths([path])
        if supporting_source(path):
            support_count += 1
        elif not candidate_path(path):
            omitted["excluded_path"] += 1
        elif contains_recognized_secret(source):
            omitted["recognized_secret"] += 1
        else:
            clean[path] = source
    omitted["supporting_source"] = max(omitted.get("supporting_source", 0), support_count)
    if not omitted["supporting_source"]:
        del omitted["supporting_source"]
    text = {p: without_comments(s) for p, s in clean.items()}
    components, edges, proofs, scopes, resource_attrs = {}, {}, {}, {}, {}
    limitations = []
    syntax = dict(syntax or {})
    for path, value in clean.items():
        if path.endswith(".py") and path not in syntax:
            try:
                parsed = ast.parse(value)
                syntax[path] = {
                    "calls": [
                        {
                            "callee": ast.unparse(n.func),
                            "kind": "call",
                            "line": n.lineno,
                            "end": n.end_lineno,
                        }
                        for n in ast.walk(parsed)
                        if isinstance(n, ast.Call)
                    ],
                    "syntax_errors": 0,
                }
            except SyntaxError, ValueError, RecursionError:
                syntax[path] = {"calls": [], "syntax_errors": 1}
    for capture in syntax.values():
        if capture.get("syntax_errors"):
            omitted["syntax_error"] += 1
        if capture.get("partial"):
            omitted["syntax_capture_limit"] += 1

    def observed(path, pattern):
        if path not in syntax:
            return bool(re.search(pattern, text[path]))
        return any(
            isinstance(c.get("callee"), str)
            and re.search(pattern, ("new " if c.get("kind") == "new" else "") + c["callee"] + "(")
            for c in syntax[path].get("calls", [])
        )

    def evidence(path, pattern=None, *, line=None):
        raw = clean[path]
        match = re.search(pattern, text[path], re.I) if pattern else None
        start = line or (text[path][: match.start()].count("\n") + 1 if match else 1)
        end = min(len(raw.splitlines()) or 1, start + 8)
        key = identity(commit, path, str(start), str(end))
        proofs[key] = GraphEvidence(
            id=key, commit=commit, path=path, line_start=start, line_end=end
        )
        return key

    def node(
        key,
        category,
        label,
        technology,
        path,
        pattern=None,
        *,
        env="application",
        basis="source",
        role=None,
    ):
        key = identity(key, env)
        proof = evidence(path, pattern)
        if key not in components:
            components[key] = SystemComponent(
                id=key,
                category=category,
                group_id="group-" + category,
                label=label,
                technology=technology,
                environment=env,
                basis=basis,
                role=role or f"{label}; được xác định từ {path}.",
                evidence_ids=[proof],
            )
        elif proof not in components[key].evidence_ids and len(components[key].evidence_ids) < 12:
            components[key].evidence_ids.append(proof)
        return key

    def connect(
        source, target, label, kind, path, pattern=None, condition="", protocol="", line=None
    ):
        if not source or source == target:
            return
        key = identity(source, target, kind, label)
        proof = evidence(path, pattern, line=line)
        if key not in edges:
            edges[key] = SystemRelationship(
                id=key,
                source=source,
                target=target,
                label=label,
                kind=kind,
                condition=condition,
                protocol=protocol,
                evidence_ids=[proof],
            )
        elif proof not in edges[key].evidence_ids and len(edges[key].evidence_ids) < 12:
            edges[key].evidence_ids.append(proof)
        return key

    # Runtime roots follow declared package boundaries rather than folder names alone.
    declared_roots = package_roots(clean)
    for path in clean:
        root = str(PurePosixPath(path).parent)
        root = "" if root == "." else root + "/"
        if PurePosixPath(path).name == "package.json":
            try:
                package = json.loads(clean[path])
            except ValueError:
                omitted["invalid_manifest"] += 1
                continue
            if not isinstance(package, dict):
                omitted["invalid_manifest"] += 1
                continue
            deps = package.get("dependencies", {})
            if not isinstance(deps, dict):
                omitted["invalid_manifest"] += 1
                deps = {}
            owned = {
                p: t
                for p, t in text.items()
                if p.startswith(root)
                and PurePosixPath(p).suffix in SOURCE_EXT
                and not any(
                    other
                    and other != root.rstrip("/")
                    and p.startswith(other + "/")
                    and other.startswith(root)
                    for other in declared_roots
                )
            }
            for tech, category, pattern in (
                ("react", "frontend", r"(?:createRoot|ReactDOM|<[A-Z]|createElement)"),
                ("next", "frontend", r"(?:export\s+default|<[A-Z])"),
                ("vue", "frontend", r"createApp\("),
                ("express", "backend", r"\bexpress\s*\("),
                ("fastify", "backend", r"\bfastify\s*\("),
            ):
                found = next(
                    (
                        p
                        for p, t in owned.items()
                        if re.search(pattern, t)
                        and (
                            p not in syntax
                            or observed(p, pattern)
                            or category == "frontend"
                            and syntax[p].get("jsx")
                        )
                    ),
                    None,
                )
                if tech in deps and found:
                    label = ("Giao diện " if category == "frontend" else "API ") + (
                        root.strip("/").split("/")[-1] or package.get("name", "ứng dụng")
                    )
                    key = node(
                        root + category,
                        category,
                        label[:100],
                        {"react": "React / Vite", "express": "Express"}.get(tech, tech),
                        found,
                        pattern,
                    )
                    scopes[(root, category)] = key
        elif path.endswith(".py"):
            pattern = r"\b(FastAPI|Flask|Django)\s*\("
            match = re.search(pattern, text[path])
            if match and observed(path, pattern):
                key = node(root + "backend", "backend", "API " + match[1], match[1], path, pattern)
                scopes[(root, "backend")] = key

    def owner(path, category=None):
        candidates = [
            (len(root), key)
            for (root, cat), key in scopes.items()
            if path.startswith(root) and (not category or cat == category)
        ]
        return max(candidates)[1] if candidates else None

    # Constructors are described as configuration, operations as I/O; imports alone
    # never create stores or external services.
    detectors = [
        (
            "database",
            "MongoDB",
            r"\bmongoose\.connect\s*\(|\bnew\s+MongoClient\s*\(",
            "Kết nối dữ liệu",
            "storage",
        ),
        (
            "database",
            "PostgreSQL",
            r"\b(?:psycopg(?:2)?\.connect|asyncpg\.connect|new\s+Pool)\s*\(",
            "Kết nối dữ liệu",
            "storage",
        ),
        (
            "database",
            "DynamoDB",
            r"\b(?:new\s+DynamoDBClient|DynamoDBDocumentClient\.from)\s*\(",
            "Khởi tạo truy cập dữ liệu",
            "configuration",
        ),
        (
            "database",
            "Redis",
            r"\b(?:createClient|new\s+Redis)\s*\(",
            "Khởi tạo cache",
            "configuration",
        ),
        (
            "external",
            "Amazon Bedrock",
            r"\bnew\s+Bedrock(?:AgentRuntime|Runtime)Client\s*\(",
            "Khởi tạo client AI",
            "configuration",
        ),
        (
            "external",
            "Gemini",
            r"\b(?:new\s+GoogleGenAI|new\s+GoogleGenerativeAI|genai\.Client)\s*\(",
            "Khởi tạo client AI",
            "configuration",
        ),
        (
            "external",
            "Amazon S3",
            r"\bnew\s+S3Client\s*\(",
            "Khởi tạo lưu trữ tệp",
            "configuration",
        ),
        (
            "external",
            "Email SMTP",
            r"\b(?:nodemailer\.createTransport|smtplib\.SMTP)\s*\(",
            "Cấu hình gửi email",
            "configuration",
        ),
        ("external", "PayOS", r"\bnew\s+PayOS\s*\(", "Khởi tạo thanh toán", "configuration"),
        (
            "external",
            "Cloudinary",
            r"\bcloudinary\.(?:config|uploader\.[a-z]+)\s*\(",
            "Dịch vụ ảnh",
            "integration",
        ),
        (
            "security",
            "JWT",
            r"\bjwt\.(?:verify|sign|decode)\s*\(",
            "Xử lý token xác thực",
            "authorization",
        ),
        ("messaging", "RabbitMQ", r"\bamqp\.connect\s*\(", "Kết nối hàng đợi", "message"),
    ]
    for path, content in text.items():
        if PurePosixPath(path).suffix not in SOURCE_EXT:
            continue
        actor = owner(path, "backend")
        # Lambda handlers are executable entry units, not arbitrary JS files.
        if re.search(
            r"(?:exports\.handler\s*=|export\s+(?:const|async function)\s+handler)", content
        ):
            actor = node(
                path,
                "worker",
                "Hàm " + PurePosixPath(path).parent.name,
                "Lambda handler",
                path,
                r"handler",
            )
            scopes[(str(PurePosixPath(path).parent) + "/", "worker")] = actor
        for category, technology, pattern, label, kind in detectors:
            if not observed(path, pattern):
                continue
            own = actor or owner(path)
            if not own:
                # A library connector is still real, but not an invented backend.
                own = node(
                    str(PurePosixPath(path).parent),
                    "library",
                    "Thư viện tích hợp",
                    "Source library",
                    path,
                    pattern,
                )
            target = node(own + technology, category, technology, technology, path, pattern)
            connect(own, target, label, kind, path, pattern)

    # Match relative API paths to actual backend registrations. No sole-backend guess
    # when a URL is dynamic or points at an unrelated external server.
    registrations = []
    for path, content in text.items():
        if PurePosixPath(path).suffix not in SOURCE_EXT:
            continue
        actor = owner(path, "backend")
        if actor:
            if path in syntax:
                for call in syntax[path].get("calls", []):
                    if not isinstance(call.get("callee"), str):
                        continue
                    args = call.get("args", [])
                    if (
                        re.fullmatch(
                            r"(?:app|router)\.(?:use|get|post|put|delete|patch)", call["callee"]
                        )
                        and args
                        and isinstance(args[0], str)
                    ):
                        registrations.append((actor, args[0], path))
            else:
                for match in re.finditer(
                    "\\b(?:app|router)\\.(?:use|get|post|put|delete|pat"
                    "ch)\\s*\\(\\s*[\"']([^\"']+)[\"']",
                    content,
                ):
                    registrations.append((actor, match[1], path))

    def client_prefixes(path, name):
        capture = syntax.get(path, {})
        candidates = [(path, capture)]
        for binding in capture.get("bindings", []):
            if (
                binding["name"] != name
                or not isinstance(binding.get("source"), str)
                or not binding["source"].startswith(".")
            ):
                continue
            target = posixpath.normpath(
                posixpath.join(str(PurePosixPath(path).parent), binding["source"])
            )
            for resolved in (target, target + ".js", target + "/index.js"):
                if resolved in syntax:
                    candidates.append((resolved, syntax[resolved]))
        return [
            (p, prefix)
            for p, capture in candidates
            for client in capture.get("clients", [])
            if client["name"] == name or p != path
            for prefix in client["paths"]
        ]

    for path, content in text.items():
        if PurePosixPath(path).suffix not in SOURCE_EXT:
            continue
        frontend = owner(path, "frontend")
        if not frontend:
            continue
        requests = (
            [
                (m[1], [])
                for m in re.finditer(
                    "\\b(?:fetch|axios\\.(?:get|post|put|delete)|api\\.("
                    "?:get|post|put|delete))\\s*\\(\\s*[\"'](/[^\"']+)[\"']",
                    content,
                )
            ]
            if path not in syntax
            else []
        )
        for call in syntax.get(path, {}).get("calls", []):
            if not isinstance(call.get("callee"), str):
                continue
            args = call.get("args", [])
            if not args or not isinstance(args[0], str) or not args[0].startswith("/"):
                continue
            client = re.fullmatch(
                r"([A-Za-z_$][\w$]*)\.(?:get|post|put|delete|patch)", call["callee"]
            )
            prefixes = client_prefixes(path, client[1]) if client else []
            if call["callee"] == "fetch" or client and (client[1] == "axios" or prefixes):
                requests.append((args[0], [])) if not prefixes else requests.extend(
                    (prefix.rstrip("/") + "/" + args[0].lstrip("/"), [config])
                    for config, prefix in prefixes
                )
        for request_path, configs in requests:
            targets = {
                actor
                for actor, route, _ in registrations
                if request_path == route or request_path.startswith(route.rstrip("/") + "/")
            }
            if len(targets) == 1:
                backend = next(iter(targets))
                connect(
                    frontend,
                    backend,
                    "Gửi yêu cầu API",
                    "request",
                    path,
                    r"(?:fetch|axios|api)",
                    condition="Đường dẫn tương đối trong client; địa chỉ máy ch"
                    "ủ phụ thuộc cấu hình."
                    if configs
                    else "Đường dẫn API tương đối; chưa xác minh môi trường triển khai.",
                    protocol="HTTP",
                )
                edge = next(
                    e
                    for e in edges.values()
                    if e.source == frontend and e.target == backend and e.kind == "request"
                )
                for actor, route, registered in registrations:
                    if actor == backend and (
                        request_path == route or request_path.startswith(route.rstrip("/") + "/")
                    ):
                        proof = evidence(registered, re.escape(route))
                        if proof not in edge.evidence_ids and len(edge.evidence_ids) < 12:
                            edge.evidence_ids.append(proof)
                for config in configs:
                    proof = evidence(config, r"baseURL")
                    if proof not in edge.evidence_ids and len(edge.evidence_ids) < 12:
                        edge.evidence_ids.append(proof)

    # Parse HCL as data. Traverse only local modules inside the frozen snapshot.
    import hcl2
    from hcl2.utils import SerializationOptions

    tf = {}
    for path in clean:
        if path.endswith(".tf"):
            try:
                tf[path] = hcl2.loads(
                    clean[path],
                    serialization_options=SerializationOptions(strip_string_quotes=True),
                )
            except Exception:
                # lark uses its own parse-error hierarchy; never surface source text.
                omitted["invalid_hcl"] += 1
    visited, refs, outputs, variables = set(), {}, {}, {}

    def referenced(value, env, instance):
        targets = set()
        for reference in re.findall(
            (
                "\\b(?:aws_[a-z0-9_]+\\.[a-zA-Z0-9_-]+|module\\.[a-zA-Z0-9_-]+\\.[a-zA"
                "-Z0-9_-]+|var\\.[a-zA-Z0-9_-]+)"
            ),
            json.dumps(value),
        ):
            if reference.startswith("module."):
                _, name, output = reference.split(".")
                targets.update(outputs.get((env, instance + "." + name, output), []))
            elif reference.startswith("var."):
                targets.update(variables.get((env, instance, reference[4:]), []))
            else:
                target = refs.get((env, instance, reference))
                if target:
                    targets.add(target)
        return targets

    def terraform(directory, env, instance="root", ancestry=()):
        if (directory, env, instance) in visited:
            return
        if directory in ancestry or len(ancestry) >= 12:
            omitted["module_recursion_limit"] += 1
            return
        visited.add((directory, env, instance))
        files = {p: v for p, v in tf.items() if str(PurePosixPath(p).parent) == directory}
        for path, value in files.items():
            for block in value.get("resource", []):
                for resource, instances in block.items():
                    if resource not in AWS:
                        continue
                    for name, attrs in instances.items():
                        category, technology = AWS[resource]
                        key = node(
                            path + resource + name + instance,
                            category,
                            (technology + " · " + name)[:100],
                            technology,
                            path,
                            re.escape(resource),
                            env=env,
                            basis="configuration",
                            role=f"Khai báo {instance} cho {env}; chưa xác minh đã triển khai.",
                        )
                        refs[(env, instance, resource + "." + name)] = key
                        resource_attrs[(env, instance, key)] = attrs
        modules = [
            (path, name, attrs)
            for path, value in files.items()
            for block in value.get("module", [])
            for name, attrs in block.items()
        ]
        # Dependencies may be declared after their consumers. Resolve module input
        # bindings in dependency order, without evaluating HCL or downloading code.
        pending = list(modules)
        while pending:
            ready = next(
                (
                    m
                    for m in pending
                    if not any(
                        other[1] != m[1]
                        and re.search(r"\bmodule\." + re.escape(other[1]) + r"\.", json.dumps(m[2]))
                        for other in pending
                    )
                ),
                pending[0],
            )
            pending.remove(ready)
            path, name, attrs = ready
            source = attrs.get("source", "")
            child_instance = instance + "." + name
            if isinstance(source, str) and source.startswith("."):
                child = posixpath.normpath(posixpath.join(directory, source))
                if child.startswith("../") or child == "..":
                    omitted["module_path_escape"] += 1
                    continue
                for key, value in attrs.items():
                    variables[(env, child_instance, key)] = referenced(value, env, instance)
                terraform(child, env, child_instance, (*ancestry, directory))
            else:
                key = node(
                    path + name + instance,
                    "infrastructure",
                    "Module " + name,
                    "Terraform module",
                    path,
                    r'\bmodule\s+"' + re.escape(name) + '"',
                    env=env,
                    basis="configuration",
                    role="Module bên ngoài được khai báo; chưa tải hoặc thực thi.",
                )
                # An external module has unknown outputs. Do not wire those outputs
                # to every resource in a module or invent the missing implementation.
        for value in files.values():
            for block in value.get("output", []):
                for name, attrs in block.items():
                    outputs[(env, instance, name)] = referenced(attrs.get("value"), env, instance)

    for path in tf:
        if "/modules/" in "/" + path:
            continue
        directory = str(PurePosixPath(path).parent)
        env = next(
            (
                p
                for p in PurePosixPath(path).parts
                if p in {"dev", "production", "staging", "prod", "local"}
            ),
            "configuration",
        )
        terraform(directory, "production" if env == "prod" else env)
    for (env, instance, source), attrs in resource_attrs.items():
        path = proofs[components[source].evidence_ids[0]].path
        for target in referenced(attrs, env, instance):
            connect(
                source,
                target,
                "Tham chiếu cấu hình",
                "configuration",
                path,
                condition=f"Cấu hình {env}; chưa xác minh đã triển khai",
            )

    # Environment summary cards belong to the overview as configuration pointers,
    # not a combined deployment. Full resource topology remains in its own view.
    environment_sources = {}
    for component in list(components.values()):
        if component.environment != "application":
            environment_sources.setdefault(
                component.environment, proofs[component.evidence_ids[0]].path
            )
    for environment, path in environment_sources.items():
        node(
            "deployment-" + environment,
            "infrastructure",
            "Hạ tầng " + environment,
            "Terraform",
            path,
            basis="configuration",
            role=(
                f"Có cấu hình cho môi trường {environment}. "
                "Chọn góc nhìn tương ứng để xem tài nguyên và tham chiếu; "
                "chưa xác minh đã triển khai."
            ),
        )

    import yaml

    for path, content in clean.items():
        name = PurePosixPath(path).name.casefold()
        if name not in {
            "compose.yml",
            "compose.yaml",
            "docker-compose.yml",
            "docker-compose.yaml",
        } and not path.startswith(".github/workflows/"):
            continue
        if len(re.findall(r"(?:^|\s)[&*][a-zA-Z_][a-zA-Z0-9_-]*", content)) > 30:
            omitted["yaml_alias_limit"] += 1
            continue
        try:
            config = yaml.safe_load(content)
        except yaml.YAMLError:
            omitted["invalid_yaml"] += 1
            continue
        if not isinstance(config, dict):
            continue
        if path.startswith(".github/workflows/"):
            if config.get("jobs"):
                node(
                    path,
                    "tooling",
                    "CI/CD · " + PurePosixPath(path).stem,
                    "GitHub Actions",
                    path,
                    env="ci",
                    basis="configuration",
                    role="Quy trình build/test/deploy được khai báo; chưa "
                    "chạy trong lần phân tích này.",
                )
            continue
        services = config.get("services", {})
        if not isinstance(services, dict):
            continue
        local = {}
        for name, service in services.items():
            if not isinstance(service, dict):
                continue
            image = str(service.get("image", ""))
            technology = next(
                (
                    tech
                    for prefix, tech in (
                        ("mongo", "MongoDB"),
                        ("postgres", "PostgreSQL"),
                        ("redis", "Redis"),
                        ("mysql", "MySQL"),
                        ("rabbitmq", "RabbitMQ"),
                    )
                    if image.split("/")[-1].startswith(prefix)
                ),
                "Docker service",
            )
            category = (
                "database"
                if technology in {"MongoDB", "PostgreSQL", "Redis", "MySQL"}
                else "messaging"
                if technology == "RabbitMQ"
                else "infrastructure"
            )
            local[name] = node(
                path + str(name),
                category,
                str(name),
                technology,
                path,
                env="local",
                basis="configuration",
                role="Service được khai báo trong Compose local; chưa xác minh đang chạy.",
            )
        for name, service in services.items():
            if name not in local or not isinstance(service, dict):
                continue
            dependencies = service.get("depends_on", [])
            if isinstance(dependencies, (list, dict)):
                for dependency in dependencies:
                    if dependency in local:
                        connect(
                            local[name],
                            local[dependency],
                            "Phụ thuộc khởi động",
                            "configuration",
                            path,
                            condition="Theo depends_on; không chứng minh có kết nối mạng.",
                        )

    subsystems = discover_parts(
        clean, syntax, node, connect, evidence, components, edges, proofs, identity
    )
    # CI-only results must not suppress the application/documentation fallback.
    if not any(c.environment == "application" for c in components.values()) and clean:
        readme = next((p for p in clean if PurePosixPath(p).name.lower() == "readme.md"), None)
        if readme:
            node(
                "documentation",
                "tooling",
                "Giới thiệu dự án",
                "Documentation",
                readme,
                basis="documentation",
                role="Chưa đủ bằng chứng mã/cấu hình để dựng luồng hệ "
                "thống. Nội dung tài liệu được giữ riêng.",
            )
        elif not any(PurePosixPath(p).name == "package.json" for p in clean):
            first = next(iter(clean))
            key = node(
                "unclassified",
                "other",
                "Phần dự án cần tìm hiểu thêm",
                "Chưa xác định",
                first,
                role=(
                    "Đã đọc nguồn nhưng chưa nhận diện được vai trò; có thể dùng AI "
                    "đọc trong phạm vi đã đồng ý."
                ),
            )
            components[key].unit_kind = "logical"
    if len(components) > 500:
        omitted["component_limit"] += len(components) - 500
        components = dict(list(components.items())[:500])
    eligible_edges = {
        k: e for k, e in edges.items() if e.source in components and e.target in components
    }
    if len(eligible_edges) > 1000:
        omitted["relationship_limit"] += len(eligible_edges) - 1000
    edges = dict(list(eligible_edges.items())[:1000])
    for subsystem in subsystems:
        subsystem.component_ids = [i for i in subsystem.component_ids if i in components]
    group_list = [
        SystemGroup(
            id="group-" + cat,
            label=label,
            category=cat,
            component_ids=[c.id for c in components.values() if c.category == cat],
        )
        for cat, label in CATEGORIES.items()
        if any(c.category == cat for c in components.values())
    ]
    views = []
    environments = sorted({c.environment for c in components.values()} - {"application"})
    for env in ["overview", *environments]:
        selected = {
            c.id
            for c in components.values()
            if c.environment == ("application" if env == "overview" else env)
        }
        views.append(
            SystemView(
                id=env,
                label={
                    "overview": "Tổng quan dự án",
                    "dev": "AWS Dev",
                    "production": "AWS Production",
                    "local": "Chạy Local",
                    "ci": "Build và triển khai · CI/CD",
                    "configuration": "Hạ tầng cấu hình",
                    "staging": "Môi trường Staging",
                }.get(env, env),
                description="Theo mã nguồn"
                if env == "overview"
                else "Theo cấu hình; chưa xác minh hạ tầng đang chạy",
                component_ids=sorted(selected),
                relationship_ids=[e.id for e in edges.values() if {e.source, e.target} <= selected],
            )
        )
    flows = []
    for edge in edges.values():
        if edge.kind == "request":
            chain = [edge.id] + [
                e.id
                for e in edges.values()
                if e.source == edge.target and e.kind in {"storage", "authorization"}
            ]
            flows.append(
                SystemFlow(
                    id="flow-" + edge.id,
                    label="Luồng yêu cầu API",
                    description="Các nhánh kiểm quyền/dữ liệu quan sát được; chưa"
                    " phải runtime trace.",
                    relationship_ids=chain[:20],
                )
            )
    if not syntax:
        limitations.append(
            "Quan hệ mã được dò từ mẫu cú pháp có giới hạn; chưa có capture AST cho lượt này."
        )
    limitations += [
        "Không thực thi dự án đầu vào hoặc xác minh tài nguyên cloud đang hoạt động.",
        "Dependencies, imports và cấu hình riêng lẻ không chứng minh toàn bộ hành vi runtime.",
    ]
    unclassified = not components or any(
        c.category == "other" or c.technology == "Documentation" for c in components.values()
    )
    unsupported = sorted(
        p
        for p in clean
        if PurePosixPath(p).suffix
        in {".go", ".rs", ".php", ".rb", ".cs", ".cpp", ".kt", ".swift", ".dart", ".zig"}
    )
    for c in components.values():
        if c.basis == "documentation":
            c.assessment = "documented"
    return SystemDocument(
        schema_version="2.0.0",
        profile=PROFILE,
        analyzer_version=ANALYZER_VERSION,
        subsystems=subsystems,
        repository_url=url,
        commit=commit,
        title="Kiến trúc tổng thể dự án",
        introduction="Các thành phần được tìm thấy trong mã nguồn và c"
        "ấu hình, kèm các quan hệ có bằng chứng. Chọn môi"
        " trường hoặc nhóm để xem sâu.",
        components=list(components.values()),
        relationships=list(edges.values()),
        groups=group_list,
        views=views,
        flows=flows,
        evidence=list(proofs.values()),
        coverage=SystemCoverage(
            read_files=len(sources),
            indexed_files=len(clean),
            inventory_entries=inventory_entries or len(sources),
            eligible_files=len(sources),
            skipped=dict(omitted),
            partial=bool(omitted) or bool(unsupported) or unclassified,
            ast_files=len(syntax or {}),
            limitations=[],
            unsupported_files=unsupported,
            unresolved=(
                [
                    "Chưa xác định đầy đủ vai trò từ mã/cấu hình; "
                    "bản đồ và tài liệu đã đọc vẫn được giữ."
                ]
                if unclassified
                else []
            )
            + (
                [
                    (
                        "Một số ngôn ngữ chưa có parser chuyên sâu; tổng quan chỉ dựa "
                        "trên tài liệu/cấu hình và nguồn chọn lọc."
                    )
                ]
                if unsupported
                else []
            ),
        ),
        created_at=datetime.now(UTC).isoformat(),
        limitations=limitations,
    )
