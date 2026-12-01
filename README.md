# SmartRegression AI

**An LLM- and RAG-Based Change Impact Analysis and Regression Test Selection System.**

**Kiến trúc hệ thống (2026-12-01):** tab Kiến trúc dùng các thành phần/vai trò có
bằng chứng, nhóm chức năng và luồng, với viewer Archify native. Mở riêng Local,
Dev, Production; không áp template đủ tầng cho mọi repo. Có checkpoint nguồn/cú
pháp, preview/consent Gemini nhiều gói và bản tĩnh khi AI lỗi. Xem
[contract và giới hạn](docs/contracts/system-architecture.md) và
[bàn giao nghiệm thu](docs/development/architecture-system-handoff-20261201.md).

**Historical repository diagrams (2026-11-30):** Explorer has Structure, Architecture and
Dependencies modes with pinned Archify layout, snapshot evidence, guided static
relationships, saved view state and SVG/PNG/JSON/print exports. Architecture is a
module map, not a runtime trace. See [contracts](docs/contracts/diagrams.md) and
[verification and local operation](docs/development/diagrams-20261130.md).

**Chatbot hỗ trợ (2026-11-28):** nút **Hỏi trợ lý** chỉ nhận câu hỏi sau khi chọn
dự án/repo đang hoạt động, có nút phóng to và các lớp kiểm soát dữ liệu/chỉ dẫn
không tin cậy. Gemini 3.8 Flash có tùy chọn dự phòng 3.5 Flash Lite khi gặp 503;
hiển thị đúng model đã trả lời. Xem [kiểm chứng và giới hạn hiện tại](docs/development/chatbot-policy-20261128.md).
Hướng dẫn sản phẩm cố định vẫn đọc được khi chưa đăng nhập.

**Repository assistant (2026-11-19):** giải thích repository theo commit, hỏi đáp
có trích dẫn, theo dõi nhánh và thông báo thay đổi theo vùng mã. Thành viên clone
về máy mới xem [hướng dẫn chạy local và điền Gemini API key](docs/development/team-local-setup.md).
File mẫu là `backend/.env.example`; điền key riêng vào `backend/.env` được Git ignore.
API key và quota AI trong ứng dụng là hai cấu hình riêng. Xem
[bàn giao và giới hạn](docs/development/repo-assistant-handoff-20261119.md).

**Sprint 3 local product (2026-11-15):** accounts, personal projects, durable runs,
Python/JavaScript explorer, static calls/impact, immutable what-if/A-B, notes/resume,
reading/search, consent-bound Gemini, dashboards and JSON/CSV/browser PDF are
implemented locally. Start at `/login`; open saved files independently at `/reports`.
See [local setup/operations](docs/development/sprint-3-local-operations.md),
[verification and pending gates](docs/development/sprint-3-phase-3-8-handoff.md)
and the [75-task audit](docs/development/sprint-3-phase-1-audit.md).
Public staging, off-host backup, PR/main CI and independent review remain pending.

**Sprint 3 web baseline (2026-11-15):** the current 75-task scope, eight delivery
waves and phase 2 auth brief are in the [team guide](docs/development/sprint-3-team-guide.md).
See the [phase 1 handoff](docs/development/sprint-3-phase-1-handoff.md) for commands,
actual checks and pending browser acceptance. The older 20-task research guide
is preserved as history; matching task numbers do not imply matching scope.

**Local web update (2026-11-10):** public GitHub repo and commit selection,
read-only Python change/import-impact analysis and bounded Gemini metadata
explanations are available in the dashboard. See [usage, limits and verification](docs/development/web-repository-analysis.md).
Selection/execution were outside that historical slice. Current owner-scoped web
publication is described in the Sprint 3 links above. Bootstrap status below is
historical and does not describe the complete local product.

Bootstrap cho nhóm 5 sinh viên: contract, health API, CLI kiểm tra report và dashboard
**DEMO**. Mục tiêu tiếp theo là phân tích ảnh hưởng giữa hai Git commit có bằng chứng,
chọn regression test hiện có, xác thực lựa chọn và hỗ trợ thực thi/đánh giá.

