"""Unit tests for generic microservice DB/MQ discovery, compose env refs, and C4 collapsing."""

from types import SimpleNamespace

from smartregression.adapters.architecture_renderer import _collapse_to_c4_containers
from smartregression.contracts.architecture_system import SystemRelationship
from smartregression.core.architecture_services import (
    _compose_category,
    _extract_compose_env_refs,
)
from smartregression.core.architecture_system import discover_system

URL = "https://github.com/example/generic-shop"
SHA = "a" * 40


def test_compose_category_detects_custom_build_databases_caches_gateways_and_brokers():
    assert _compose_category("mongodb", "mongo/", {}) == ("database", "MongoDB")
    assert _compose_category("mysql-primary", "mysql/", {}) == ("database", "MySQL")
    assert _compose_category("orders-db", "", {}, "postgres:16-alpine") == (
        "database",
        "PostgreSQL",
    )
    assert _compose_category("session-cache", "", {}, "redis:7") == ("database", "Redis Cache")
    assert _compose_category("edge-alb", "", {}, "nginx:alpine") == ("infrastructure", "Nginx")
    assert _compose_category("public-alb", "", {}, "") == ("infrastructure", "ALB / Load Balancer")
    assert _compose_category("rabbitmq", "", {}, "rabbitmq:3-management") == (
        "messaging",
        "RabbitMQ",
    )
    assert _compose_category("event-bus", "", {}, "confluentinc/cp-kafka:7.6") == (
        "messaging",
        "Kafka",
    )
    assert _compose_category("dispatch", "dispatch/", {}) == ("worker", "Docker service")
    assert _compose_category("web", "web/", {"web/Dockerfile": "FROM nginx:1.25\n"}) == (
        "frontend",
        "Nginx",
    )


def test_extract_compose_env_refs_supports_dict_and_list_formats():
    service_names = {"cart", "user", "mongodb", "rabbitmq", "payment", "dispatch"}
    env_list = [
        "CART_HOST=cart",
        "USER_URL=http://user:8080",
        "AMQP_HOST=amqp://guest:guest@rabbitmq:5672",
        "NODE_ENV=production",
    ]
    refs = _extract_compose_env_refs({"environment": env_list}, service_names, "payment")
    assert set(refs) == {"cart", "user", "rabbitmq"}

    env_dict = {
        "MONGO_URL": "mongodb://mongodb:27017/catalogue",
        "SELF_HOST": "payment",
    }
    refs_dict = _extract_compose_env_refs({"environment": env_dict}, service_names, "payment")
    assert refs_dict == ["mongodb"]


def test_discover_system_promotes_compose_databases_caches_nginx_queues_and_flows():
    files = {
        "docker-compose.yml": """
services:
  web:
    build: ./web
    ports: ["8080:8080"]
    depends_on:
      - catalogue
      - payment
  catalogue:
    build: ./catalogue
    environment:
      - MONGO_URL=mongodb://mongodb:27017/catalogue
    depends_on:
      - mongodb
  cart:
    build: ./cart
    environment:
      - REDIS_HOST=redis
    depends_on:
      - redis
  payment:
    build: ./payment
    environment:
      AMQP_HOST: rabbitmq
    depends_on:
      - rabbitmq
  dispatch:
    build: ./dispatch
    depends_on:
      - rabbitmq
  mongodb:
    build: ./mongo
  redis:
    image: redis:7-alpine
  rabbitmq:
    image: rabbitmq:3-management
""",
        "web/Dockerfile": "FROM nginx:1.25-alpine\n",
        "web/default.conf.template": (
            "location /api/cart/ { proxy_pass http://cart:8080/; }\n"
            "location /api/catalogue/ { proxy_pass http://catalogue:8080/; }\n"
        ),
        "catalogue/package.json": '{"name":"catalogue","dependencies":{"express":"4.18.0"}}',
        "catalogue/server.js": "const express = require('express'); express().listen(8080);",
        "cart/package.json": '{"name":"cart","dependencies":{"express":"4.18.0"}}',
        "cart/server.js": "const express = require('express'); express().listen(8080);",
        "payment/requirements.txt": "fastapi==0.111.0\n",
        "payment/main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
        "dispatch/go.mod": "module dispatch\n\ngo 1.22\n",
        "dispatch/main.go": "package main\nfunc main() {}\n",
        "mongo/Dockerfile": "FROM mongo:7\n",
    }
    doc = discover_system(URL, SHA, files)
    overview = next(v for v in doc.views if v.id == "overview")
    ov_comps = {c.label.lower(): c for c in doc.components if c.id in set(overview.component_ids)}

    assert ov_comps["web"].technology == "Nginx"
    assert ov_comps["mongodb"].category == "database"
    assert ov_comps["mongodb"].technology == "MongoDB"
    assert ov_comps["redis"].category == "database"
    assert ov_comps["redis"].technology == "Redis Cache"
    assert ov_comps["rabbitmq"].category == "messaging"
    assert ov_comps["rabbitmq"].technology == "RabbitMQ"

    ov_edges = {
        (
            next(c.label.lower() for c in doc.components if c.id == e.source),
            next(c.label.lower() for c in doc.components if c.id == e.target),
            e.kind,
        )
        for e in doc.relationships
        if e.id in set(overview.relationship_ids)
    }
    assert ("web", "cart", "request") in ov_edges
    assert ("cart", "redis", "storage") in ov_edges
    assert ("catalogue", "mongodb", "storage") in ov_edges
    assert ("payment", "rabbitmq", "message") in ov_edges
    assert ("rabbitmq", "dispatch", "message") in ov_edges

    flow_labels = [f.label for f in doc.flows]
    assert any("Nginx" in lbl and "cart" in lbl and "Cache redis" in lbl for lbl in flow_labels)
    assert any(
        "Nginx" in lbl and "payment" in lbl and "Event Bus rabbitmq" in lbl and "dispatch" in lbl
        for lbl in flow_labels
    )


