================================================================================
                        SMARTREGRESSION AI — README.TXT
     Hệ thống Phân tích Ảnh hưởng Thay đổi Mã nguồn và Chọn Kiểm thử Hồi quy
                        Dựa trên LLM và RAG (Capstone 1 — C1SE.26)
================================================================================

1. GIỚI THIỆU DỰ ÁN
--------------------------------------------------------------------------------
SmartRegression AI là hệ thống web phân tích ảnh hưởng thay đổi mã nguồn (Change
Impact Analysis) và chọn tập kiểm thử hồi quy hiện có (Regression Test Selection)
cho các kho lưu trữ GitHub.

Các tính năng chính của hệ thống:
- Kiến trúc hệ thống (Architecture): Tự động phân tích mã nguồn tĩnh, nhận diện
  các service/module và luồng giao tiếp giữa các thành phần (HTTP, Database,
  Queue, Proxy), hiển thị bằng trình xem sơ đồ Archify trực quan (hỗ trợ chế độ
  trình chiếu độ tương phản cao và chế độ toàn màn hình).
- Cấu trúc mã nguồn (Structure): Duyệt cây thư mục, đọc mã nguồn an toàn theo
  từng phiên bản commit mà không thực thi mã nguồn của dự án đầu vào.
- Thay đổi & Ảnh hưởng (Changes & Impact):
  * Góc nhìn Tổng quát theo Service: Gom nhóm thay đổi theo từng Service, phân
    tích ảnh hưởng chéo liên service (API endpoint, Queue, Database, import chéo).
  * Góc nhìn Chi tiết theo File: So sánh Code Change, Code Diff có che thông tin
    nhạy cảm, phân loại ngữ nghĩa 3 mức (Hình thức / Log-Debug / Logic thật),
    tìm ảnh hưởng trực tiếp & nhiều bước theo đồ thị phụ thuộc AST (Python,
    JavaScript/TypeScript), xếp ưu tiên (Cao / Trung bình / Thấp), phát hiện
    Cầu nối Hub, Đứt mạch Bước 1, trích bằng chứng ±3 dòng và gợi ý lệnh chạy
    kiểm thử hồi quy ưu tiên.
- Trợ lý AI & Giải thích tự động: Hỗ trợ giải thích kiến trúc, giải thích ảnh
  hưởng theo file/service và hỏi đáp về dự án có trích dẫn bằng chứng; có cơ chế
  kiểm soát quota, che mật khẩu/secret và lưu cache dùng chung cho nhóm.
- Cộng tác nhóm & Đồng bộ GitHub: Quản lý thành viên, chia vùng thư mục phụ
  trách (watch paths), cảnh báo thành viên bị ảnh hưởng (kể cả ảnh hưởng chéo
  liên service) và xác nhận 2 chiều.

Công nghệ sử dụng:
- Backend : Python 3.14, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic,
            Tree-sitter (JavaScript/TypeScript/Java), Python AST.
- Frontend: React 19, TypeScript 5.9, Vite 7, React Router 7, React Flow, Dagre.
- Database: PostgreSQL 17.
- AI / LLM: NVIDIA NIM (mặc định: nvidia/nemotron-3.5-lightning-30b-a3b), có hỗ
            trợ tùy chọn Google Gemini.
- Triển khai: Docker / Docker Compose, Caddy (local HTTPS), Terraform + AWS.


