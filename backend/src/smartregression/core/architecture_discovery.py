"""Language-independent package boundaries plus bounded ecosystem refinements."""

import json
import re
import tomllib
from pathlib import PurePosixPath

from smartregression.contracts.architecture_system import SystemSubsystem

MANIFESTS = {
    "package.json": "JavaScript/TypeScript",
    "pyproject.toml": "Python",
    "setup.py": "Python",
    "setup.cfg": "Python",
    "pom.xml": "Java",
    "build.gradle": "Java",
    "build.gradle.kts": "Java/Kotlin",
    "go.mod": "Go",
    "cargo.toml": "Rust",
    "composer.json": "PHP",
    "gemfile": "Ruby",
    "pubspec.yaml": "Dart/Flutter",
    "package.swift": "Swift",
    "environment.yml": "Data/ML",
    "requirements.txt": "Python",
}


def in_scope(path, root):
    return not root or path == root or path.startswith(root + "/")


def supporting_source(path):
    """Examples, benchmarks, and test fixtures are not evidence of a production runtime unit."""
    parts = path.casefold().split("/")
    return (
        bool(
            set(parts)
            & {
                "tests",
                "test",
                "__tests__",
                "fixtures",
                "fixture",
                "__fixtures__",
                "mocks",
                "examples",
                "samples",
                "benchmarks",
                "benchmark",
                "testdata",
            }
        )
        or parts[-1].startswith("test_")
        or parts[-1].endswith(("_test.go", ".test.js", ".spec.ts", ".test.ts"))
    )


def package_roots(sources):
    roots = {}
    for path in sorted(sources):
        name = PurePosixPath(path).name.lower()
        ecosystem = MANIFESTS.get(name)
        if name.endswith((".csproj", ".fsproj")):
            ecosystem = ".NET"
        if ecosystem:
            root = str(PurePosixPath(path).parent)
            root = "" if root == "." else root
            roots.setdefault(root, (ecosystem, path))
    return roots


def source_priority(path, roots):
    name = PurePosixPath(path).name.lower()
    structural = (
        name in MANIFESTS
        or name.startswith(("readme", "dockerfile"))
        or name.endswith((".csproj", ".tf"))
    )
    root = max((r for r in roots if in_scope(path, r)), key=len, default="")
    return (0 if structural else 1, root, path.count("/"), path)