def test_c4_collapse_preserves_named_docker_services_and_databases():
    nodes = [
        SimpleNamespace(id="n-web", label="web", category="frontend", technology="Docker service"),
        SimpleNamespace(id="n-cat", label="catalogue", category="backend", technology="Express"),
        SimpleNamespace(id="n-cart", label="cart", category="backend", technology="Express"),
        SimpleNamespace(
            id="n-mongo", label="mongodb", category="backend", technology="Docker service"
        ),
        SimpleNamespace(
            id="n-ship", label="shipping", category="backend", technology="Docker service"
        ),
    ]
    links = [
        SystemRelationship(
            id="e1",
            source="n-web",
            target="n-cat",
            kind="request",
            label="call",
            evidence_ids=["ev1"],
        ),
        SystemRelationship(
            id="e2",
            source="n-cat",
            target="n-mongo",
            kind="storage",
            label="db",
            evidence_ids=["ev1"],
        ),
        SystemRelationship(
            id="e3",
            source="n-web",
            target="n-ship",
            kind="request",
            label="ship",
            evidence_ids=["ev1"],
        ),
    ]
    kept, rerouted, _ = _collapse_to_c4_containers(nodes, links)
    kept_labels = {n.label for n in kept}
    assert kept_labels == {"web", "catalogue", "cart", "mongodb", "shipping"}
    pairs = {(e.source, e.target) for e in rerouted}
    assert ("n-cat", "n-mongo") in pairs
    assert ("n-cat", "n-cart") not in pairs


def test_c4_collapse_still_folds_generic_compose_duplicates_and_logical_modules():
    nodes = [
        SimpleNamespace(id="n-fe", label="frontend", category="frontend", technology="React"),
        SimpleNamespace(
            id="n-fe-dup", label="frontend", category="frontend", technology="Docker service"
        ),
        SimpleNamespace(id="n-be", label="backend", category="backend", technology="FastAPI"),
        SimpleNamespace(
            id="n-be-dup", label="backend", category="backend", technology="Docker service"
        ),
        SimpleNamespace(id="n-mod", label="auth", category="backend", technology="Logical module"),
        SimpleNamespace(
            id="n-db", label="PostgreSQL", category="database", technology="PostgreSQL"
        ),
    ]
    links = [
        SystemRelationship(
            id="e1",
            source="n-fe",
            target="n-mod",
            kind="request",
            label="API",
            evidence_ids=["ev1"],
        ),
        SystemRelationship(
            id="e2",
            source="n-mod",
            target="n-db",
            kind="storage",
            label="SQL",
            evidence_ids=["ev1"],
        ),
    ]
    kept, rerouted, child_counts = _collapse_to_c4_containers(nodes, links)
    kept_ids = {n.id for n in kept}
    assert kept_ids == {"n-fe", "n-be", "n-db"}
    assert child_counts == {"n-be": 1}
    assert {(e.source, e.target) for e in rerouted} == {("n-fe", "n-be"), ("n-be", "n-db")}