2. CẤU TRÚC THƯ MỤC MÃ NGUỒN
--------------------------------------------------------------------------------
smartregression-ai/
|-- readme.txt                 Hướng dẫn cài đặt, cấu hình và chạy chương trình
|-- README.md                  Tài liệu tổng quan dự án (Markdown)
|-- pyproject.toml             Khai báo gói Python, thư viện phụ thuộc và ruff/pytest
|-- uv.lock                    File khóa phiên bản thư viện Python (uv)
|-- alembic.ini                Cấu hình migration cơ sở dữ liệu (Alembic)
|-- .env.example               Mẫu biến môi trường chung
|-- backend/
|   |-- .env.example           Mẫu file lưu API key AI (NVIDIA_API_KEY)
|   |-- src/smartregression/   Mã nguồn chính của backend:
|   |   |-- api/               Các route FastAPI và middleware xác thực/CSRF
|   |   |-- application/       Tầng điều phối nghiệp vụ (auth, jobs, collaboration)
|   |   |-- contracts/         Schema Pydantic cho dữ liệu đầu vào/ra
|   |   |-- core/              Lõi phân tích tĩnh (AST, graph, diff, semantic, service impact)
|   |   |-- adapters/          Kết nối GitHub, PostgreSQL, LLM, SMTP, Archify renderer
|   |   |-- cli/               Giao diện dòng lệnh (smartregression CLI)
|   |   |-- workers/           Worker nền đồng bộ commit GitHub (repository_sync)
|   |-- tests/                 Bộ kiểm thử tự động (unit, integration, fixtures)
|-- frontend/
|   |-- package.json           Khai báo thư viện & script npm (dev, build, lint, test)
|   |-- src/                   Mã nguồn React/TypeScript (app, features, components, types)
|-- migrations/                Các file Alembic migration tạo và nâng cấp bảng PostgreSQL
|-- contracts/generated/       File OpenAPI sinh tự động từ backend (không sửa tay)
|-- config/                    Mẫu cấu hình web auth (web-auth.env.example)
|-- deploy/
|   |-- local/                 Docker Compose chạy local HTTPS (PostgreSQL + Backend + Caddy)
|   |-- aws/                   Dockerfile và script triển khai lên AWS
|-- infra/terraform/           Hạ tầng dưới dạng mã nguồn (IaC) cho AWS
|-- scripts/
|   |-- dev/start_local.ps1    Script 1 lệnh khởi động nhanh toàn bộ hệ thống trên Windows
|   |-- auth/                  Script khởi tạo DB local, migrate, backup và cấp quota AI
|   |-- llm/                   Script tải tokenizer NVIDIA và kiểm tra kết nối LLM
|-- examples/reports/          Dữ liệu báo cáo mẫu để kiểm tra CLI / giao diện
|-- docs/                      Tài liệu kiến trúc, hợp đồng API và hướng dẫn phát triển


3. YÊU CẦU HỆ THỐNG VÀ PHẦN MỀM CẦN CÀI ĐẶT TRƯỚC
--------------------------------------------------------------------------------
Để cài đặt và chạy chương trình ở chế độ local, máy tính cần có:
1) Git (phiên bản mới nhất)
2) Python 3.14.x (bắt buộc >= 3.14 và < 3.15, xem file .python-version)
3) uv (trình quản lý môi trường và gói Python: https://docs.astral.sh/uv/)
4) Node.js 22.14+ (dòng 22.x) và npm 10+
   Lưu ý: Node.js 22 cần nằm trong PATH hệ thống để cả Frontend và bộ vẽ sơ đồ
   Archify phía Backend đều gọi được.
5) Docker Desktop (bật chế độ Linux containers) để chạy PostgreSQL 17 tự động.

Kiểm tra nhanh phiên bản trong Terminal / PowerShell:
    git --version
    python --version
    uv --version
    node --version
    npm --version
    docker info --format "{{.ServerVersion}}"


4. HƯỚNG DẪN CÀI ĐẶT THƯ VIỆN (THỰC HIỆN LẦN ĐẦU)
--------------------------------------------------------------------------------
Mở PowerShell (Windows) hoặc Terminal (macOS/Linux) tại thư mục gốc dự án:

Bước 1 — Nếu tải từ GitHub:
    git clone https://github.com/kokoreina/smartregression-ai.git
    cd smartregression-ai

Bước 2 — Cài đặt thư viện Backend (tạo môi trường ảo .venv từ uv.lock):
    uv sync --locked

Bước 3 — Cài đặt thư viện Frontend (cài đúng phiên bản từ package-lock.json):
    npm --prefix frontend ci


5. HƯỚNG DẪN CẤU HÌNH MÔI TRƯỜNG (DATABASE, EMAIL, AI KEY)
--------------------------------------------------------------------------------
Nguyên tắc bảo mật: Mọi mật khẩu, CSRF secret và API key đều lưu trong các file
cục bộ được Git ignore (như var/auth/web.env, var/auth/nvidia.env), KHÔNG lưu
trong mã nguồn hay biến VITE_* của frontend.

