# Bàn giao — Bộ đọc kiến trúc đa loại repo

Ngày 01/12/2026, checkout `D:/smart-regression-ai/var/main-latest-20261121`.
Baseline branch `feat/chatbot-support-20261121`, HEAD
`a0acdcd4eded3f19cb7fc796fbebd23092192325`. Không commit/push/reset/merge.
Danh sách thay đổi trước lượt này: `var/architecture-v2/baseline-status.txt` và
`baseline-stat.txt`. Các thay đổi local có sẵn được giữ lại.

## Kết quả sản phẩm

- Kiến trúc v2 gồm bản đồ sớm, phạm vi đọc sâu, subsystem, vai trò, nguồn bằng
  chứng, mức observed/documented/inferred và revision bất biến.
- Java/Spring Boot, mobile, Python library/CLI và skill toolkit có đường nhận diện
  riêng. Go/Rust/PHP/Ruby/.NET/Flutter/Swift/Data-ML có lớp manifest/config.
- Không ép mọi repo thành frontend/backend/database hoặc một số nhóm cố định.
- Syntax literal NUL/surrogate được lưu JSONB không mất dữ liệu. Parser lỗi theo
  file không làm mất toàn bộ kết quả; lỗi DB/network không được báo completed.
- Metadata quá lớn có BFS/checkpoint từng subtree; file/profile giới hạn rõ.
  Nguồn/facts không đổi dùng lại qua commit trong cùng owner/project theo blob và
  analyzer, không tải lại toàn bộ ZIP chỉ để đọc một file thay đổi.
- Preview/consent gắn snapshot và allowlist 24 giờ; đọc thích ứng tối đa tám bước
  và một synthesis, không tools/shell/URL. Claim AI mới mang nhãn suy luận.
- Giữ static và partial AI khi provider lỗi; không retry step chưa rõ chi phí,
  không reset quota/ledger, không đổi model.
- UI có bản đồ ứng dụng, mở sâu thư mục, dữ liệu được gửi AI, nguồn, danh sách bàn
  phím và xuất native Archify. GET không chạy phân tích hoặc mutation nghiệp vụ.
- Sơ đồ lịch sử vẫn đọc/render sau nâng cấp analyzer, có thông báo cập nhật;
  context/generation mới không dùng nhầm kết quả của analyzer cũ.

Contract/API và giới hạn chuẩn: [system-architecture](../contracts/system-architecture.md).
Đây không phải xác nhận hoàn thành toàn Sprint 3 hoặc hỗ trợ chính xác mọi repo.

## Checkpoint bảy gói

| Gói | Đầu ra và kiểm chứng |
| --- | --- |
| 1 — Độ bền | Test NUL thực với PostgreSQL, codec lossless, fence/lease/resume |
| 2 — Bộ đọc chung | Metadata/blob tách biệt, checkpoint BFS, batching và cache incremental |
| 3 — Nhận diện | Fixture nhiều hệ sinh thái; tách mobile/library/CLI/toolkit, không nhận test/example thành runtime |
| 4 — Mô hình | Schema 2.0.0, v1 reader, scope/revision/evidence/assessment và giới hạn |
| 5 — Gemini | Consent/allowlist/expiry/budget/replay được kiểm; live gate chưa đạt do provider |
| 6 — UI | Native renderer, view/scope, danh sách thay thế, responsive/keyboard/export |
| 7 — Tích hợp | Migration 24, cache/version/ownership, upgrade/restart/backup/restore và docs |

## Dữ liệu thật

Artifact và log ở `var/architecture-v2/product`, `product-release.log`,
`product-render.log`, `abc-replay.log`.
Lượt static cuối: `product-final.log`, analyzer
`reader3-detectors5-python2-ts5.9.3-java0.23.5-context4`; không gửi thêm AI.

