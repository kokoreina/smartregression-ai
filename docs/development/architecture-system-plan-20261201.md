# Kế hoạch: kiến trúc hệ thống có bằng chứng và giao diện Archify

Ngày lập: 01/12/2026. Đây là kế hoạch triển khai, chưa phải kết quả nghiệm thu.
Không gọi Gemini, sửa dữ liệu người dùng hoặc thay code sản phẩm trong lần khảo sát này.

## 1. Đầu ra và các lựa chọn đã xác nhận

Người dùng nhập repo public, mở **Kiến trúc**, hiểu được dự án gồm những phần gì,
phần nào giao tiếp với phần nào và một yêu cầu đi qua hệ thống như thế nào.

- Tổng quan dễ đọc; bấm nhóm để xem sâu, không đưa mọi file lên một canvas.
- Có Frontend, Backend, Database, Security, External Services, Infrastructure khi
  có bằng chứng. Số nhóm/thành phần phụ thuộc repo, không có template bắt buộc.
- Worker, hàng đợi, thư viện, CLI hoặc bộ công cụ có thể có vai trò riêng. Không
  biến repo chỉ frontend, thư viện hoặc skill thành hệ thống web đủ tầng.
- Phân tích tĩnh trên toàn phạm vi nguồn được hỗ trợ, rồi Gemini tổng hợp nhiều
  gói có giới hạn, preview và consent rõ ràng.
- Nhãn tiếng Việt; giữ tên công nghệ, service, giao thức và identifier chính xác.
- Tổng quan logic chung; mở riêng Local/AWS Dev/Production khi có dữ liệu. Không
  trộn tài nguyên của nhiều môi trường thành một hệ thống đang chạy.
- Repo nghiệm thu chính: https://github.com/PTienhocSE/Kicks-Shoes-AWS.
- Giữ React/FastAPI/PostgreSQL/Gemini, cơ chế session/owner/quota/sync hiện có.
- Không commit/push/merge, cài cloud, chạy repo đầu vào hoặc đổi GitHub permissions.

Hình 2–3 do người dùng cung cấp là chuẩn tham chiếu về cách đọc: nhóm có khung,
thành phần có loại/biểu tượng, mũi tên có ý nghĩa, luồng chính và các nhánh phụ.
Mục tiêu là dùng engine và ngôn ngữ trình bày Archify trên dữ liệu thật của repo.
Không sao chép các thành phần AWS/database trong hình sang repo không có chúng.

## 2. Khảo sát đã thực hiện

Worktree: `D:\smart-regression-ai\var\main-latest-20261121`.
Branch `feat/chatbot-support-20261121`, HEAD
`a0acdcd4eded3f19cb7fc796fbebd23092192325`; nhiều chỉnh sửa local phải được giữ.

### 2.1. Vì sao hiện tại chỉ có các ô rời

1. `core/explorer/architecture.py:preview_sources` chọn tối đa 5 trích đoạn, tổng
   khoảng 20 KiB, ưu tiên README/manifests. Đây là context nhỏ, không phải hiểu toàn repo.
2. `static_meaning` tạo một thành phần cho mỗi trích đoạn và đặt `connections=[]`.
   Năm ô quan sát được là các thẻ bằng chứng, chưa phải kiến trúc hệ thống.
3. `ArchitectureMeaning` giới hạn 16 thành phần/24 cạnh; chưa có nhóm, deployment
   views hoặc mô hình luồng hệ thống đầy đủ; thiếu loại security/cloud/messagebus.
4. `web_index.py` ưu tiên `.py`/`.js` và một danh sách docs/config. JSX/TSX,
   Terraform và nhiều cấu hình hạ tầng chưa được thu thập như nguồn kiến trúc.
5. `diagram_layout.py` chỉ lấy geometry Archify. `DiagramCanvas.tsx` vẽ lại card
   React riêng và không giữ các khung, kiểu node, nhãn và tương tác native đầy đủ.
6. Prompt Gemini hiện thiên về 5–10 thành phần; context và output nhỏ nên chưa
   phù hợp với một repo nhiều tầng. Chỉ tăng số node hoặc sửa prompt không đủ.

### 2.2. Archify thực sự cung cấp gì

Bản nguồn đã có tại `D:\smart-regression-ai\external\archify`, pin
`fe63737a0e06dc59db4d4e0f11e44bd4c0ff6ffd`, khớp bản renderer vendored.
Đã đọc SKILL, repository-authoring, authoring-defaults, schema/examples kiến trúc,
Code Analysis README/architecture/usage, adapter selector, TS extractor và module graph.