Bước 5.1 — Khởi tạo Database PostgreSQL local & sinh file var/auth/web.env:
Đảm bảo Docker Desktop đang chạy, sau đó chạy tại thư mục gốc:
  [Trên Windows PowerShell]:
    $env:PYTHONPATH = "backend/src"
    .\.venv\Scripts\python.exe scripts/auth/ensure_local_db.py

  [Trên macOS/Linux]:
    PYTHONPATH=backend/src .venv/bin/python scripts/auth/ensure_local_db.py

Lệnh này sẽ tự động:
- Tạo container PostgreSQL 17 cục bộ dành riêng cho SmartRegression AI.
- Chạy toàn bộ Alembic migration lên phiên bản mới nhất và cấp quyền runtime
  theo nguyên tắc ít quyền nhất (least-privilege).
- Tạo sẵn file cấu hình var/auth/web.env (đã điền sẵn URL DB và CSRF secret).

Bước 5.2 — Cấu hình Email xác thực tài khoản (SMTP Gmail):
Mở file var/auth/web.env (tham khảo mẫu tại config/web-auth.env.example) và điền:
    SMARTREGRESSION_SMTP_USERNAME=dia_chi_gmail_cua_ban@gmail.com
    SMARTREGRESSION_SMTP_PASSWORD=app_password_16_ky_tu_cua_gmail

Lưu ý: Dùng Google App Password (đã bật xác minh 2 bước), không dùng mật khẩu
đăng nhập Gmail chính.

Bước 5.3 — Cấu hình AI Provider (NVIDIA NIM — Mặc định):
1) Lấy NVIDIA API Key (dạng nvapi-...) tại https://build.nvidia.com/
2) Tạo file var/auth/nvidia.env (hoặc copy từ backend/.env.example) với nội dung:
    NVIDIA_API_KEY=nvapi-dien-key-cua-ban-tai-day
3) Trong file var/auth/web.env, đảm bảo có các dòng sau:
    SMARTREGRESSION_AI_PROVIDER=nvidia
    SMARTREGRESSION_AI_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b
    SMARTREGRESSION_NVIDIA_ENV_FILE=DUONG_DAN_TUYET_DOI_TOI\var\auth\nvidia.env
4) (Tùy chọn — khuyến nghị) Tải tokenizer local cho NVIDIA để đếm token chính xác:
    .\.venv\Scripts\python.exe scripts/llm/setup_nvidia_tokenizer.py
   Sau đó gán đường dẫn file tokenizer sinh ra vào biến SMARTREGRESSION_NVIDIA_TOKENIZER_FILE
   trong var/auth/web.env.

(Tùy chọn — Tăng giới hạn đọc GitHub API):
Để tránh giới hạn 60 lượt/giờ của GitHub anonymous, thêm vào var/auth/web.env:
    SMARTREGRESSION_GITHUB_TOKEN=ghp_personal_access_token_chi_doc_public_repo

(Tùy chọn — Cấp quota AI nội bộ cho tài khoản local mới):
Tài khoản mới đăng ký có quota AI mặc định bằng 0 để kiểm soát chi phí. Sau khi
đăng ký và xác thực email bằng đúng địa chỉ SMARTREGRESSION_SMTP_USERNAME, có thể
chạy lệnh sau để cấp quota dùng thử local (10 lượt / USD 0.20 dự phòng):
    $env:PYTHONPATH = "backend/src"
    $env:SMARTREGRESSION_WEB_ENV_FILE = (Resolve-Path "var/auth/web.env").Path
    .\.venv\Scripts\python.exe scripts/auth/grant_acceptance_ai.py


6. HƯỚNG DẪN CHẠY CHƯƠNG TRÌNH (LOCAL)
--------------------------------------------------------------------------------
CÁCH 1 — KHỞI ĐỘNG NHANH BẰNG 1 LỆNH TRÊN WINDOWS POWERSHELL (KHUYẾN NGHỊ):
Tại thư mục gốc dự án, bật Docker Desktop rồi chạy:
    .\scripts\dev\start_local.ps1

