"""Tests for static inter-service interaction extraction & Semantic Passport explanation."""

from __future__ import annotations

from smartregression.adapters.architecture_renderer import native_candidate, render_native
from smartregression.core.architecture_system import discover_system

URL = "https://github.com/example/shopflow"
SHA = "a" * 40


def _shopflow_sources() -> dict[str, str]:
    return {
        "docker-compose.yml": """
services:
  api-gateway:
    build: ./api-gateway
    ports: ["8000:8000"]
    environment:
      - CART_SERVICE_URL=http://cart-service:3003
      - ORDER_SERVICE_URL=http://order-service:3004
    depends_on: [cart-service, order-service]
  cart-service:
    build: ./cart-service
    ports: ["3003:3003"]
    environment:
      - PRODUCT_SERVICE_URL=http://product-service:3002
      - REDIS_URL=redis://redis:6379
      - MOCK_CHATBOT_URL=http://mock-chatbot:9000
    depends_on: [product-service, redis, mock-chatbot]
  product-service:
    build: ./product-service
    ports: ["3002:3002"]
    environment:
      - DATABASE_URL=postgres://product-db:5432/products
    depends_on: [product-db]
  order-service:
    build: ./order-service
    ports: ["3004:3004"]
    environment:
      - CART_SERVICE_URL=http://cart-service:3003
      - RABBITMQ_URL=amqp://rabbitmq:5672
    depends_on: [cart-service, rabbitmq]
  notification-service:
    build: ./notification-service
    environment:
      - RABBITMQ_URL=amqp://rabbitmq:5672
    depends_on: [rabbitmq]
  mock-chatbot:
    image: nginx:alpine
  redis:
    image: redis:7-alpine
  product-db:
    image: postgres:16-alpine
  rabbitmq:
    image: rabbitmq:3-management
""",
        "api-gateway/package.json": '{"name":"api-gateway","dependencies":{"express":"4"}}',
        "api-gateway/src/index.js": """
const express = require('express');
const app = express();
const CART_SERVICE_URL = process.env.CART_SERVICE_URL || 'http://cart-service:3003';
app.use('/api/cart', createProxyMiddleware({ target: CART_SERVICE_URL }));
app.listen(8000);
""",
        "cart-service/package.json": (
            '{"name":"cart-service","dependencies":{"express":"4","redis":"4"}}'
        ),
        "cart-service/src/index.js": """
import { randomUUID } from 'node:crypto';
import express from 'express';
const router = express.Router();
const PRODUCT_SERVICE_URL = process.env.PRODUCT_SERVICE_URL || 'http://product-service:3002';

router.get('/carts/:userId', async (req, res) => {
  const raw = await redis.get(`cart:${req.params.userId}`);
  return res.json({ userId: req.params.userId, items: [], total: 0 });
});

async function addItemToCart(userId, productId, quantity) {
  const endpoint = new URL(`/products/${productId}`, `${PRODUCT_SERVICE_URL}/`);
  const resp = await fetch(endpoint);
  const { price, stock, name } = await resp.json();
  const payload = JSON.stringify({ productId, price, stock, name, quantity });
  await redis.setex(`cart:${userId}`, 3600, payload);
  return { price, stock, name };
}

router.delete('/carts/:userId', async (req, res) => {
  await redis.del(`cart:${req.params.userId}`);
  res.json({ deleted: true });
});

const app = express();
app.use(router);
app.listen(3003);
""",
        "product-service/package.json": (
            '{"name":"product-service","dependencies":{"express":"4","pg":"8"}}'
        ),
        "product-service/src/index.js": """
import { randomUUID } from 'node:crypto';
import amqp from 'amqplib';
import mysql from 'mysql2/promise';
import express from 'express';
const app = express();
app.get('/products/:id', async (req, res) => {
  const sql = 'SELECT id, name, price, stock FROM products WHERE id = $1';
  const rows = await db.query(sql, [req.params.id]);
  res.json({ id: req.params.id, name: 'Shoes', price: 120, stock: 5 });
});
app.listen(3002);
""",
        "order-service/requirements.txt": "fastapi==0.115.0\nhttpx==0.27.0\npika==1.3.2\n",
        "order-service/app/main.py": """
import os
import httpx
from fastapi import FastAPI

app = FastAPI()
CART_SERVICE_URL = os.getenv("CART_SERVICE_URL", "http://cart-service:3003")
ORDER_CREATED_ROUTING_KEY = "order.created"

@app.post("/orders")
async def create_order(user_id: str):
    resp = await httpx.get(f"{CART_SERVICE_URL}/carts/{user_id}")
    cart = resp.json()
    items = cart["items"]
    total = cart.get("total", 0)
    await httpx.delete(f"{CART_SERVICE_URL}/carts/{user_id}")
    channel.basic_publish(
        exchange="", routing_key=ORDER_CREATED_ROUTING_KEY, body={"orderId": 1, "total": total}
    )
    return {"order_id": 1, "items": items, "total": total}
""",
        "notification-service/requirements.txt": "fastapi==0.115.0\npika==1.3.2\n",
        "notification-service/app/worker.py": """
def start_consumer(channel):
    channel.basic_consume(queue="order.created", on_message_callback=handle_order)
""",
    }