def discover_parts(clean, syntax, node, connect, evidence, components, edges, proofs, identity):
    roots = package_roots(clean)
    # Existing runtime detectors supply boundaries even without a manifest.
    for component in list(components.values()):
        if component.environment != "application":
            continue
        path = proofs[component.evidence_ids[0]].path
        if not any(in_scope(path, root) for root in roots):
            root = str(PurePosixPath(path).parent)
            root = "" if root == "." else root
            roots[root] = (component.technology, path)
    subsystems, java_routes = [], []
    for root, (ecosystem, manifest) in roots.items():
        owned = {
            p: s
            for p, s in clean.items()
            if in_scope(p, root)
            and not any(
                other != root and len(other) > len(root) and in_scope(p, other) for other in roots
            )
        }
        label = root.rsplit("/", 1)[-1] if root else "Dự án chính"
        kinds = []
        if ecosystem == "Python":
            config = {}
            if manifest.endswith(".toml"):
                try:
                    config = tomllib.loads(clean[manifest]).get("project", {})
                except ValueError:
                    pass
            if not isinstance(config, dict):
                config = {}
            distribution = re.sub(r"[^a-z0-9]", "", str(config.get("name", "")).lower())
            public_package = any(
                p.endswith("/__init__.py")
                and re.sub(r"[^a-z0-9]", "", PurePosixPath(p).parent.name.lower()) == distribution
                for p in owned
            )
            if distribution and public_package:
                node(
                    root + ":library",
                    "library",
                    "Thư viện " + str(config["name"])[:75],
                    "Python",
                    manifest,
                    basis="configuration",
                    role="Package Python được khai báo; API và cách dùng xem trong mã và tài liệu.",
                )
                kinds.append("library")
            if config.get("scripts"):
                node(
                    root + ":cli",
                    "cli",
                    "Lệnh dòng lệnh " + label[:65],
                    "Python console scripts",
                    manifest,
                    basis="configuration",
                    role="Điểm gọi dòng lệnh được khai báo trong project.scripts; chưa thực thi.",
                )
                kinds.append("cli")
        if manifest.endswith("package.json"):
            try:
                package = json.loads(clean[manifest])
            except ValueError:
                package = {}
            if not isinstance(package, dict):
                package = {}
            deps = package.get("dependencies", {})
            if not isinstance(deps, dict):
                deps = {}
            if "react-native" in deps or "expo" in deps:
                mobile = node(
                    root + ":mobile",
                    "mobile",
                    "Ứng dụng di động " + label[:65],
                    "Expo / React Native" if "expo" in deps else "React Native",
                    manifest,
                    basis="configuration",
                    role=(
                        "Ứng dụng mobile theo dependencies/config; các kết nối chỉ hiện "
                        "khi có bằng chứng riêng."
                    ),
                )
                # React Native is not a browser React application.
                for key, c in list(components.items()):
                    if c.category == "frontend" and any(
                        proofs[e].path in owned for e in c.evidence_ids
                    ):
                        for edge in edges.values():
                            if edge.source == key:
                                edge.source = mobile
                            if edge.target == key:
                                edge.target = mobile
                        del components[key]
                kinds.append("mobile")
            if package.get("bin"):
                node(
                    root + ":cli",
                    "cli",
                    "Công cụ dòng lệnh " + label[:65],
                    "Node.js",
                    manifest,
                    basis="configuration",
                    role="Điểm gọi được khai báo trong package.bin; chưa thực thi.",
                )
                kinds.append("cli")
            runtime = any(
                c.environment == "application"
                and c.category in {"frontend", "backend", "mobile"}
                and any(proofs[e].path in owned for e in c.evidence_ids)
                for c in components.values()
            )
            if package.get("exports") or (
                package.get("main") and not package.get("private") and not runtime
            ):
                node(
                    root + ":library",
                    "library",
                    "Package " + str(package.get("name", label))[:75],
                    "JavaScript/TypeScript",
                    manifest,
                    basis="configuration",
                    role="Package có điểm xuất công khai; không chứng minh là server chạy độc lập.",
                )
                kinds.append("library")
        if ecosystem in {"Java", "Java/Kotlin"}:
            mains = [
                p
                for p in owned
                if p.endswith((".java", ".kt"))
                and "/test/" not in p
                and (
                    "SpringBootApplication" in syntax.get(p, {}).get("annotations", [])
                    or "@SpringBootApplication" in clean.get(p, "")
                )
            ]
            if mains:
                main_src = "\n".join(clean.get(p, "") for p in mains)
                low_label = label.casefold()
                app_cat = (
                    "infrastructure"
                    if (
                        "@EnableEurekaServer" in main_src
                        or "@EnableConfigServer" in main_src
                        or "@EnableAdminServer" in main_src
                        or any(
                            k in low_label
                            for k in (
                                "gateway",
                                "discovery",
                                "eureka",
                                "config-server",
                                "admin-server",
                            )
                        )
                    )
                    else "backend"
                )
                app = node(
                    root + ":spring",
                    app_cat,
                    "Dịch vụ " + label[:75],
                    "Spring Boot",
                    mains[0],
                    role="Ứng dụng Spring Boot có entrypoint; không chạy source hoặc build.",
                )
                node(
                    root + ":spring",
                    app_cat,
                    "Dịch vụ " + label[:75],
                    "Spring Boot",
                    manifest,
                    basis="configuration",
                )
                kinds.append("service")
                for path in owned:
                    for route in syntax.get(path, {}).get("routes", []):
                        proof = evidence(path, line=route.get("line"))
                        components[app].evidence_ids = list(
                            dict.fromkeys([*components[app].evidence_ids, proof])
                        )[:12]
                        if route.get("path"):
                            java_routes.append((app, path, route))
                    if "EnableWebSecurity" in syntax.get(path, {}).get("annotations", []):
                        security = node(
                            root + ":security",
                            "security",
                            "Kiểm soát truy cập",
                            "Spring Security",
                            path,
                            role=(
                                "Cấu hình Spring Security quan sát trong mã; chưa đánh giá hiệu "
                                "quả bảo mật."
                            ),
                        )
                        connect(app, security, "Áp dụng cấu hình bảo mật", "configuration", path)
            else:
                node(
                    root + ":package",
                    "library",
                    "Package " + label[:75],
                    ecosystem,
                    manifest,
                    basis="configuration",
                    role=(
                        "Đơn vị build được khai báo; chưa đủ bằng chứng để xác định "
                        "service hoặc luồng runtime."
                    ),
                )
                kinds.append("package")
        if ecosystem in {"Go", "Rust", "PHP", "Ruby", "Dart/Flutter", "Swift", ".NET", "Data/ML"}:
            category = (
                "mobile"
                if ecosystem in {"Dart/Flutter", "Swift"}
                else "pipeline"
                if ecosystem == "Data/ML"
                else "library"
            )
            node(
                root + ":package",
                category,
                "Phần dự án " + label[:70],
                ecosystem,
                manifest,
                basis="configuration",
                role=(
                    "Ranh giới package từ manifest; chưa có parser chuyên sâu để "
                    "khẳng định luồng thực thi."
                ),
            )
            kinds.append("package")
        sid = identity("subsystem", root)
        members = [
            c
            for c in components.values()
            if c.environment == "application"
            and any(proofs[e].path in owned for e in c.evidence_ids)
        ]
        for c in members:
            c.subsystem_id = sid
            c.unit_kind = (
                "package"
                if c.category in {"library", "tooling", "documentation"}
                else "application"
                if c.category in {"frontend", "backend", "mobile", "cli"}
                else "logical"
            )
            if c.basis == "documentation":
                c.assessment = "documented"
        subsystems.append(
            SystemSubsystem(
                id=sid,
                path=root,
                label=label,
                ecosystem=ecosystem,
                project_types=sorted(set(kinds + [c.category for c in members])),
                evidence_ids=[evidence(manifest)],
                component_ids=[c.id for c in members],
            )
        )
    skill_paths = [
        p
        for p in clean
        if PurePosixPath(p).name.lower() == "skill.md" and not p.startswith((".agent/", ".agents/"))
    ]
    if skill_paths:
        # The catalog is one logical unit, not one deployed service per SKILL file.
        first = skill_paths[0]
        key = node(
            "skill-catalog",
            "tooling",
            "Bộ công cụ và quy trình",
            "Skill toolkit",
            first,
            basis="documentation",
            role=(
                "Danh mục skill mô tả nhiệm vụ và cách sử dụng; không thực thi nội dung hướng dẫn."
            ),
        )
        for path in skill_paths[1:12]:
            node(
                "skill-catalog",
                "tooling",
                "Bộ công cụ và quy trình",
                "Skill toolkit",
                path,
                basis="documentation",
            )
        components[key].assessment = "documented"
    # Link only an unambiguous literal client request to an observed Spring route.
    # A package dependency or a similarly named directory never supplies this edge.
    for path, facts in syntax.items():
        for call in facts.get("calls", []):
            if not isinstance(call.get("callee"), str):
                continue
            args = call.get("args", [])
            if not args or not isinstance(args[0], str) or not args[0].startswith("/"):
                continue
            if not re.search(
                r"(?:^fetch$|\.(?:get|post|put|patch|delete)$)", call.get("callee", "")
            ):
                continue
            targets = {(app, p, r["line"]) for app, p, r in java_routes if r["path"] == args[0]}
            if len({app for app, _, _ in targets}) != 1:
                continue
            nearest = max(
                (s for s in subsystems if in_scope(path, s.path)),
                key=lambda s: len(s.path),
                default=None,
            )
            candidates = [
                c
                for c in components.values()
                if c.category in {"frontend", "mobile"}
                and nearest
                and c.id in nearest.component_ids
            ]
            if len(candidates) != 1:
                continue
            app, controller, line = sorted(targets)[0]
            key = connect(
                candidates[0].id,
                app,
                "Gửi yêu cầu " + args[0][:60],
                "request",
                controller,
                line=line,
                protocol="HTTP",
                condition="Đường dẫn literal khớp route; chưa xác minh host hoặc triển khai.",
            )
            if key:
                edges[key].evidence_ids.append(evidence(path, line=call["line"]))
    return subsystems