Các tùy chọn bổ sung:
- Chạy kèm Worker tự động kiểm tra commit GitHub mới:
    .\scripts\dev\start_local.ps1 -WithWorker
- Chỉ kiểm tra và đồng bộ Database / Migration mà không mở server:
    .\scripts\dev\start_local.ps1 -MigrateOnly

Script tự động đồng bộ DB, mở Backend tại http://127.0.0.1:8000 và mở Frontend
tại http://127.0.0.1:5173. Nhấn Ctrl+C trong cửa sổ PowerShell để dừng tất cả.


CÁCH 2 — CHẠY THỦ CÔNG TỪNG TERMINAL (WINDOWS / MACOS / LINUX):
- Terminal 1 (Khởi chạy Backend API — cổng 8000):
  [Windows PowerShell]:
    $env:PYTHONPATH = "backend/src"
    $env:SMARTREGRESSION_WEB_ENV_FILE = (Resolve-Path "var/auth/web.env").Path
    $env:SMARTREGRESSION_WEB_MODE = "product"
    .\.venv\Scripts\python.exe -m uvicorn smartregression.api.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers

  [macOS/Linux]:
    export PYTHONPATH=backend/src
    export SMARTREGRESSION_WEB_ENV_FILE="$(pwd)/var/auth/web.env"
    export SMARTREGRESSION_WEB_MODE=product
    .venv/bin/python -m uvicorn smartregression.api.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers

- Terminal 2 (Khởi chạy Frontend — cổng 5173):
    npm --prefix frontend run dev -- --port 5173 --strictPort

- Terminal 3 (Tùy chọn — Worker đồng bộ commit GitHub):
  [Windows PowerShell]:
    $env:PYTHONPATH = "backend/src"
    $env:SMARTREGRESSION_WEB_ENV_FILE = (Resolve-Path "var/auth/web.env").Path
    .\.venv\Scripts\python.exe -m smartregression.workers.repository_sync


SỬ DỤNG ỨNG DỤNG:
1) Mở trình duyệt truy cập: http://127.0.0.1:5173
   (Lưu ý: Dùng đúng 127.0.0.1 thay vì localhost để khớp cấu hình cookie/CORS.)
2) Đăng ký tài khoản mới và xác thực qua email (hoặc đăng nhập tài khoản đã có).
3) Tạo dự án mới bằng cách dán URL của một repository GitHub công khai
   (ví dụ: https://github.com/owner/repo).
4) Mở dự án để sử dụng các tab:
   - Kiến trúc: Xem sơ đồ kiến trúc hệ thống và luồng giao tiếp.
   - Cấu trúc: Duyệt thư mục và xem mã nguồn tĩnh.
   - Thay đổi & ảnh hưởng: Chọn Commit hoặc Pull Request -> bấm "Phân tích ảnh
     hưởng" để xem Tổng quát theo Service và Chi tiết theo File (Diff, AST,
     mức ưu tiên, bằng chứng ±3 dòng, gợi ý lệnh pytest và giải thích AI).
   - Nhật ký thay đổi / Thành viên / Lịch sử: Theo dõi cập nhật và phân quyền nhóm.


7. HƯỚNG DẪN TRIỂN KHAI BẰNG DOCKER COMPOSE & CLOUD (PRODUCTION)
--------------------------------------------------------------------------------
A. Triển khai cục bộ có HTTPS bằng Docker Compose (deploy/local/compose.yaml):
Hệ thống cung cấp cấu hình Docker Compose gồm 5 dịch vụ: db (PostgreSQL 17),
migrate, backend (FastAPI), repository-sync (worker) và frontend (Caddy HTTPS).
1) Chuẩn bị chứng chỉ TLS, mật khẩu DB và file runtime.env / migration.env trong
   thư mục var/local-https/ (xem chi tiết tại docs/development/sprint-3-local-operations.md).
2) Chạy migration lần đầu:
    docker compose -f deploy/local/compose.yaml --profile setup run --rm migrate
