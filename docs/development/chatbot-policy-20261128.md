# Chatbot theo dự án — bàn giao 2026-11-28

## Phạm vi và baseline

Checkout `var/main-latest-20261121`, branch `feat/chatbot-support-20261121`,
HEAD `a0acdcd`. Giữ các thay đổi chatbot/quản lý dự án đã có từ trước. Chỉ sửa
local; không commit, push, merge, triển khai public hoặc thay quyền GitHub.
Tài liệu này cập nhật trạng thái sau [bàn giao 2026-11-21](chatbot-20261121.md),
không viết lại kết quả kiểm thử lịch sử hoặc trạng thái Sprint 3.

Profiles/rules: Backend/Contracts, RAG/LLM, Frontend; rules 01–04/06/07/08/13.
Skills: systematic-debugging, test-driven-development, security-review,
api-contracts, ui-design, accessibility-review và webapp-testing.

## Hành vi đã triển khai

- Khách/chưa verified/chưa chọn dự án không nhập hoặc gửi chat được. Backend
  yêu cầu verified owner, project/thread đúng quan hệ và dự án active; không chỉ
  dựa vào trạng thái nút trên UI. Hướng dẫn sản phẩm cố định vẫn đọc được.
- Header hiển thị repo và commit của hội thoại. Đổi project/commit xóa draft,
  consent, preview và hội thoại cũ khỏi widget; phản hồi cũ không ghi vào scope mới.
- Phóng to/thu nhỏ giữ draft, có focus trap, Escape, focus return, nền inert và
  hỗ trợ màn hình hẹp. Icon SVG không phụ thuộc font ký hiệu của Windows.
- Quota phân biệt giới hạn trong ứng dụng với key/quota/overload của Google.
  Phân tích tĩnh vẫn có khi AI lỗi; đọc lại message đã lưu không generation.
- Gemini mặc định metadata; source chỉ gửi đúng phạm vi đã preview và có consent
  riêng. Model không được truy cập filesystem, shell, network tools hoặc thực thi
  code đầu vào.

## Các lớp kiểm soát

1. Session/verified/owner, CSRF/Origin và nested-project isolation tại API/storage.
2. `repository-assistant/2` kiểm câu hỏi cả preview/send và background trước
   provider: instruction override, yêu cầu secret và các tác vụ ngoài/mixed scope
   được nhận diện bị từ chối. Thiếu evidence không gọi AI. Không dùng action
   `overview` để bỏ qua policy.
3. Source/comment/tên file/câu hỏi là dữ liệu không tin cậy. Loại các mẫu secret
   và injection đã nhận diện; không gửi lịch sử chat hoặc product help cho LLM.
   Secret detector bổ sung dạng Google key; research index exclusions tăng lên
   `index-exclusions/2` để cache cũ không được coi là cùng policy.
4. System instruction khóa selected repo/commit/evidence, không có executable
   tools. Structured output có allowlist path/reference; server kiểm JSON,
   citations, path/reference tương ứng, secret và nội dung nguy hiểm trước lưu.
5. PostgreSQL rate limit 30 preview/send mỗi phút/account; quota/reservation,
   idempotency và giới hạn context/input/output vẫn được giữ.
6. UI render text bằng React, link evidence tạo từ đường dẫn/commit đã kiểm tra;
   không render HTML do model cung cấp. Diagnostic chỉ giữ type/status/code,
   không lưu raw provider error/prompt có thể chứa dữ liệu nhạy cảm.

Đây là các kiểm soát có phạm vi, không phải bằng chứng chatbot miễn nhiễm mọi
prompt injection hoặc bộ phân loại hiểu tuyệt đối mọi câu hỏi tự nhiên. Câu hỏi
phức tạp có thể bị từ chối nhầm; lexical evidence không chứng minh ý nghĩa hoặc
hành vi runtime. Không tuyên bố các regression test của repo đầu vào đã chạy.

## Chẩn đoán Gemini và thay đổi vận hành

Key backend truy cập được metadata model. Các lỗi live quan sát gồm Google
503/high demand, 504 và 400/schema complexity; không kết luận key hết hạn từ các
lỗi này. Không lộ key trong báo cáo hoặc frontend.