def test_reconcile_deduplicates_multi_compose_shared_cache_and_language_services():
    files = {
        "docker-compose.yaml": """
services:
  web:
    build: ./web
    depends_on: [cart, user, shipping]
  cart:
    build: ./cart
    depends_on: [redis]
  user:
    build: ./user
    depends_on: [redis]
  shipping:
    build: ./shipping
    depends_on: [mysql]
  dispatch:
    build: ./dispatch
    depends_on: [rabbitmq]
  redis:
    image: redis:7-alpine
  mysql:
    build: ./mysql
  rabbitmq:
    image: rabbitmq:3-management
""",
        "dispatch/docker-compose.yaml": """
services:
  dispatch:
    build: .
    depends_on: [rabbitmq]
  rabbitmq:
    image: rabbitmq:3-management
""",
        "web/Dockerfile": "FROM nginx:1.25\n",
        "cart/package.json": '{"name":"cart","dependencies":{"express":"4.18.0","redis":"4.0.0"}}',
        "cart/server.js": (
            "const express = require('express');\n"
            "const { createClient } = require('redis');\n"
            "createClient(); express().listen(8080);\n"
        ),
        "user/package.json": '{"name":"user","dependencies":{"express":"4.18.0","redis":"4.0.0"}}',
        "user/server.js": (
            "const express = require('express');\n"
            "const { createClient } = require('redis');\n"
            "createClient(); express().listen(8080);\n"
        ),
        "shipping/pom.xml": (
            "<project><dependencies><dependency>"
            "<artifactId>spring-boot-starter-web</artifactId>"
            "</dependency></dependencies></project>"
        ),
        "shipping/src/main/java/App.java": (
            "import org.springframework.boot.autoconfigure.SpringBootApplication;\n"
            "@SpringBootApplication public class App { public static void main(String[] a){} }"
        ),
        "dispatch/go.mod": "module dispatch\n\ngo 1.22\n",
        "dispatch/main.go": "package main\nfunc main() {}\n",
        "mysql/Dockerfile": "FROM mysql:8\n",
    }
    doc = discover_system(URL, SHA, files)
    overview = next(v for v in doc.views if v.id == "overview")
    ov_comps = [c for c in doc.components if c.id in set(overview.component_ids)]

    # Zero duplicate labels in Overview
    norm_labels = [c.label.strip().casefold() for c in ov_comps]
    assert len(norm_labels) == len(set(norm_labels))

    # Exactly 1 dispatch (merged across root + dispatch/docker-compose.yaml)
    dispatches = [c for c in ov_comps if c.label.casefold() == "dispatch"]
    assert len(dispatches) == 1

    # Exactly 1 redis (code-detected Redis merged into Compose Redis Cache)
    redises = [c for c in ov_comps if "redis" in c.technology.casefold()]
    assert len(redises) == 1
    assert redises[0].label.casefold() == "redis"

    # Exactly 1 shipping upgraded from Docker service to Spring Boot
    shippings = [c for c in ov_comps if "shipping" in c.label.casefold()]
    assert len(shippings) == 1
    assert shippings[0].label == "shipping"
    assert shippings[0].technology in {"Java", "Spring Boot"}


def test_reconcile_disambiguates_genuinely_separate_stores_by_caller():
    files = {
        "docker-compose.yml": """
services:
  orders:
    build: ./orders
  payments:
    build: ./payments
""",
        "orders/package.json": (
            '{"name":"orders","dependencies":{"express":"4.18.0","mongoose":"8.0.0"}}'
        ),
        "orders/server.js": (
            "const express = require('express');\n"
            "const mongoose = require('mongoose');\n"
            "mongoose.connect('mongodb://orders-db/orders');\n"
            "express().listen(8081);\n"
        ),
        "payments/package.json": (
            '{"name":"payments","dependencies":{"express":"4.18.0","mongoose":"8.0.0"}}'
        ),
        "payments/server.js": (
            "const express = require('express');\n"
            "const mongoose = require('mongoose');\n"
            "mongoose.connect('mongodb://payments-db/payments');\n"
            "express().listen(8082);\n"
        ),
    }
    doc = discover_system(URL, SHA, files)
    overview = next(v for v in doc.views if v.id == "overview")
    ov_comps = [c for c in doc.components if c.id in set(overview.component_ids)]
    mongos = [c for c in ov_comps if c.technology == "MongoDB"]
    assert len(mongos) == 2
    mongo_labels = {c.label for c in mongos}
    assert mongo_labels == {"MongoDB · orders", "MongoDB · payments"}