- **Workflow đọc repo:** lần theo entrypoint → caller → xử lý → I/O → nơi nhận;
  phân biệt cấu hình, tài liệu, hành vi có code và phần chưa xác minh.
- **Code Analysis:** trích xuất dependencies/calls có giới hạn, gom module, giữ
  source evidence và coverage. Một lần chạy chọn một adapter; mixed-language cần
  orchestration. Module graph không tự suy ra hoàn chỉnh topology FE/BE/cloud.
- **Renderer/viewer:** semantic component types, boundaries, routing, label fitting,
  showcase validation, source cards, drilldowns, guided views và exports.

Skill là workflow cho AI/agent; cài skill không tự làm backend FastAPI hiểu mọi
repo. Phải chuyển workflow thành pipeline có dữ liệu, contracts và kiểm thử.
Tái sử dụng chọn lọc, giữ pin/provenance/Apache-2.0, MIT và third-party notices
theo từng phần; không sao chép nguyên server/CLI maintenance của Archify vào web app.

### 2.3. Repo nghiệm thu chính

Khảo sát public metadata và các file được chọn, không thực thi code:

- Default branch thực: **kicks-production**, SHA quan sát:
  `933ae6f1580c9d29aa621ff86e4c04c97506a3c6`.
- Cây recursive: **850 entries**, không truncated; gồm **155 JSX** và **44 Terraform**.
- `frontend/package.json`: React/Vite và các thư viện giao diện/client.
- `backend/package.json`: Express, Mongoose, JWT, AWS SDK, Bedrock, S3, DynamoDB,
  thanh toán/email/media integrations. Dependency là dấu hiệu, chưa đủ chứng minh
  từng integration thuộc luồng chạy mặc định.
- Các file đã đọc sâu hơn có `mongoose.connect` trong config database;
  `RetrieveAndGenerateCommand`/`PutCommand` trong Lambda bedrock-chat;
  `jwt.verify` và Secrets Manager client trong jwt-authorizer. Đây là bằng chứng
  cho các thao tác tại file đó; vẫn phải nối với caller/route/environment trước
  khi khẳng định một luồng đầy đủ từ frontend đến dịch vụ.
- `infra/terraform/environments/production/main.tf`: khai báo các module network,
  ALB, DynamoDB, ECS và autoscaling.
- AWS Dev có cấu hình riêng: CloudFront/WAF, Cognito, API Gateway/authorizer,
  Lambda, ECS, DynamoDB, S3 và các tài nguyên vận hành khác. Phải truy vết wiring,
  điều kiện và placeholder trước khi quyết định thành phần nào vào sơ đồ chính.
- Không suy ra tài nguyên đã triển khai AWS chỉ vì Terraform khai báo nó.

Khảo sát này phục vụ lập kế hoạch, chưa phải sơ đồ đã xác thực toàn bộ repo.
Khi triển khai phải pin lại HEAD hiện tại, đồng thời giữ fixture của SHA trên để
kiểm tra lặp lại; cập nhật branch sau này không làm thay expected fixture cũ.

## 3. Thiết kế pipeline đích

GitHub metadata đã cache → pin SHA → manifest toàn scope → tải chọn lọc/checkpoint
→ facts kiến trúc → trace liên kết qua nhiều file → gói bằng chứng được cho phép
→ Gemini tổng hợp → kiểm schema/evidence/quan hệ → Archify native render
→ kiểm hình học/browser → lưu artifact bất biến → tổng quan/drilldown/flow.

### 3.1. Dữ liệu nguồn và phạm vi

- Tách profile kiến trúc khỏi engine impact Python/JavaScript và report nghiên cứu.
- Giữ các trần web hiện hành làm điểm xuất phát: metadata 5.000 entry, tối đa
  2.000 file được chọn/16 MB, 1 MB/file; tải lô 250 file/4 MB, bốn kết nối.
  Profile kiến trúc phải tính rõ cả docs/config/source trong ngân sách của nó.
- Thêm JSX/TS/TSX, manifests/workspace config, routes, auth/client/storage wiring,
  Dockerfile/Compose, workflow CI, YAML/JSON/TOML và HCL/Terraform vào manifest phù hợp.
- Giữ symlink/submodule trong inventory, không đi theo đích. Loại binary, ZIP,
  build/vendor/generated, credentials, Terraform state/plan và file ngoài snapshot.