Gemini 3.8 Flash vẫn là model thử đầu tiên. Khi được phép fallback và nhận 503
đã xác nhận, lần tiếp theo chuyển ngay sang Gemini 3.5 Flash Lite. Tối đa ba
attempt, backoff 2/4 giây, mỗi attempt reserve riêng trong campaign ban đầu.
Auth/quota/configuration/ambiguous timeout không tự retry. Widget hiện sẵn
tùy chọn fallback bật; API và form Repository Assistant vẫn mặc định false.
Kết quả hiển thị model thực tế, không giả 3.5 là 3.8.

Google từ chối schema có nhiều citation hash dài. Với hơn tám observations,
narrator dùng alias ngắn trong wire request và response schema, kiểm kết quả
theo wire context, đổi về canonical IDs rồi kiểm lại theo context gốc. Provenance
không bị sửa. Count-tokens và generation dùng cùng request đã rút gọn.
Prompt config: `snapshot-assistance/9-compact-references`. Response thiếu/sai
evidence hoặc không kết thúc hợp lệ vẫn bị từ chối; không hạ guard để lấy pass.

Migration bổ sung `20261128_18` mở capacity operator grant tối đa 1000 attempts;
không reset/sửa ledger hay campaign lịch sử. Đã backup/migrate database local
và cấp campaign riêng `local-chatbot-20261128` cho verified account cấu hình.
Quota response bổ sung `available_calls`, `can_request`, `blocked_reason` và tính
cả giới hạn personal/global/cost đang giữ chỗ. Không coi reservation là actual
cost hoặc khẳng định mọi lời gọi Google đều miễn phí.

Operator trên máy khác chạy sau migrate (không có API web tự cấp quota):

```powershell
$env:PYTHONPATH = 'backend/src'
$env:SMARTREGRESSION_WEB_ENV_FILE = (Resolve-Path 'var/auth/web.env').Path
.venv/Scripts/python.exe scripts/auth/grant_local_ai.py
```

Lệnh idempotent kiểm đúng database/container local có nhãn sở hữu và account
verified/enabled; từ chối grant tồn tại nhưng cấu hình khác. Không in credentials.
Xem [contract hiện hành](../contracts/repository-assistant.md) và
[setup local](team-local-setup.md). OpenAPI/TypeScript được sinh bằng công cụ,
không sửa generated types hay lockfile bằng tay; không thêm dependency.

## Kết quả kiểm chứng thực tế

| Kiểm tra | Kết quả và giới hạn |
| --- | --- |
| Focused backend unit: policy, chatbot, narrator, runtime, stage/schema, exclusions/index | 207 passed sau alias và regression unknown-alias; không gọi provider thật |
| PostgreSQL harness: assistant/AI/foundation/projects/reporting | 64 passed, 133 deselected; fresh migration/restart/restore harness đạt |
| Frontend chatbot + project management | 21 passed; API/provider fixtures, không phải live Gemini |
| Frontend Repository Assistant | 12 passed; API/provider fixtures |
| Icon/focus/responsive regression sau đổi SVG | 1 passed tại 390/768/1440px |
| Browser riêng + API/PostgreSQL/SMTP test thật | signup → email verify → login → project → static chat, expand/mobile, injection/off-topic rejection, CSRF403, guest401, nested404, reload persistence đạt; synthetic repo, không gọi AI |
| Gemini live: ảnh hưởng `sqlparse/lexer.py` | completed bằng `gemini-3.5-flash-lite`, 2 evidence, metadata-only; lưu PostgreSQL |
| Gemini live: tổng quan sqlparse sau alias | completed bằng `gemini-3.5-flash-lite`, context có 21 evidence, canonical citations hợp lệ; metadata-only, lưu PostgreSQL |
| Ruff check/format | đạt; 314 Python files đã định dạng |
| Exporter `--check`, frontend `contracts:check` | đạt; consumer checks 88 validation/11 reportSSR/60 repositorySSR/20 authSSR |
| Frontend lint/typecheck/build | đạt; build còn warning kích thước bundle |
| Secret-value scan source đổi/new và frontend build | 65 files, 0 giá trị cấu hình secret khớp; không phải DLP toàn diện |
| Browser tại Vite5173/login sau restart | có heading đăng nhập, 0 page errors; proxy capabilities hoạt động |