| Repo | Kết quả tĩnh ở SHA đã nghiệm thu |
| --- | --- |
| MathVisionKid/EduMathVision | 27 thành phần, 12 quan hệ; overview native 10 thành phần; web/mobile/Java/Python và cấu hình được phân biệt |
| sqlparse | 4 thành phần tổng, overview 2; thư viện và CLI xuất hiện, CI riêng |
| Kicks-Shoes-AWS | 76 thành phần tổng, 38 quan hệ; overview native 19 |
| abc/claude-trading-skills | Replay chỉ đọc cho thấy overview toolkit có bằng chứng; không còn bị CI che fallback |

EduMathVision ở `51cd5870ea7743c7b2f68abc5c4283edd2828842` đã vượt lỗi JSONB;
1.648 file được xử lý, 1.623 nguồn được giữ sau lọc nội dung. Số file dùng cho
discovery tĩnh thấp hơn vì test/example không phải bằng chứng production runtime.
Kết quả partial có chủ đích khi còn dữ liệu loại trừ hoặc khả năng chưa hỗ trợ.

abc hiện soft-deleted. Replay khai báo `published=false`, không restore project
hoặc ghi artifact vào tài khoản. Các repo public còn lại được tạo artifact v2
trong project hiện có; không sửa tên/repo/settings của người dùng.

`product-release.log` đo pipeline với tracemalloc; Python allocated peak của
EduMathVision khoảng 347 MB, latency khoảng 192 giây có overhead đo và cache lịch
sử. Đây không phải RSS toàn hệ thống hoặc SLA. `product-render.log` đo đọc lại
job/document đã lưu khoảng 0,4–0,8 giây, không phải cold analysis. Renderer native
được kiểm riêng trong cùng script. Thông tin máy ở `benchmark-machine.json`.
Lượt analyzer mới dùng lại nguồn nhưng parse facts theo phiên bản mới:
EduMathVision 48,509 giây, sqlparse 1,521 giây, Kicks 15,623 giây, không bật
tracemalloc. Không so trực tiếp các số này với lượt đo cũ hoặc gọi là cold read.

## Kiểm tra thực tế

- Unit backend cuối: 1.108 passed trong `unit-final-check.log` (134,81 giây).
  Bao gồm chặn ví dụ README thành runtime và import literal NUL; không gọi provider thật.
- PostgreSQL toàn bộ: 220 passed/4 skipped trong `pg-acceptance.log`; harness
  `passed=true`, fresh database, populated upgrade, restart và backup/restore.
  Bốn skipped thuộc bộ candidate research riêng, không tính là đạt nghiệm thu đó.
- PostgreSQL focused: 20 passed trong `pg-release-focused.log`; NUL/lease/consent,
  isolation và schema. Cache cross-commit: 8 passed trong `pg-cache-final.log`.
- PostgreSQL cuối: 10 passed/217 deselected trong `pg-history-final.log`, harness
  `passed=true`; gồm long-line AI request và giữ sơ đồ sau nâng cấp analyzer.
- Browser regression: 72 passed trong `playwright-regression.log`.
- Browser thật/API/DB/SMTP/native: hai lượt, provider/GitHub synthetic ghi nhãn;
  screenshots, SVG/PNG/JSON/PDF trong `var/architecture-v2/browser`.
- Docker image `smartregression-architecture-v2:local` build thành công; Java,
  NUL codec và native renderer chạy Linux, non-root/read-only/no-network:
  `linux-smoke-final.log` và `docker-build-final.log`.
- Frontend build/lint/contracts và Ruff sản phẩm được lưu trong các log cùng thư
  mục. Build còn cảnh báo bundle >500 kB hiện có; không nâng ngưỡng để che.
  Các log cuối: `build-final.log`, `lint-final.log`, `contracts-final.log`,
  `ruff-final.log`, `format-final.log`; contracts exporter `--check` đạt.