def test_static_interactions_extract_http_redis_sql_proxy_and_mq():
    doc = discover_system(URL, SHA, _shopflow_sources())
    comp_by_label = {c.label: c for c in doc.components if c.environment == "application"}
    assert "cart-service" in comp_by_label
    assert "product-service" in comp_by_label
    assert "order-service" in comp_by_label

    cart = comp_by_label["cart-service"]
    assert "GET /carts/:userId" in cart.exposed_endpoints
    assert "DELETE /carts/:userId" in cart.exposed_endpoints

    def _edge(src_label: str, tgt_label: str):
        src_id = comp_by_label[src_label].id
        tgt_id = comp_by_label[tgt_label].id
        return next(
            (e for e in doc.relationships if e.source == src_id and e.target == tgt_id),
            None,
        )

    # URL constructed via `new URL('/products/${productId}', ...)` is resolved cleanly
    cart_to_product = _edge("cart-service", "product-service")
    assert cart_to_product is not None
    assert cart_to_product.interactions
    first_ix = cart_to_product.interactions[0]
    assert first_ix.operation == "GET"
    assert first_ix.target == "/products/:productId"
    assert {"price", "stock", "name"} <= set(first_ix.fields_read)
    assert "(URL động)" not in first_ix.summary

    cart_to_redis = _edge("cart-service", "redis")
    assert cart_to_redis is not None
    assert cart_to_redis.interactions
    assert cart_to_redis.interactions[0].operation == "REDIS"
    assert "cart:*" in cart_to_redis.interactions[0].summary

    order_to_cart = _edge("order-service", "cart-service")
    assert order_to_cart is not None
    ops = {ix.operation for ix in order_to_cart.interactions}
    assert "GET" in ops
    assert "DELETE" in ops
    get_ix = next(ix for ix in order_to_cart.interactions if ix.operation == "GET")
    assert {"items", "total"} <= set(get_ix.fields_read)

    # RabbitMQ routing key resolved from uppercase constant ORDER_CREATED_ROUTING_KEY
    order_to_mq = _edge("order-service", "rabbitmq")
    assert order_to_mq is not None
    assert order_to_mq.interactions
    assert "order.created" in order_to_mq.interactions[0].summary

    gw_to_cart = _edge("api-gateway", "cart-service")
    assert gw_to_cart is not None
    assert gw_to_cart.interactions
    assert gw_to_cart.interactions[0].operation == "PROXY"
    assert "/api/cart" in gw_to_cart.interactions[0].target

    # SQL ignores JS `import ... from 'node:crypto' / 'amqplib' / 'mysql2'`
    product_to_db = _edge("product-service", "product-db")
    assert product_to_db is not None
    assert product_to_db.interactions
    db_summary = product_to_db.interactions[0].summary
    assert "products" in db_summary
    assert "node" not in db_summary
    assert "amqplib" not in db_summary
    assert "mysql2" not in db_summary


def test_native_candidate_and_renderer_explanation_are_clean_and_omit_unverified():
    doc = discover_system(URL, SHA, _shopflow_sources())
    cand, _ = native_candidate(doc, view="overview")
    cart_node = next(c for c in cand["components"] if c["label"] == "cart-service")
    explanation = cart_node["explanation"]

    # Clean headings, no duplicate API list, no speculative Compose-only fallback
    assert "API cung cấp" not in explanation
    assert "chưa xác minh" not in explanation.lower()
    assert "(URL động)" not in explanation
    assert "mock-chatbot" not in explanation
    assert "Gọi ra ngoài:" in explanation
    assert "product-service" in explanation
    assert "price, stock, name" in explanation
    assert "redis" in explanation
    assert "Được gọi từ service khác:" in explanation
    assert "order-service" in explanation
    assert "GET /carts/:user_id" in explanation
    assert "DELETE /carts/:user_id" in explanation

    rendered = render_native(doc, view="overview")
    html = rendered["html"]
    assert "#btn-focus-copy,#route-probe-copy{display:none!important}" in html
    assert "syncDirectPassportReach" in html
    assert "KẾT NỐI TRỰC TIẾP" in html