Live snapshot: `andialbrecht/sqlparse` tại
`be3b7a68d07af5a22b49765e26d2541be640999f`. Artifact ignored local:

- `var/chatbot-policy-live/6ec256a3d1be442f804ce83754cb32a7`: file impact live thành công.
- `var/chatbot-policy-live/91eb230085c649a78e085812eebf4c0a`: overview live thành công.
- `var/chatbot-real-db-browser/result.json`: browser/API/DB/SMTP thật, không generation;
  screenshots desktop/mobile đã tách khỏi mật khẩu/token.
- `var/storage-verification-18c6023ea74b44009d5e90300729d035/evidence.json`: 64 ca PostgreSQL.

Các lượt fail live trước đó được giữ nguyên, gồm 503/504, schema complexity và
output invalid. Không hoàn các reservation unknown hoặc gọi chúng là thành công.
Một lượt broad frontend ban đầu đạt 78/81: hai expectation fallback cũ trong lúc
đổi default và một timeout khởi tạo browser page. Đã chạy lại 21/21 trên code
cố định; không gọi lượt broad ban đầu là full-green. Một lần harness gặp Docker
port chưa xuất hiện lúc inspect; retry môi trường rồi test đúng nguyên nhân.
Focused tests fallback đã fail trước sửa, sau sửa đạt trong 64 ca.

Real browser tìm thấy fixture server trả HTML thay `/theme-init.js`; đã bổ sung
route asset rõ ràng trong test entrypoint và chạy lại đạt, không bỏ console check.
Browser automation cá nhân không dùng được nên dùng Chromium/Playwright riêng,
không đọc session Chrome hoặc mailbox Gmail cá nhân.

Checkpoint cuối: `var/chatbot-final-checkpoint.json`; migration `20261128_18`,
campaign mới có 2 completed/13 failed attempts, còn 985 lượt khả dụng. Giữ cả
thất bại và cost chưa biết. Không nhầm số attempt với số câu hỏi thành công.

Các lệnh đã dùng (cwd checkout nêu trên, Python env có `PYTHONPATH=backend/src`,
TEMP/TMP và test artifacts đặt trong `var/`):

```powershell
.venv/Scripts/python.exe scripts/storage/run_checks.py --pytest-filter 'test_repo_assistant or test_web_ai or test_foundation or test_projects or test_web_reporting'
.venv/Scripts/ruff.exe check backend/src backend/tests scripts migrations
.venv/Scripts/ruff.exe format --check backend/src backend/tests scripts migrations
.venv/Scripts/python.exe scripts/export_contracts.py --check
npm --prefix frontend run contracts:check
npm --prefix frontend run lint
npm --prefix frontend run build
node frontend/node_modules/@playwright/test/cli.js test --config var/chatbot-playwright.config.mjs chatbot.spec.mjs project-management.spec.mjs --workers=1
node frontend/node_modules/@playwright/test/cli.js test --config var/chatbot-playwright.config.mjs repository-assistant.spec.mjs --workers=1
```

Build còn warning bundle khoảng 817 kB/240 kB
gzip. Không chạy lại full backend suite toàn dự án; phạm vi kết luận là các checks
nêu trên. Google 3.8 vẫn có thể quá tải; không có cam kết SLA provider.

## Tiếp tục và AI disclosure

Ứng dụng local tại `http://127.0.0.1:5173`; backend loopback8000, PostgreSQL local
riêng. Reload trang, chọn dự án active, mở **Hỏi trợ lý**, bật Gemini và gửi câu
hỏi về file/repo. Source không tự egress. Xem account usage để phân biệt quota.
Backend cần restart sau thay source; startup recovery chỉ thực hiện khi không có
generation live đang chạy. Fixture browser test8150/SMTP8151 đã dừng sau nghiệm thu.

Đây là self-check của agent thực hiện, không phải review/nghiệm thu độc lập.
Codex hỗ trợ thiết kế, sửa code, debug, kiểm thử và tài liệu; người bàn giao phải
đọc/hiểu và xác minh thay đổi. Không giả phê duyệt, contribution ratio hoặc Done
cho các task ngoài phạm vi chatbot.