Một lượt browser chạy cùng nhiều bộ regression xuất hiện 503; log giữ ở
`browser-acceptance.log` và `browser/result-concurrent-failure.json`. Không bỏ
assertion HTTP. Lượt chạy riêng có bổ sung mã lỗi công khai ở `browser-isolated.log`;
9 kiểm tra đạt, gồm hai lượt diễn tập. GitHub/provider synthetic được ghi nhãn,
không thay thế nghiệm thu live AI. Không có page error; unauthenticated 401 dự kiến
được phân biệt với lỗi nghiệp vụ.
Chạy lại sau bản sửa cuối: `browser-final.log`, `passed=true`, 9 kiểm tra;
artifact mới nhất trong `browser/result.json` và cùng thư mục screenshots/exports.

Trước khi đóng gói PR, full `ruff check .` báo style trong skill third-party
`.agents/skills/ui-ux-pro-max`. Cấu hình publish loại riêng dependency đã pin này
khỏi Ruff, giữ nguyên nguồn upstream và toàn bộ rule cho mã sản phẩm. Gate CI
vẫn là `ruff check .` và `ruff format --check .`; không bỏ test sản phẩm.

## Live AI — gate chưa đạt

Hai yêu cầu thật bằng model/config/quota hiện có:

- sqlparse: HTTP 504, `provider_transport` — `live-library.log`.
- Kicks: HTTP 503, `provider_unavailable` — `live-fullstack.log`.

Không tự gửi lại, không tăng grant, không đổi model. Static còn nguyên. Chi phí
chưa biết giữ reservation; không báo chi phí bằng 0. Browser fake-provider pass
không thay thế live acceptance. Việc xác minh generation thành công cần một yêu
cầu mới được chủ động khởi tạo khi provider hoạt động lại.

## Migration và vận hành

Migration `20261201_24` đã áp dụng vào DB local bằng helper có backup/ownership
check; runtime được cấp SELECT/INSERT consent, không DDL. Artifact v1 giữ nguyên,
source v1 có fallback khi đọc lịch sử. Không sửa canonical reports hoặc impact.

Frontend `http://127.0.0.1:5173`, backend `http://127.0.0.1:8000` và PostgreSQL
local được giữ chạy. Backend đã restart với mã cuối; capabilities xác nhận
product mode, OpenAPI có inventory/v2/consent, FE trả 200. Xem
`services-health.json`, `backend-final.log`. Server test 8150 được dừng qua
endpoint test riêng sau nghiệm thu; database/role test do fixture sở hữu được dọn.

Tái hiện tại checkout này với Python `D:/smart-regression-ai/.venv/Scripts/python.exe`,
`PYTHONPATH=.;backend/src`, Node 22.14 và Git 2.56 trong PATH. Git mặc định 2.44
không hỗ trợ `--no-lazy-fetch` dùng bởi smoke hiện có; không hạ guard để lấy pass.
Chỉ đặt biến cấu hình trỏ tới env file riêng, không in nội dung file.

```powershell
python -m pytest backend/tests/unit -q -p no:cacheprovider --basetemp var/architecture-v2/recheck
python scripts/storage/run_checks.py
ruff check backend scripts migrations
ruff format --check backend scripts migrations
python scripts/export_contracts.py --check
npm --prefix frontend run contracts:check
npm --prefix frontend run lint
npm --prefix frontend run build
```

`scripts/diagrams/acceptance_multirepo.py --no-trace` chỉ đọc lại hoặc tạo static
job idempotent trong các project public đã định danh. Chỉ `--generate` mới tạo
yêu cầu AI thật và sử dụng quota; không tự chạy lại để ép live pass.

Giới hạn còn lại: dynamic/reflection/service URL chưa giải được, ngôn ngữ chỉ có
manifest chưa có parser sâu, cấu hình không xác minh deployment thực tế, giới hạn
profile cho repo lớn, provider live đang lỗi. Không có public deploy/PR/review độc
lập được thực hiện trong đợt này. Tự kiểm tra trong cùng phiên không phải review
độc lập của thành viên hoặc giảng viên.