def test_discover_inter_service_http_rest_grpc_and_async_pub_sub():
    files = {
        "docker-compose.yml": """
services:
  web:
    build: ./web
    depends_on: [payment, cart, shipping]
  payment:
    build: ./payment
    depends_on: [rabbitmq]
  cart:
    build: ./cart
  catalogue:
    build: ./catalogue
  shipping:
    build: ./shipping
  dispatch:
    build: ./dispatch
    depends_on: [rabbitmq]
  rabbitmq:
    image: rabbitmq:3-management
""",
        "web/Dockerfile": "FROM nginx:1.25\n",
        "payment/requirements.txt": "flask==3.0\nrequests==2.32\npika==1.3\n",
        "payment/payment.py": (
            "import os, requests\n"
            "CART = os.getenv('CART_HOST', 'cart')\n"
            "requests.get(f'http://{CART}:8080/cart')\n"
            "channel.basic_publish(exchange='orders', body=b'ok')\n"
        ),
        "cart/package.json": '{"name":"cart","dependencies":{"express":"4.18.0"}}',
        "cart/server.js": (
            "const express = require('express');\n"
            "const catalogueHost = process.env.CATALOGUE_HOST || 'catalogue';\n"
            "fetch('http://' + catalogueHost + ':8080/product/1');\n"
            "express().listen(8080);\n"
        ),
        "catalogue/package.json": '{"name":"catalogue","dependencies":{"express":"4.18.0"}}',
        "catalogue/server.js": "const express = require('express'); express().listen(8080);",
        "shipping/go.mod": "module shipping\n\ngo 1.22\n",
        "shipping/main.go": (
            "package main\n"
            'import "google.golang.org/grpc"\n'
            'func main() { grpc.Dial("cart:50051") }\n'
        ),
        "dispatch/go.mod": "module dispatch\n\ngo 1.22\n",
        "dispatch/main.go": (
            "package main\n"
            'func main() { ch.Consume("orders", "", true, false, false, false, nil) }\n'
        ),
    }
    doc = discover_system(URL, SHA, files)
    overview = next(v for v in doc.views if v.id == "overview")
    by_id = {c.id: c.label.lower() for c in doc.components}
    ov_rels = {
        (by_id[e.source], by_id[e.target]): (e.label, e.protocol, e.kind)
        for e in doc.relationships
        if e.id in set(overview.relationship_ids)
    }

    assert ov_rels[("payment", "cart")] == ("HTTP/REST → cart", "HTTP/REST", "request")
    assert ov_rels[("cart", "catalogue")] == ("HTTP/REST → catalogue", "HTTP/REST", "request")
    assert ov_rels[("shipping", "cart")] == ("gRPC → cart", "gRPC", "request")
    assert ov_rels[("payment", "rabbitmq")] == (
        "Async Pub (AMQP)",
        "Async AMQP (Producer)",
        "message",
    )
    assert ov_rels[("rabbitmq", "dispatch")] == (
        "Async Sub (AMQP)",
        "Async AMQP (Consumer)",
        "message",
    )


def test_universal_language_detection_and_card_sublabels():
    from smartregression.adapters.architecture_renderer import native_candidate

    files = {
        "docker-compose.yml": """
services:
  web:
    build: ./web
    depends_on: [cart, payment, shipping, dispatch, mailer]
  cart:
    build: ./cart
  payment:
    build: ./payment
  shipping:
    build: ./shipping
  dispatch:
    build: ./dispatch
  mailer:
    build: ./mailer
""",
        "web/Dockerfile": "FROM nginx:1.25\n",
        "web/static/app.js": "console.log('ui');\n",
        "cart/package.json": '{"name":"cart","dependencies":{"express":"4.18.0"}}',
        "cart/server.js": "const express = require('express'); express().listen(8080);",
        "payment/requirements.txt": "flask==3.0\n",
        "payment/app.py": "from flask import Flask\napp = Flask(__name__)\n",
        "shipping/pom.xml": "<project><artifactId>shipping</artifactId></project>",
        "shipping/src/main/java/App.java": "public class App {}",
        "dispatch/Dockerfile": "FROM golang:1.22-alpine\n",
        "dispatch/main.go": "package main\nfunc main() {}\n",
        "mailer/Dockerfile": "FROM rust:1.78\n",
        "mailer/src/main.rs": "fn main() {}\n",
    }
    doc = discover_system(URL, SHA, files)
    candidate, _ = native_candidate(doc, "overview")
    sublabels = {c["label"]: c["sublabel"] for c in candidate["components"]}

    assert sublabels["cart"] == "JS · Express"
    assert sublabels["payment"] == "Python · Flask"
    assert sublabels["shipping"] == "Java"
    assert sublabels["dispatch"] == "Go"
    assert sublabels["mailer"] == "Rust"
    assert sublabels["web"] == "Nginx · JS"