3) Khởi chạy toàn bộ hệ thống:
    docker compose -f deploy/local/compose.yaml up -d --build
4) Truy cập qua HTTPS tại: https://127.0.0.1:8443

B. Triển khai lên AWS (Production):
Hạ tầng Terraform (VPC, ALB, EC2, RDS PostgreSQL, Secrets Manager, CloudFront/WAF)
nằm trong thư mục infra/terraform/ và script phát hành nằm tại
deploy/aws/deploy_release.ps1. Xem hướng dẫn chi tiết tại infra/terraform/README.md.


8. CÁC LỆNH KIỂM THỬ VÀ KIỂM TRA CHẤT LƯỢNG MÃ NGUỒN
--------------------------------------------------------------------------------
Tại thư mục gốc dự án:
- Kiểm tra phong cách & định dạng mã Python (Ruff):
    uv run ruff check .
    uv run ruff format --check .
- Chạy toàn bộ kiểm thử Backend (Pytest):
    uv run pytest
- Kiểm tra công cụ dòng lệnh CLI với báo cáo mẫu:
    uv run smartregression --help
    uv run smartregression validate-report examples/reports/demo.json
- Kiểm tra tính đồng bộ giữa OpenAPI Backend và TypeScript Frontend:
    uv run python scripts/export_contracts.py --check
    npm --prefix frontend run contracts:check
- Kiểm tra Lint, TypeScript và Build sản phẩm Frontend:
    npm --prefix frontend run lint
    npm --prefix frontend run typecheck
    npm --prefix frontend run build


9. XỬ LÝ MỘT SỐ LỖI THƯỜNG GẶP
--------------------------------------------------------------------------------
- Lỗi "Docker Desktop chưa chạy":
  Mở Docker Desktop, chờ biểu tượng Docker báo Running (Linux containers) rồi
  chạy lại lệnh.
- Lỗi kết nối / Cookie không lưu khi đăng nhập:
  Kiểm tra trình duyệt phải mở đúng http://127.0.0.1:5173 (không dùng localhost)
  trùng khớp với SMARTREGRESSION_FRONTEND_ORIGIN trong var/auth/web.env.
- Lỗi "missing_nvidia_api_key" hoặc "provider_configuration":
  Kiểm tra file var/auth/nvidia.env đã có NVIDIA_API_KEY=nvapi-... hợp lệ chưa
  và biến SMARTREGRESSION_NVIDIA_ENV_FILE trong var/auth/web.env trỏ đúng đường
  dẫn chưa; sau khi sửa cần khởi động lại Backend.
- Lỗi "AI báo hết quota / quota = 0":
  Chạy script scripts/auth/grant_acceptance_ai.py (Mục 5) để cấp quota nội bộ.
- Không nhận được email xác thực:
  Kiểm tra SMARTREGRESSION_SMTP_USERNAME và App Password trong var/auth/web.env,
  đồng thời kiểm tra hộp thư Spam/Junk.
- GitHub báo giới hạn tốc độ (rate limit):
  Thêm SMARTREGRESSION_GITHUB_TOKEN (token chỉ đọc public repo) vào var/auth/web.env
  rồi khởi động lại Backend.


10. LƯU Ý QUAN TRỌNG KHI ĐÓNG GÓI NỘP MÃ NGUỒN
--------------------------------------------------------------------------------
Trước khi nén (zip) thư mục dự án để nộp, KHÔNG bao gồm các thư mục/file cục bộ
chứa bí mật hoặc kích thước lớn sau:
- .venv/                  (môi trường ảo Python — người chạy sẽ tạo bằng uv sync)
- frontend/node_modules/  (thư viện npm — người chạy sẽ tạo bằng npm ci)
- frontend/dist/          (bản build tạm)
- var/auth/               (chứa web.env, nvidia.env với mật khẩu & API key riêng)
- backend/.env            (không lưu API key cá nhân)
- .git/                   (nếu chỉ nộp gói mã nguồn thuần)

================================================================================
Nhóm C1SE.26 — Khoa Quốc tế, Đại học Duy Tân — Capstone Project 1 (2026)
================================================================================
