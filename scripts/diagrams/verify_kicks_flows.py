"""Source-authored public Kicks golden journeys; inspect only, never run the repo."""

import json
from contextlib import ExitStack
from pathlib import Path

from sqlalchemy import text

from smartregression.adapters.storage.architecture_store import PostgresArchitectureStore
from smartregression.composition import account_service

PROJECT = "9314016c-5197-419b-82e9-2aca3e2b720a"
SHA = "933ae6f1580c9d29aa621ff86e4c04c97506a3c6"
# Expected links were read from pinned source before this checker was written.
# They are independent of discover_system output and Gemini responses.
JOURNEYS = {
    "Đọc giỏ hàng": [
        ("frontend/src/components/pages/cart/cartService.js", 6, "axiosInstance.get('/cart')"),
        ("frontend/src/services/axiosInstance.js", 12, "return '/api'"),
        ("backend/src/app.js", 190, "app.use('/api/cart', cartRoutes)"),
        ("backend/src/routes/cartRoutes.js", 14, "router.use(protect)"),
        ("backend/src/routes/cartRoutes.js", 16, "router.get('/', getCart)"),
        ("backend/src/middlewares/auth.middleware.js", 55, "jwt.verify(token"),
        ("backend/src/controllers/cartController.js", 19, "Cart.findOne({ user: userId })"),
        ("backend/src/models/Cart.js", 70, "mongoose.model('Cart'"),
        ("backend/src/config/database.js", 8, "mongoose.connect("),
    ],
    "Đăng nhập": [
        ("frontend/src/services/authService.js", 81, "axiosInstance.post(`/auth/login`"),
        ("backend/src/app.js", 179, "app.use('/api/auth', authRoutes)"),
        ("backend/src/routes/authRoutes.js", 53, "router.post('/login', login)"),
        ("backend/src/controllers/authController.js", 284, "User.findOne({ email })"),
        ("backend/src/controllers/authController.js", 295, "user.matchPassword(password)"),
        ("backend/src/models/User.js", 177, "bcrypt.compare(enteredPassword"),
        ("backend/src/controllers/authController.js", 327, "generateToken({ id: user._id }"),
        ("backend/src/utils/jwt.js", 20, "jwt.sign(payload"),
    ],
    "Tạo liên kết thanh toán PayOS": [
        ("frontend/src/services/payosService.js", 14, "`${API_BASE_URL}/api/payos`"),
        ("frontend/src/services/payosService.js", 40, "`${this.baseURL}/create-payment-link`"),
        ("backend/src/app.js", 195, "app.use('/api/payos', payosRoutes)"),
        ("backend/src/routes/payos.routes.js", 25, "router.post('/create-payment-link', protect"),
        (
            "backend/src/controllers/payosController.js",
            117,
            "PayOSService.createPaymentLink(req.body)",
        ),
        (
            "backend/src/services/payos.service.js",
            132,
            "this.payOS.paymentRequests.create(paymentLinkData)",
        ),
    ],
}


def main():
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        with auth.store.engine.connect() as conn:
            owner = str(
                conn.execute(
                    text("SELECT owner_id FROM smartregression.web_projects WHERE id=:id"),
                    {"id": PROJECT},
                ).scalar_one()
            )
        records = PostgresArchitectureStore(auth.store.engine).sources(owner, PROJECT, SHA)
        output = {
            "commit": SHA,
            "scope": "Static source inspection; no target runtime or cloud call",
            "condition": (
                "API URL must point to the backend inspected; "
                "credentials/config and deployment are not verified"
            ),
            "journeys": {},
        }
        for title, checks in JOURNEYS.items():
            evidence = []
            for path, line, expected in checks:
                record = records[path]
                assert expected in record["source"].splitlines()[line - 1], (path, line)
                evidence.append(
                    {
                        "path": path,
                        "line": line,
                        "blob_sha": record["blob_sha"],
                        "url": f"https://github.com/PTienhocSE/Kicks-Shoes-AWS/blob/{SHA}/{path}#L{line}",
                    }
                )
            output["journeys"][title] = evidence
        root = Path(__file__).resolve().parents[2] / "var/architecture-system-20261201/product"
        (root / "flow-evidence.json").write_text(
            json.dumps(output, indent=2, ensure_ascii=False), "utf-8"
        )
        print(
            f"Verified {sum(map(len, JOURNEYS.values()))} pinned source links "
            "across 3 journeys; no runtime execution."
        )


if __name__ == "__main__":
    main()