- Không tải hoặc thực thi Terraform module từ URL trong repo. Chỉ theo module local
  trong snapshot; module ngoài được ghi là tham chiếu cấu hình chưa đọc implementation.
- Ghi counts đọc được/bỏ qua/chưa hỗ trợ; phân biệt inventory completeness và độ
  bao phủ facts/AI. Không gọi việc gửi 20 đoạn trích là AI đã đọc toàn bộ repo.
- Vượt trần: báo partial rõ theo app/subproject; không âm thầm tăng giới hạn hay
  cắt theo thứ tự alphabet rồi kết luận đủ kiến trúc.

### 3.2. Facts và suy luận có kiểm soát

Tối thiểu hỗ trợ AST/source adapters Python và JS/JSX/TS/TSX, cùng bộ đọc cấu hình
ở trên. Có thể tái sử dụng parser bundled và extraction/module algorithms của
Archify sau kiểm tra dependency/license/isolation. SDK luôn bundled; không nạp SDK,
plugins hoặc executable từ repo đầu vào. Ngôn ngữ khác có inventory/docs/config
evidence và coverage riêng; không nhận là đã hiểu mọi call/runtime của chúng.

Facts cần gồm: app/workspace, entrypoint, route registration, network client,
auth enforcement, database connection/operations, queue/worker, external SDK call,
deployment resource/module, CI build/deploy reference và điều kiện môi trường.

- Package import chỉ là candidate. Theo call site và wiring để xác nhận I/O/quan hệ.
- `depends_on`, IAM permission, import và HTTP call là các quan hệ khác nhau.
- Middleware auth là vai trò bảo mật logic; không tự biến thành server auth riêng.
- Security group/VPC là boundary cấu hình; không thay bằng nhóm màu Security.
- Không biến React component thành một microservice; không biến thư mục backend
  thành nhiều process nếu chưa có bằng chứng entrypoint/deployment.
- Trường hợp nhiều DB/AI/payment adapter: phân biệt default/optional/legacy/unknown.
- Mỗi facts/claim giữ repo, SHA, blob hash, path/range và extractor revision.

### 3.3. Mô hình kiến trúc mới

Tạo contract phiên bản riêng, ví dụ `system_architecture/1`; không đổi nghĩa
`ArchitectureArtifact` v2 hoặc canonical reports hiện có.

| Đối tượng | Nội dung |
| --- | --- |
| Component | Vai trò, công nghệ, loại, app/process khi biết, sources, trạng thái bằng chứng. |
| PresentationGroup | FE/BE/DB/Security/External/Infra/Worker… có thành viên; không mặc nhiên là network boundary. |
| DeploymentBoundary | Environment, trust/runtime/hosting boundary có bằng chứng cấu hình. |
| Relationship | Actor, target, hành động, protocol nếu biết, điều kiện, loại sync/async/I/O/config và evidence. |
| Flow | Điểm vào, chuỗi bước, nhánh/điều kiện/đường trả về; không phải danh sách cạnh sắp alphabet. |
| View | Tổng quan, từng nhóm, Local/AWS Dev/Production và các flow có ID ổn định. |
| Coverage | Đã đọc/chưa đọc/bỏ qua, adapter limitations, unresolved claims và môi trường chưa xác minh. |

Phân biệt source/configuration/documentation/inferred. Claims suy đoán hoặc mâu
thuẫn không được hòa vào luồng chính như facts đã xác minh. Một nhóm không có
thành viên được hỗ trợ thì không xuất hiện. Không có số nhóm/node cố định để đạt.

### 3.4. Gemini nhiều gói

- Dùng model/key backend hiện có, không đưa key lên frontend và không đổi provider.
- Backend lập kế hoạch gói theo subsystem/flow và unresolved questions; không cắt
  mỗi thư mục thành một ngữ cảnh độc lập làm mất liên kết xuyên module.
- Preview cho biết phạm vi, danh sách file/range, số gói/lượt tối đa và giới hạn.
  Metadata/excerpts có consent tách biệt; job chỉ dùng phạm vi đã đồng ý.
- Gợi ý trần kỹ thuật ban đầu: tối đa **10 generation/job**, gồm tối đa 8 gói đọc
  hiểu, 1 tổng hợp và 1 sửa output nếu còn ngân sách và trạng thái lượt trước rõ.
  Đây là giới hạn đề xuất triển khai, không phải ngân sách mới đã được cấp.
