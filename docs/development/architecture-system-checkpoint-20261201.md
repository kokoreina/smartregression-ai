# Checkpoint kiến trúc hệ thống — 01/12/2026

Bàn giao và kết quả cuối: [architecture-system-handoff-20261201.md](architecture-system-handoff-20261201.md).
Contract/vận hành: [system architecture](../contracts/system-architecture.md).
Kế hoạch gốc: [architecture-system-plan-20261201.md](architecture-system-plan-20261201.md).

## Trạng thái để tiếp tục

- Local implementation và kiểm tra đã có. Gate Gemini thật **chưa đạt**: một
  generation HTTP 503, giữ reservation chưa rõ và bản static, không tự gửi lại.
- Không công bố toàn Sprint 3 hoặc nghiệm thu độc lập. Walkthrough nghiệp vụ do
  Gemini diễn giải chưa có output live để nghiệm thu.
- Worktree D:\smart-regression-ai\var\main-latest-20261121; HEAD
  a0acdcd4eded3f19cb7fc796fbebd23092192325, branch feat/chatbot-support-20261121.
- Baseline 955 file + tracked.patch được giữ trong var/architecture-system-20261201/baseline.
  Manifest cuối cùng ở final-change-manifest.json. Không có baseline file bị mất.
- Migration20261201_23 đã áp dụng sau backup. Không rewrite DDL của migration đã áp.
  Parser facts là internal immutable document; source cache và facts resume offline.
- New routes /api/v1/projects/{id}/architecture/system; module/research artifacts cũ
  không đổi nghĩa. Native Archify đã pin, có CSP/opaque iframe và fixed print hook.
- Kicks project9314016c-5197-419b-82e9-2aca3e2b720a, commit
  933ae6f1580c9d29aa621ff86e4c04c97506a3c6.850 entries,464/469 sources,
  74 components,38 relationships; source coverage partial được giữ.
- Unit1087 pass; PG full217 pass/4 skip (harness pass); focused lifecycle/facts/offline
  suites pass; browser regression40 pass +1 setup-timeout rerun pass; hai browser
  rehearsals cuối pass, không page error. PDF cuối2 trang đã xem qua rendered PNG.
- Evidence paths/lệnh đầy đủ trong handoff. Các run fail sớm vẫn được giữ để audit,
  không dùng chúng làm bằng chứng pass.
- FE5173, BE8000/product, DB persistent loopback và metadata worker hiện có.
  Runtime manifest var/architecture-system-20261201/services.json, backend-release logs.
- Không commit/push/merge/public deployment, không reset hoặc cấp thêm quota/ledger.

## Khi chạy lại

Python D:\smart-regression-ai\.venv\Scripts\python.exe; Node E:\nodejs\node.exe.
PYTHONPATH=.;backend/src, portable Git nếu cần. Unit tests bỏ
SMARTREGRESSION_WEB_ENV_FILE; các lệnh operator dùng ignored var/auth/web.env.
Không in secrets. TEMP/TMP/cache/profile test nằm trong dự án.

Đừng lặp generation503 hoặc reset account/ledger. Đọc request/step và ledger hiện có
trước khi xử lý gate live. Budget, model và consent của kiến trúc giữ nguyên; fallback
chatbot không tự áp vào pipeline này. Chỉ dừng đúng owned PID sau kiểm tra idle.
