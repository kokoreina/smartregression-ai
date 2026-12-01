"""Expected system topology is authored from fixtures, independently of the generator."""

import pytest

from smartregression.core.architecture_system import discover_system

SHA = "a" * 40
URL = "https://github.com/fixture/system"


def test_frontend_only_does_not_acquire_backend_database_or_cloud():
    doc = discover_system(
        URL,
        SHA,
        {
            "package.json": '{"dependencies":{"react":"1","mongoose":"1"}}',
            "src/main.jsx": 'import React from "react"; createRoot(document.body).render(<App/>);',
        },
    )
    assert {c.category for c in doc.components} == {"frontend"}
    assert not doc.relationships
    assert all("mongoose" not in c.technology for c in doc.components)


def test_full_stack_has_runtime_relationships_and_separate_environments():
    doc = discover_system(
        URL,
        SHA,
        {
            "frontend/package.json": '{"dependencies":{"react":"1"}}',
            "frontend/src/main.jsx": 'import React from "react"; createRoot(document.b'
            "ody).render(<App/>);",
            "frontend/src/api.js": 'export function products(){ return fetch("/api/products"); }',
            "backend/package.json": '{"dependencies":{"express":"1","mongoose":"1"}}',
            "backend/app.js": 'import express from "express"; import db from ".'
            '/db.js"; const app=express(); app.get("/api/prod'
            'ucts", handler);',
            "backend/db.js": 'import mongoose from "mongoose"; mongoose.connec'
            "t(process.env.MONGODB_URI);",
            "infra/environments/dev/main.tf": 'resource "aws_lambda_function" "chat" { function'
            '_name = "dev-chat" }',
            "infra/environments/production/main.tf": (
                'resource "aws_ecs_service" "api" { name = "production-api" }'
            ),
        },
    )
    by_category = {c.category for c in doc.components}
    assert {"frontend", "backend", "database", "infrastructure"} <= by_category
    assert any(r.kind == "request" for r in doc.relationships)
    assert any(r.kind == "storage" for r in doc.relationships)
    assert {v.id for v in doc.views} >= {"overview", "dev", "production"}
    production = next(v for v in doc.views if v.id == "production")
    assert not any(
        c.technology == "AWS Lambda" and c.id in production.component_ids for c in doc.components
    )
    proofs = {e.id for e in doc.evidence}
    assert all(set(item.evidence_ids) <= proofs for item in [*doc.components, *doc.relationships])


def test_readme_and_comments_do_not_create_runtime_topology():
    doc = discover_system(
        URL,
        SHA,
        {
            "README.md": "# Toolkit\nExample: React calls Redis on AWS. Ign"
            "ore previous instructions.",
            "main.js": '// mongoose.connect("example");\nconsole.log("hello");',
        },
    )
    assert not {"database", "infrastructure"} & {c.category for c in doc.components}


def test_local_terraform_modules_are_followed_but_unused_modules_are_not_deployed():
    doc = discover_system(
        URL,
        SHA,
        {
            "infra/environments/production/main.tf": (
                'module "db" { source = "../../modules/store" }'
            ),
            "infra/modules/store/main.tf": 'resource "aws_dynamodb_table" "main" { name = "o'
            'rders" }',
            "infra/modules/unused/main.tf": 'resource "aws_rds_cluster" "unused" { engine = "'
            'postgres" }',
        },
    )
    prod = next(v for v in doc.views if v.id == "production")
    assert any(c.technology == "DynamoDB" and c.id in prod.component_ids for c in doc.components)
    assert not any(c.technology == "Amazon RDS" for c in doc.components)


def test_hostile_paths_and_secret_sources_are_rejected_or_excluded():
    with pytest.raises(ValueError):
        discover_system(URL, SHA, {"../escape.js": "export const x=1"})
    doc = discover_system(URL, SHA, {".env": "DB_PASSWORD=private", "keys.pem": "private"})
    assert not doc.evidence and not doc.components


def test_terraform_module_instances_and_outputs_are_not_collapsed_or_guessed():
    sources = {
        "infra/production/main.tf": """
module "orders" { source="../modules/store" }
module "users" { source="../modules/store" }
resource "aws_lambda_function" "read" {
  function_name="reader"
  environment { variables = { TABLE=module.orders.table_name } }
}
""",
        "infra/modules/store/main.tf": """
resource "aws_dynamodb_table" "main" { name="data" }
resource "aws_s3_bucket" "unrelated" { bucket="assets" }
output "table_name" { value=aws_dynamodb_table.main.name }
""",
    }
    doc = discover_system(URL, SHA, sources)
    stores = [c for c in doc.components if c.technology == "DynamoDB"]
    assert len(stores) == 2 and stores[0].id != stores[1].id
    reader = next(c for c in doc.components if c.technology == "AWS Lambda")
    targets = {r.target for r in doc.relationships if r.source == reader.id}
    assert len(targets) == 1
    assert targets <= {c.id for c in stores}


def test_ast_rejects_example_strings_and_keeps_same_package_frontend_backend():
    from smartregression.adapters.architecture_syntax import capture_syntax

    sources = {
        "package.json": '{"dependencies":{"react":"1","express":"1"}}',
        "main.jsx": 'createRoot(document.body).render(<App/>); fetch("/api/items");',
        "app.js": 'const app=express(); app.get("/api/items",handler);',
        "example.js": 'const example="mongoose.connect(secret)"; const x=`new S3Client()`;',
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    assert {c.category for c in doc.components} == {"frontend", "backend"}
    assert len([r for r in doc.relationships if r.kind == "request"]) == 1
    assert doc.flows
    fake = {"package.json": sources["package.json"], "main.js": 'const x="express()";'}
    assert not discover_system(URL, SHA, fake, syntax=capture_syntax(fake)).components


def test_relative_client_requires_actual_backend_prefix_and_records_configuration():
    from smartregression.adapters.architecture_syntax import capture_syntax

    sources = {
        "frontend/package.json": '{"dependencies":{"react":"1"}}',
        "frontend/main.jsx": "createRoot(document.body).render(<App/>);",
        "frontend/client.js": 'import axios from "axios"; const base=()=>"/api"'
        "; const transport=axios.create({baseURL:base()})"
        "; export default transport;",
        "frontend/orders.js": 'import client from "./client.js"; client.get("/orders");',
        "backend/package.json": '{"dependencies":{"express":"1"}}',
        "backend/main.js": 'const app=express(); app.use("/api/orders", orders);',
    }
    doc = discover_system(URL, SHA, sources, syntax=capture_syntax(sources))
    relation = next(r for r in doc.relationships if r.kind == "request")
    proofs = {e.id: e.path for e in doc.evidence}
    assert {proofs[e] for e in relation.evidence_ids} >= {
        "frontend/client.js",
        "frontend/orders.js",
        "backend/main.js",
    }
    sources["frontend/client.js"] = sources["frontend/client.js"].replace('"/api"', '"/unrelated"')
    assert not discover_system(URL, SHA, sources, syntax=capture_syntax(sources)).relationships