- Mỗi gói giữ 8.192 input tokens, 20 KiB excerpt; output phân tích tối đa 2.048,
  tổng hợp tối đa 4.096 gồm thinking/output. Preflight tính lại worst-case theo
  giá/model hiện có; trần per-call/account/campaign/ledger hiện hành vẫn ràng buộc.
- Một generation attempt mỗi step; không tự retry timeout/unknown-billed. Dừng AI
  đúng quota, giữ facts/static diagram và checkpoint. Không reset ledger/tự cấp grant.
- Lượt tổng hợp nhận facts và evidence IDs đã kiểm tra; không phải chỉ nhận các
  tóm tắt tự do rồi để mất nguồn. Dedupe aliases, giữ provenance từng claim.
- Tái mở sơ đồ, drilldown hoặc đổi theme không gọi model. Đọc kết quả step đã lưu
  khi resume; bước có chi phí chưa rõ không tự phát lại.
- Hạ tầng chưa khai báo/đường đi chưa chứng minh nằm trong limitations, không tự
  thêm Redis/Kafka/AWS/RDS hoặc “FE gọi DB trực tiếp” để làm hình đẹp.

## 4. Renderer và trải nghiệm

### 4.1. Giữ native Archify ở chế độ Kiến trúc

Không tiếp tục chỉ lấy tọa độ rồi dựng card rút gọn. Dùng candidate/renderer/viewer
native và profile showcase, giữ card types, nhãn, route, legend, view và export.
Đóng inspector mặc định để sơ đồ đủ rộng. Giữ nhận diện SmartRegression ở app shell.

Adapter hiện tại phải mở rộng hoặc tách riêng cho architecture-system. Bản Archify
đang pin chỉ có boundary kinds `region`/`security-group`: cần lớp PresentationGroup
riêng và patch/adapter có version cho khung FE/BE/DB theo semantic category. Không
giả nhóm Frontend là AWS region hoặc gán mọi thành phần thành Backend để né schema.
Giữ code upstream/provenance và patch riêng có test; không sửa vendor tùy tiện.

Iframe/native viewer cần sandbox và CSP; nội dung model chỉ là dữ liệu escape.
Không đưa session/CSRF/GitHub/Gemini token vào artifact. Source links và drilldowns
được host app kiểm owner, ánh xạ từ IDs hợp lệ. Message bridge kiểm frame source,
schema, nonce và payload; không cấp tùy ý URL, script, form, popup hoặc network.
Nếu dùng allow-scripts trên sandbox thì không đồng thời mở same-origin quyền rộng.
Chỉ bật downloads cho export cần thiết; kiểm thử lại CSP và bridge thực tế.

### 4.2. Cách đọc và điều khiển

- Tổng quan có nhóm/thành phần/đường nối, không phải sáu ô chỉ ghi FE/BE/DB.
- Chọn nhóm mở các subsystem có liên quan; chọn node/cạnh mở giải thích + bằng chứng.
- Mũi tên có động từ và điều kiện: gửi yêu cầu, kiểm token, đọc dữ liệu, ghi đơn
  hàng, tải ảnh, gửi email… chỉ khi được nguồn hỗ trợ.
- Flow selector chọn các luồng thật được phát hiện; highlight theo từng bước, có
  nhánh và return cần thiết. Không tuyên bố đây là runtime trace đã chạy.
- Local/AWS Dev/Production có bộ thành phần/kết nối riêng; luồng application chung
  không bắt người đọc tự giải cấu hình Terraform.
- Kính lúp/phóng to, vừa khung, toàn màn hình, danh sách bàn phím và breadcrumb quay lại.
- Khi nguồn/AI/layout lỗi, giữ bản thành công cũ; tách trạng thái Đang đọc/Chưa đủ
  thông tin/Bản tĩnh/AI đã tổng hợp. Không hiển thị năm thẻ đọc tài liệu như kiến trúc hoàn chỉnh.
- GitHub có head mới: banner và nút đọc/cập nhật rõ, không âm thầm đổi sơ đồ hoặc gọi AI.

## 5. Các gói triển khai tuần tự

Mỗi gói giữ checkpoint: input SHA/profile, file/migration thay đổi, command/evidence,
AC đạt, phần pending và điểm bắt đầu gói sau. Không đánh Done chỉ vì test fixture cũ pass.