Workspace ban đầu trống, chưa có Git metadata, AGENTS.md hoặc docs/proposal.
Phạm vi hiện tại dựa trên yêu cầu bootstrap của người dùng, chưa đối chiếu proposal.

Review bootstrap: lint, typecheck, schema/types và backend smoke checks đã chạy;
frontend dev/build và toàn bộ pytest còn cần xác nhận trên máy không bị giới hạn
sandbox. Chưa có bằng chứng CI xanh. Xem [kết quả và điều kiện vào sprint](docs/development/verification.md).

## Chạy nhanh

Yêu cầu Python 3.14.x, uv, Node.js 22.14+ thuộc dòng 22, npm 10+.
Tại thư mục gốc:

```sh
uv sync --locked
npm --prefix frontend ci
uv run uvicorn smartregression.api.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal thứ hai: `npm --prefix frontend run dev`, mở http://localhost:5173.
Dashboard tải fixture cục bộ, vẫn xem được DEMO khi API ngắt kết nối.

```sh
uv run smartregression --help
uv run smartregression validate-report examples/reports/demo.json
uv run smartregression analyze --help
uv run ruff check .
uv run ruff format --check .
uv run pytest
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run python scripts/export_contracts.py --check
npm --prefix frontend run contracts:check
```

Xem [setup Windows/Linux/macOS](docs/development/setup.md),
[kiến trúc](docs/architecture/overview.md), [contract](docs/contracts/README.md),
[backlog](docs/backlog/bootstrap.md) và [kiểm chứng](docs/development/verification.md).

Sprint 2 có [read-only analysis CLI và reproducible demo](docs/development/task-2.13.md):
snapshots → changes → target import graph → stage report v2. Các producer downstream
chưa có được ghi rõ; thin flow trả exit 1, không báo pipeline đã hoàn tất.

Hướng dẫn làm việc: [Agent Profiles](docs/agents/README.md),
[Project Rules](docs/rules/README.md), [bắt đầu task với Codex](docs/development/agent-rules-setup.md),
[lệnh đã đối chiếu](docs/development/verified-commands.md) và
[sổ quyết định/trạng thái cập nhật](docs/development/decision-register.md).

## Giới hạn

- Chỉ `/health` hoạt động; đây là liveness của API, không kiểm tra dependency.
- Không có endpoint analyze, demo API, LLM call, clone repo hay chạy test đầu vào.
- Đầu vào MVP đã chốt **Python + pytest** theo [ADR 0002](docs/architecture/decisions/0002-python-pytest-input.md); phiên bản hỗ trợ production và nghiệm thu G1 còn pending, đã có evidence fixture.
- Có spike read-only Git/Python và [G1 fixture cô lập](scripts/g1/README.md), chưa nối
  API/dashboard. Retrieval/selection/evaluation và runner production vẫn chưa triển khai.
- Database, vector store, LLM provider và giao thức worker còn pending sau spike.
- Chi phí/thời gian chưa đo là `null`; test fail không đồng nghĩa phát hiện fault.
- Đây không phải sản phẩm production-ready; chưa deploy. Source CI của main
  `e937f66` đã chạy thành công trên GitHub; không xác minh thay đổi local mới.
- Sprint 1 có [candidate reproduction](docs/research/sprint-1/candidate-reproduction.md)
  trên hai snapshot Python/pytest trong Docker; xem [review hiện hành](docs/research/sprint-1/review.md)
  cho phạm vi nghiệm thu local, G1 và phần còn pending.

## Cấu trúc

```text
backend/src/smartregression/   contracts, core, application, adapters, api, cli
backend/tests/               unit, integration, fixtures
frontend/src/                app, features, components, lib, types
contracts/generated/         OpenAPI từ backend, không sửa tay
examples/reports/             fixture DEMO chuẩn
docs/                        architecture, contracts, development, research, backlog
.github/workflows/            CI của SmartRegression
integrations/github-actions/  tích hợp repo đầu vào tương lai
scripts/                     export/check contract
var/                         dữ liệu cục bộ bị Git ignore
```
