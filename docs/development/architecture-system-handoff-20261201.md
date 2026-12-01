# Bàn giao nâng cấp kiến trúc hệ thống — 01/12/2026

## Trạng thái

Phần triển khai local đã có backend/frontend/PostgreSQL và bằng chứng kiểm thử.
**Chưa đạt gate Gemini thật thành công:** generation trả HTTP 503; bản tĩnh vẫn
dùng được. Không dùng kết quả synthetic để đóng gate live. Không chốt toàn Sprint 3.

Worktree `D:\smart-regression-ai\var\main-latest-20261121`, branch
`feat/chatbot-support-20261121`, HEAD giữ nguyên
`a0acdcd4eded3f19cb7fc796fbebd23092192325`. Không commit/push/merge/public deployment.
Baseline 955 file và diff được giữ trong ignored `var/architecture-system-20261201/baseline`.
Manifest cuối đối chiếu baseline ở `var/architecture-system-20261201/final-change-manifest.json`;
không có file baseline bị mất. Các thay đổi có trước đợt này được bảo toàn.

## Thay đổi đã triển khai

- Contract `SystemDocument` độc lập với graph nghiên cứu/module cũ: component,
  category/group, environment view, relationship/flow, coverage và source evidence.
- Đọc Python AST, JS/JSX/TS/TSX bằng compiler pin từ Archify; HCL module/outputs/
  inputs, Compose và CI dưới dạng dữ liệu. Không chạy repo hay công cụ cloud.
- PostgreSQL lưu nguồn và facts theo file, checkpoint từng lô, lease/heartbeat,
  shared admission và job steps. Resume đủ source/facts có thể hoàn tất offline;
  thiếu blob mới cần GitHub. Account bị disable/archive và stale worker bị fence.
- Migration cộng thêm `20261201_23`, đã upgrade DB phát triển sau backup và grant.
  Dữ liệu cũ/canonical reports không đổi nghĩa. Facts là document nội bộ có version,
  không được trả nhầm thành kiến trúc qua API.
- Kiến trúc dùng native Archify viewer/showcase, group palette, view/group/flow,
  source inspector, accessible list, fullscreen và JSON/SVG/PNG/PDF.
- CSP chỉ cấp quyền cho viewer pin, print hook cố định và nonce bridge. Iframe
  opaque origin; không có `allow-same-origin`, network/tools hay local-Git execution.
  In/PDF dùng native SVG light qua Blob image, không in iframe bị cắt trang.
- Nút kiểm tra metadata/đọc nguồn phân biệt pipeline kiến trúc mới với structure/
  commit impact. Không tự gọi AI khi repo có thay đổi. Bản lịch sử và fallback API cũ còn đọc được.
- Gemini preview cân bằng vai trò/môi trường, packet/catalog có giới hạn, hai consent,
  evidence/schema validation, reserve/settle và không retry step chưa rõ kết quả.

Chi tiết API, giới hạn và semantics ở [contract](../contracts/system-architecture.md).

## Repo Kicks-Shoes-AWS thật

- Repo do người dùng chọn: `PTienhocSE/Kicks-Shoes-AWS`, nhánh `kicks-production`.
- SHA nghiệm thu: `933ae6f1580c9d29aa621ff86e4c04c97506a3c6`.
- Đã tạo dự án **Kicks Shoes · Kiến trúc hệ thống** trong tài khoản hiện có,
  ID `9314016c-5197-419b-82e9-2aca3e2b720a`.
- PostgreSQL thật: 850 Git entries; 469 file eligible, 464 được đọc, 371 AST files.
  Hai file encoding và ba file có dấu hiệu credential được loại trừ cả file.
- 74 component, 38 quan hệ; tổng quan 17 component; CI 4, Dev 39, Local 1,
  Production 13. Có React/Express, MongoDB/DynamoDB, JWT, integrations, workers và
  cấu hình hạ tầng thực sự tìm thấy. Những kết nối chưa resolve không được đoán.
- **Coverage partial** được giữ đúng. Terraform không chứng minh đang triển khai;
  constructor client không tự chứng minh service đang hoạt động.
- Native showcase render cả năm view thành công. Đã xem ảnh overview/dev/production
  tại 1920px; output trong `var/architecture-system-20261201/product/`.
- Đã đối chiếu source các đường đi giỏ hàng, đăng nhập và PayOS: 23 điểm nối gắn
  blob/SHA/dòng trong `product/flow-evidence.json`, kiểm bằng
  `scripts/diagrams/verify_kicks_flows.py`. Giỏ hàng đi qua axiosInstance → mount
  `/api/cart` → protect/JWT → getCart → Cart/Mongoose; đăng nhập đọc user, kiểm
  password/verified/status rồi tạo token; PayOS qua controller/service đến SDK.
  Điều kiện API URL phải trỏ backend này. Đây là kiểm source, không chạy thử Kicks,
  đăng nhập hộ user Kicks, thanh toán hoặc xác nhận môi trường đang triển khai.
  Flow tĩnh trên canvas vẫn là tổng quan các thành phần theo quan hệ quan sát;
  walkthrough nghiệp vụ do Gemini diễn giải chưa có nghiệm thu live.

## Kết quả kiểm chứng