| Gói | Công việc và đầu ra | Gate chuyển bước |
| --- | --- | --- |
| AR-00 | Chụp baseline; pin Archify; đăng ký skill phạm vi dự án nếu cần bằng installer, không sửa global rules; dựng 3 prototype native bằng facts fixture (full stack/FE-only/toolkit). | Có đối chiếu reference Archify, đủ khung/flow và bản ghi khác biệt được phép; không còn template 5 ô. |
| AR-01 | Contract system architecture, evidence/coverage/views; OpenAPI/TS; thiết kế lưu artifact/job/steps và reader v2/v3. | Fixtures/schema hợp lệ, sai evidence/owner/view bị chặn; không sửa generated tay. |
| AR-02 | Profile acquisition kiến trúc; JSX/TS/Terraform/config; checkpoint/hash/retention; inventory honest. | Repo Kicks ở SHA pin đọc được nguồn cần thiết; symlink/ZIP/secret bị loại đúng; reload/resume không mất dữ liệu. |
| AR-03 | Static detectors, app/runtime ownership, source call/config graph và môi trường. | Golden fixtures độc lập phân biệt FE/BE/DB/auth/external/infra; package chưa dùng không thành service; Dev/Prod không trộn. |
| AR-04 | Map static facts sang components/groups/boundaries/flows có nguồn. | Có sơ đồ tĩnh hữu ích, không ép connectedness bằng cạnh đoán; thiếu bằng chứng báo đúng. |
| AR-05 | Gemini multi-step, context preview/consent, validation và quota/resume. | Mỗi claim có nguồn đúng; failure giữ static; không vượt trần hoặc gửi dữ liệu ngoài consent. |
| AR-06 | Native Archify adapter/viewer/grouping, routing/readability, sandbox, source bridge và export. | Canvas giống reference ở card/nhóm/route/legend; validate hình học/browser; nguồn được kiểm quyền. |
| AR-07 | UI tổng quan, drilldown, environment/flow selector, provenance và trạng thái. | Người dùng mở repo không cần SHA; back/reload/commit update đúng; mở lại không có AI call. |
| AR-08 | Tích hợp PG/migration/cache keys, admission/leases, legacy/source-sync compatibility. | Fresh/populated upgrade, owner isolation, restart/restore, idempotency và stale response đạt. |
| AR-09 | Nghiệm thu Kicks + fixtures + live Gemini; tài liệu, screenshots/trace/exports và bàn giao. | Đủ evidence thực; thiếu live/quota phải ghi pending, không dùng mock thay live. |

AR-01 định nghĩa integration contracts sớm; AR-08 là gate tích hợp, không phải để
đến cuối mới thiết kế data/API. Các gói thực hiện trên cùng luồng đã kiểm chứng;
không yêu cầu tự khởi agent khác hoặc viết chồng shared contracts.

### Bề mặt code dự kiến

- Backend: modules mới cho architecture discovery/facts/assembly/validation; adapter
  Archify code-analysis/native rendering; refactor orchestration trong
  `application/repository_jobs.py`, `adapters/llm/architecture.py` và composition.
- Contracts: mô hình mới trong `contracts/architecture_system.py`; giữ reader cũ,
  API dưới `/api/v1/projects/{id}/architecture` và version-aware artifact endpoints.
- Persistence dự kiến: `web_architecture_jobs`, `web_architecture_job_steps`,
  `web_architecture_documents`; mỗi AI step liên kết request/quota hiện có. Chốt
  migration additive sau kiểm tra schema head lúc bắt đầu, không sửa migration đã áp dụng.
- Frontend: panel kiến trúc mới và native viewer bridge, dùng lại project sync,
  consent/error/shared components. Cấu trúc và Thay đổi & ảnh hưởng giữ engine riêng.
- Native artifact bất biến theo owner/project/repo/SHA/profile/evidence digest/
  prompt-model/renderer revision/locale/environment. View selection chỉ là state.
- Một heavy job/account, tối đa hai/backend theo cơ chế PG hiện có. Child steps
  chia sẻ quyền admission của parent; không đếm chồng làm parent tự chặn AI step.
  Worker metadata GitHub không được biến thành worker phân tích/AI.

## 6. Bộ nghiệm thu bắt buộc

### 6.1. Kicks-Shoes-AWS

1. Nhận đúng default branch `kicks-production`, giữ artifact đúng SHA.
2. Đọc frontend JSX, Express entry/routes/middleware, storage/external clients và
   Terraform; không chỉ dùng README hoặc 5 file đầu.
3. Nhận diện React/Vite và Express từ manifests + entry/wiring; MongoDB/Mongoose,
   DynamoDB, storage, AI/payment/email được xác nhận và phân loại qua chỗ gọi thật.
