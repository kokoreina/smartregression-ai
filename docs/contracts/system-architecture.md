# Kiến trúc hệ thống đa loại repo — v2

Triển khai local ngày 01/12/2026. Contract `SystemDocument` đọc được `1.0.0` và
`2.0.0`; kết quả mới dùng profile `system-architecture/2`, kèm `analyzer_version`.
Không đổi canonical research report hoặc phạm vi engine phân tích ảnh hưởng.

## Luồng sử dụng

Mở Kiến trúc dùng HEAD đã xác minh của nhánh mặc định. Khi chưa có kết quả, POST
job đọc tĩnh; GET chỉ đọc cache và trạng thái, không gọi GitHub/AI. Có bản đồ sớm
với `readiness=inventory`, rồi bản phân tích `readiness=analysis`. Bản đồ từ tên
manifest chưa phải kết luận về các service. Có thể mở sâu ứng dụng hoặc thư mục.

HEAD mới giữ artifact cũ và hiện nút cập nhật. Đọc tĩnh không tự gọi Gemini; dữ liệu
mới cần preview/consent mới. Reopen/reload artifact không tạo generation.
Khi nâng cấp analyzer, API đọc/render vẫn mở được artifact cũ và hiện cập nhật;
context/generation mới chỉ dùng kết quả đúng analyzer hiện hành. Revision cụ thể
giữ nguyên nội dung và bằng chứng, không tự chuyển sang phiên bản mới.

## API

Prefix `/api/v1/projects/{project_id}/architecture/system`.

| Interface | Hành vi |
| --- | --- |
| GET root | Document, phiên bản analyzer, HEAD, job; nhận commit/scope/revision tùy chọn |
| POST /jobs | 202; commit tùy chọn, operation overview/subsystem, scope, idempotency key |
| GET /jobs/{id} | Tiến độ và lỗi công khai; lease hết hạn được phản ánh mà không sửa DB |
| POST /jobs/{id}/resume | Tiếp tục static checkpoint; không replay AI step chưa rõ |
| GET /inventory | Metadata đã lưu theo commit/scope; cursor số, limit 25 mặc định/100 tối đa |
| POST /context-preview | Commit/scope; trả gói đầu, danh sách file, hash, preview ID, expiry |
| POST /generations | Hai consent, preview ID/hash, commit/scope và idempotency key |
| GET /render | Native Archify theo commit/scope/revision/view/group |
| GET /source | Blob đã lưu; 200 dòng/20 KiB tối đa, có kiểm owner |

API lấy owner từ session verified; foreign project/job/source/consent trả 404.
POST chịu Origin/CSRF. Archived project chỉ đọc. Không có endpoint nhận document
hoặc owner tùy ý từ client. GET không khôi phục hay thay đổi project trong thùng rác.

## Thu thập và lưu bền

- 5.000 metadata entry, 2.000 file/16 MB nội dung, 1 MB/file mỗi job/phạm vi.
- Tải tối đa bốn kết nối; lô 250 file/4 MB. Không theo symlink/submodule.
- Giữ ZIP fast path cho lượt đọc mới nhỏ; lượt incremental không tải lại cả ZIP.
- Tree quá lớn chuyển sang BFS có giới hạn 64 lượt metadata mạng, checkpoint từng
  Git subtree. Resume tái sử dụng subtree đã đọc; scope sâu có ngân sách riêng.
- Git blob hash và payload digest được kiểm trước dùng lại. Cache không theo tên branch.
- Nguồn/facts không đổi có thể tái sử dụng qua commit trong cùng owner/project;
  facts phải trùng path/blob/analyzer, evidence được dựng lại theo SHA hiện tại.
- Một lỗi mạng hủy các download chưa bắt đầu, giữ checkpoint đã lưu. Backoff được
  áp dụng qua GitHub gate, không có vòng retry vô hạn.
- Literal AST chứa NUL/surrogate dùng codec base64 có tag, khôi phục không mất dữ
  liệu; không xóa ký tự để ép JSONB chấp nhận. Source binary/NUL bị loại trước lưu.
- Parser lỗi được cô lập theo file sau khi lô thất bại; lỗi DB/lease không bị biến
  thành thành công. Một heavy job/account, hai job toàn backend, admission qua PostgreSQL.

## Nhận diện và mức hỗ trợ