def test_spring_cloud_image_compose_gateway_lb_kafka_and_mysql_discovery():
    files = {
        "docker-compose.yaml": """
services:
  broker:
    image: confluentinc/cp-kafka:7.0.1
  api-gateway:
    image: api-gateway:3.0
  order-service:
    image: order-service:3.0
    depends_on: [api-gateway]
  inventory-service:
    image: inventory-service:3.0
    depends_on: [api-gateway]
  notification-service:
    image: notification-service:3.0
    depends_on: [broker]
""",
        "api-gateway/pom.xml": "<project><artifactId>api-gateway</artifactId></project>",
        "api-gateway/src/main/java/ApiGatewayApp.java": (
            "@SpringBootApplication public class ApiGatewayApp {}"
        ),
        "api-gateway/src/main/resources/application.properties": (
            "spring.cloud.gateway.routes[0].uri=lb://order-service\n"
            "spring.cloud.gateway.routes[1].uri=lb://inventory-service\n"
        ),
        "order-service/pom.xml": (
            "<project><dependencies><dependency>"
            "<artifactId>mysql-connector-j</artifactId>"
            "</dependency></dependencies></project>"
        ),
        "order-service/src/main/java/OrderApp.java": (
            "@SpringBootApplication public class OrderApp {}"
        ),
        "order-service/src/main/java/OrderService.java": (
            "import org.springframework.kafka.core.KafkaTemplate;\n"
            "import org.springframework.web.reactive.function.client.WebClient;\n"
            "class OrderService {\n"
            "  KafkaTemplate<String, String> kt;\n"
            "  void run(WebClient.Builder b) {\n"
            '    b.build().get().uri("http://inventory-service/api/inventory");\n'
            "  }\n"
            "}\n"
        ),
        "inventory-service/pom.xml": (
            "<project><dependencies><dependency>"
            "<artifactId>mysql-connector-j</artifactId>"
            "</dependency></dependencies></project>"
        ),
        "inventory-service/src/main/java/InventoryApp.java": (
            "@SpringBootApplication public class InventoryApp {}"
        ),
        "notification-service/pom.xml": (
            "<project><artifactId>notification-service</artifactId></project>"
        ),
        "notification-service/src/main/java/NotifApp.java": (
            "@SpringBootApplication public class NotifApp {\n"
            '  @KafkaListener(topics = "orders") void onOrder() {}\n'
            "}\n"
        ),
    }
    doc = discover_system(URL, SHA, files)
    overview = next(v for v in doc.views if v.id == "overview")
    by_id = {c.id: c.label.lower() for c in doc.components}
    ov_rels = {
        (by_id[e.source], by_id[e.target]): (e.label, e.protocol, e.kind)
        for e in doc.relationships
        if e.id in set(overview.relationship_ids)
    }

    assert ov_rels[("api-gateway", "order-service")][1] == "HTTP Proxy"
    assert ov_rels[("api-gateway", "inventory-service")][1] == "HTTP Proxy"
    assert ("order-service", "api-gateway") not in ov_rels
    assert ov_rels[("order-service", "inventory-service")][1] == "HTTP/REST"
    assert ov_rels[("order-service", "broker")] == (
        "Async Pub (Kafka)",
        "Async Kafka (Producer)",
        "message",
    )
    assert ov_rels[("broker", "notification-service")] == (
        "Async Sub (Kafka)",
        "Async Kafka (Consumer)",
        "message",
    )
    assert ov_rels[("order-service", "mysql")][2] == "storage"
    assert ov_rels[("inventory-service", "mysql")][2] == "storage"