4. Trace ít nhất một luồng chính có bằng chứng end-to-end (ví dụ duyệt/sử dụng giỏ
   hàng hoặc đặt hàng), một luồng auth và một luồng tích hợp nếu code hỗ trợ.
   Chốt expected chính xác từ source trước khi viết golden test, không dựa vào câu trả lời Gemini.
5. Tách application topology và AWS deployment. CloudFront/ALB/ECS/Lambda/API
   Gateway/DB/security chỉ xuất hiện trong đúng view/condition được nguồn hỗ trợ.
6. AWS Dev và Production giữ các khác biệt thật. Placeholder/comment/archived
   plans/dependency chưa dùng không thành tài nguyên đang chạy.
7. Đọc được nhóm và nhãn chính ở viewport 1440px; nhấn cạnh giải thích được caller,
   receiver, dữ liệu/hành động và source. Không cần phóng to mới đọc nhãn cơ bản.
8. Mở lại/drilldown/export không gọi Gemini; version mới không ghi đè bản đã lưu.

### 6.2. Fixtures độc lập

- FE-only: không có backend/database giả; external API chỉ khi code gọi.
- BE-only: routes/auth/storage có thật; không tạo web UI tưởng tượng.
- Library/CLI/toolkit và abc hiện có: mô tả đúng chức năng; không ép thành web stack.
- Full stack: HTTP request, middleware, persistence, worker/queue và external adapter.
- Monorepo nhiều FE/BE; nhiều DB; cùng technology nhưng khác process/ownership.
- Không có DB, package DB không dùng; Terraform module ngoài, placeholder, biến thiếu.
- Env khác nhau, auth logic khác security boundary, runtime path khác CI deploy path.
- Dynamic/unresolved call, syntax lỗi, unsupported language, scope lớn và partial reads.
- Source/comment/SKILL/README cố chỉ đạo AI; output bịa node/edge/evidence/protocol;
  URL/script/XSS injection trong nhãn và source links.

### 6.3. Gates kỹ thuật và hình ảnh

- Backend unit/API + PostgreSQL integration; lease/restart/concurrency/quota.
- Ruff check/format, exporter `--check`, frontend contracts/lint/typecheck/build.
- Browser thật: 390/768/1440/1920, light/dark, bàn phím, focus, zoom 200%, reduced motion.
- Native layout quality: không chồng node/chữ; cạnh không xuyên node; nhãn không
  đè nhau/khung; mũi tên đúng hướng; regroup/split view trước khi thu chữ quá nhỏ.
- Đối chiếu ảnh canvas native Archify và SmartRegression cùng candidate/viewport;
  ghi rõ khác biệt do app shell, ngôn ngữ, accessibility và grouping adapter.
- Export SVG/PNG/JSON/PDF giữ SHA/views/evidence/giới hạn; bản export không chứa key.
- Hai tài khoản không đọc job/artifact/source/export của nhau; archived không tạo job.
- Consent enforcement ở backend; iframe không tự gọi API/navigate/đọc cookie.
- Live Gemini riêng sau consent và quota preflight; ghi model/usage/context coverage.
  Mock chỉ dùng failure/replay tests; live gate không đạt thì chưa chốt hoàn thành AI.

## 7. Điều kiện hoàn thành và giới hạn

Hoàn thành khi repo Kicks và fixtures cho ra kiến trúc khác nhau theo nguồn thật,
có nhóm và luồng đọc được theo phong cách Archify, API/DB/UI xuyên suốt, security/
compatibility/browser đạt và có ít nhất một kiến trúc live Gemini đã kiểm chứng.
Không dùng số test đã pass của đợt trước làm bằng chứng rằng sơ đồ mới đúng ý người dùng.

Không thể suy ra đầy đủ hệ thống đang chạy chỉ từ source: private services ngoài
repo, secret configuration, dynamic dispatch, Terraform state hoặc hạ tầng triển
khai ngoài repo cần bằng chứng khác. Sơ đồ nói rõ dữ liệu đã đọc và phần chưa xác
minh; không tự dùng AWS credentials, quét cloud account hoặc chạy ứng dụng đầu vào.

Đây là nâng cấp riêng phần kiến trúc; không tự công bố toàn Sprint 3 đã hoàn tất.
Kế hoạch do Codex hỗ trợ khảo sát/soạn; chưa có review hay nghiệm thu độc lập.