Tất cả lệnh chạy từ worktree trên; Python dùng venv dự án, Node 22 hiện có. Unit
tests bỏ `SMARTREGRESSION_WEB_ENV_FILE`; tests browser dùng Chrome riêng, temp/profile
trong `var/`. PostgreSQL harness dùng DB/container có nhãn riêng và tự dọn đúng fixture.

| Kiểm tra | Kết quả và bằng chứng |
| --- | --- |
| `pytest backend/tests/unit -q` | **1087 pass**; `var/architecture-system-20261201/unit-final.log` |
| Unit kiến trúc/provider/native/context sau sửa | **14 pass**, thêm **3 pass** cho print/native/context; không live calls |
| `python scripts/storage/run_checks.py` | **217 pass, 4 skip**; toàn harness pass, gồm migration/restart/backup/restore checks |
| PG lifecycle/consent/checkpoint sau sửa | **6 pass** ở focused run, **5 pass** lần cuối gồm resume offline và reuse facts |
| Ruff check/format | Pass, 390 Python files formatted/checkable |
| Exporter `--check`, contracts, lint/typecheck/build | Pass; Vite có cảnh báo bundle chính khoảng 929 kB, chưa code-split toàn app |
| `uv lock --check --offline` | Pass, 64 packages; không sửa lockfile tay |
| Vendor integrity | 71 file hash pass; compiler/license và patch provenance được giữ |
| Browser regression | **40 pass** lần đầu; một timeout lúc tạo page trên host tải cao; ca đó chạy lại **pass** |
| Browser tích hợp mới | **Hai lượt đầy đủ pass**, 8 nhóm checks; real FastAPI/PostgreSQL/SMTP/native renderer, synthetic source/provider |
| Responsive/keyboard/export | 390/768/1440/1920, light/dark, text 200%, reduced motion, dialog focus/Escape, SVG/PNG/JSON, PDF pass |
| PDF visual | Hai trang A4 landscape; đã render/xem cả hai, không cắt sơ đồ, có provenance/coverage |
| Linux | Docker build và offline AST/HCL/YAML/native smoke pass; không chạy repo đầu vào |
| Pattern secret scan | 239 product/source/bundle files; ba path flagged được đọc lại, đều là literal header/UI/navigation, không phải credential |

PG full evidence:
`var/storage-verification-d928f2c01ce14e839833373e21527e6c/evidence.json`.
PG offline/facts cuối:
`var/storage-verification-4e7f8384a28e4a70aa36790d573e2ad0/evidence.json`.
Browser evidence: `var/architecture-system-20261201/browser/result.json`, ảnh tại
cùng thư mục, `architecture.pdf`, `native-export.svg/png`; log cuối
`e2e-browser-print.log`. PDF images `pdf-final-1.png`, `pdf-final-2.png`.

Bốn PG skip thuộc harness candidate/research CLI riêng, không phải gate kiến trúc
đã chạy. Không tuyên bố các ca đó pass. Một lượt E2E bị transient DB 503 trên host
tải cao; fixture metadata worker đã có xử lý storage failure giống production.
Lượt cuối chạy lại pass, chỉ còn auth 401 dự kiến trước đăng nhập, không page error.

## Live Gemini và accounting

- Lượt đầu dừng ở token preflight, ledger chỉ có count đã observed, **chưa dispatch generation**.
  Đã giảm packet từ 14 KiB xuống 9.000 byte và catalog theo packet, giữ token cap.
- Preview public Kicks đã được lưu/đọc, rồi thực hiện theo consent được ủy quyền
  trong kế hoạch. Lượt mới qua preflight nhưng generation trả **503 provider_unavailable**.
- Không retry generation 503, đổi model, tăng grant hoặc reset ledger. Reservation
  chưa rõ tiếp tục giữ chỗ; không báo là actual cost. Job interrupted, bản static còn nguyên.
- Bằng chứng: `product-live.log`, `product-live-v3.log`, `product/context-preview.json`
  và ledger/account records hiện có. `provider_called` trong log script cũ nghĩa là
  job được tạo; **không phải bằng chứng generation đã chạy**. Script mới dùng tên
  `ai_job_created` để tránh diễn giải sai.
- Gate live còn pending. Không coi preview/fake provider/countTokens là AI success.

## Chạy local và giới hạn còn lại

FE: `http://127.0.0.1:5173/login`. BE: `http://127.0.0.1:8000`, product mode;
PostgreSQL persistent loopback, metadata worker hiện có vẫn chạy. Runtime manifest
`var/architecture-system-20261201/services.json`; logs `backend-release.*.log`.
Private config vẫn trong ignored `var/auth/web.env`, không đưa credential vào docs.
Chỉ dừng đúng PID/command/workspace trong manifest, không kill Python/Node/Docker toàn máy.

Mở dự án Kicks:
`http://127.0.0.1:5173/app/projects/9314016c-5197-419b-82e9-2aca3e2b720a/explorer?mode=architecture`.
Không có deployment public, kiểm chứng AWS runtime, review độc lập hoặc cam kết
mọi ngôn ngữ/framework được nhận diện. Static patterns và references là bằng chứng
có giới hạn; Gemini hoàn tất vẫn cần kiểm tra diễn giải, không biến thành runtime trace.

Codex hỗ trợ thiết kế, code, tests và tài liệu; kết quả đã tự kiểm tra trong phiên,
không phải chữ ký/review độc lập của thành viên hoặc giảng viên.