| Loại | Bằng chứng và giới hạn |
| --- | --- |
| JS/TS/JSX/TSX/MJS/CJS | Compiler AST pin hiện có; package/workspace, constructors, literal clients/routes |
| Python | AST, FastAPI/Flask, package và console scripts; không import module repo |
| Java/Spring Boot | Tree-sitter Java 0.23.5; Maven/Gradle, annotations, route literal, security config |
| React Native/Expo | Manifest và ứng dụng mobile riêng, không mặc định là web frontend |
| Library/CLI | Ranh giới package và điểm xuất/gọi khai báo; không tự biến thành server |
| Skill/workflow | Catalog tài liệu; SKILL/source là dữ liệu, không thực thi chỉ dẫn |
| Go/Rust/PHP/Ruby/.NET/Flutter/Swift/Data-ML | Manifest/config/tài liệu; chưa có call graph chuyên sâu |
| Chưa biết | Bản đồ/tài liệu và AI có giới hạn; không dựng topology web mặc định |

Test/example/fixture được phân biệt với mã sản phẩm, không tự tạo runtime service.
Các nhóm chỉ xuất hiện khi có bằng chứng. CI/CD không chặn tổng quan thư viện/toolkit.
Java/TypeScript architecture không có nghĩa engine impact đã hỗ trợ các ngôn ngữ đó.
Aliases, reflection, dynamic dispatch, service URL động và hạ tầng ngoài repo còn
có thể unresolved. Khai báo config không chứng minh hệ thống đang chạy.

`coverage.read_files` là số nguồn đọc được khi biết; `indexed_files` là số file
được dùng cho discovery tĩnh, `ast_files` là số file đã đọc cú pháp. Các số này
khác nhau; tải đủ file không chứng minh hiểu đầy đủ kiến trúc. Partial và phần
chưa hỗ trợ luôn được giữ, không đổi unknown thành không có quan hệ.

## Gemini và consent

Preview cho phép duyệt một lần danh sách file trong cùng snapshot, không phải
quyền đọc toàn bộ mọi commit tương lai. Manifest có file ID/path/content hash và
limits. Backend giữ consent bất biến 24 giờ, đối chiếu hash trước dispatch.

- Tối đa tám bước đọc và một synthesis; yêu cầu đọc thêm cũng là generation.
- Mỗi bước tối đa năm file/9.000 byte; excerpt 4.500 byte, tổng tối đa 72.000 byte.
- Giữ 8.192 input/2.048 output token cho evidence, 6.144 input/4.096 output cho synthesis.
- Model chỉ trả evidence_requests gồm file ID và dòng bắt đầu. Backend chọn đọc;
  không cấp tools, shell, URL hoặc external retrieval cho model.
- Ngoài allowlist, sai SHA/hash hoặc hết hạn phải có preview/consent mới.
- Context cân bằng ứng dụng/vai trò và có nguồn chưa được detector nhận diện.
- Schema, IDs, evidence, basis và nội dung được kiểm. Test/example không được
  dùng riêng để khẳng định production runtime. Citation hợp lệ chưa chứng minh
  tuyệt đối một diễn giải đúng.
- Claim mới hoặc thay đổi ý nghĩa từ AI mang nhãn inferred; cạnh suy luận nét đứt.
  Synthesis chỉ tổ chức claims đã biết. Không dùng graph trình bày để tính impact.
- Partial AI revision được lưu sau bước hợp lệ; lỗi provider giữ static và revision cũ.
- Một attempt/step; dispatch chưa rõ không gửi lại. Giữ ledger/quota/model hiện có,
  cost unknown không thành 0, reservation không thành actual cost.

Client v2 phải echo preview_id; client cũ thiếu ID bị chặn trước dispatch. API legacy
vẫn giữ contract riêng; không tự đổi nhãn artifact module cũ thành semantic system.

## Migration, renderer và vận hành

Migration `20261201_24` bổ sung profile/progress cho jobs và bảng consent. Các bảng
source/document/step cũ tiếp tục giữ artifact bất biến có version. Runtime chỉ có
SELECT/INSERT trên consent và nguồn/document; không có DDL. Upgrade local dùng
`scripts/auth/migrate_local.py`, kiểm container ownership và backup trước migration.

Giữ native Archify pin/provenance/license. Canvas tối đa 150 node, có scope, view,
truncation, danh sách bàn phím và SVG/PNG/JSON/PDF. Iframe không allow-same-origin,
connect-src none; host kiểm origin/window/nonce/ID. Secret ở backend, không trong bundle.
Ruff sản phẩm: `ruff check .`; bản skill third-party đã pin tại
`.agents/skills/ui-ux-pro-max` được loại riêng khỏi lint trong `pyproject.toml`,
tương tự dependency cài sẵn. Không sửa nguồn upstream hoặc nới rule cho mã sản phẩm.

Nghiệm thu và các gate thực tế xem `docs/development/architecture-v2-handoff-20261201.md`.
