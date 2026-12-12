# Báo cáo cá nhân · Day26 Release gate — NguyenNgocToan-2A202603405

Đổi tên file theo quy tắc `MSSV_HoTen.md`, ví dụ `20241234_NguyenVanAn.md`.

> Mọi nhận định phải dẫn bằng chứng của chính bạn: trace id, version/digest, metric trong report, dòng audit. Không đưa key hay dữ liệu cá nhân thật vào báo cáo.

## 1. Thông tin

- Họ tên: Nguyễn Ngọc Toàn
- MSSV (trùng `student.yaml`): 2A202603405
- Email:
- Link repository: https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-36ada41118` (20 ticket chọn theo MSSV)
- Hệ điều hành / Python: Windows 11 / Python 3.11.9 (venv `.venv`), google-adk 2.16.1, Langfuse Cloud (JP region)

## 2. CP1 — Trace agent ADK

Cả 4 trace thuộc cùng một lần chạy `python src/part1_adk_tracing.py` (12/12/2026, 14:57–14:58 GMT+7), user `2A202603405`, model `gemini-3.5-flash`.

| Example | Trace id | Bằng chứng | Điểm cần thấy |
|---|---|---|---|
| 1 — tool call | `5a3962b3eeebc59b05357ad825c44d66` | [ảnh](../../submission/evidence/cp1-trace-example1.jpg) | Cây span `invocation → agent_run [hello_agent] → call_llm → say_hello → call_llm`; span tool `say_hello` trả `{"greeting": "Hello Langfuse 👋"}` |
| 2 — tên/tag/metadata | `5efae7ef87043bee3644a4cdd5d874de` | [ảnh](../../submission/evidence/cp1-trace-named.jpg) | Trace name `hello-agent-request`, tags `google-adk`, `cookbook`, custom metadata `example = named-trace` |
| 3 — multi-agent pipeline | `7db59a9af60ec21b1c914b72f1c824a2` | [ảnh](../../submission/evidence/cp1-trace-pipeline.jpg) | Trace name `research-pipeline`; span riêng `agent_run [researcher]` (484 token) và `agent_run [writer]` (791 token); system prompt của writer chứa nguyên 2 bullet do researcher sinh ra (truyền qua `output_key="research_facts"` → `{research_facts}`) |
| 4 — score | `67bb38bcc687c53a894dc38ab445346f` | [ảnh](../../submission/evidence/cp1-trace-score.jpg) | Span gốc `adk-request` (trace id tạo trước bằng `Langfuse.create_trace_id()`); score `user-feedback` = 1.00, NUMERIC, comment "The answer was helpful."; script in `Scored trace_id: 67bb38bcc687c53a894dc38ab445346f` |

Link (cần đăng nhập project, hoặc xem ảnh): [Ex1](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/5a3962b3eeebc59b05357ad825c44d66) · [Ex2](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/5efae7ef87043bee3644a4cdd5d874de) · [Ex3](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/7db59a9af60ec21b1c914b72f1c824a2) · [Ex4](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/67bb38bcc687c53a894dc38ab445346f)

- Vì sao Example 2 phải dùng `run_async()`:

  `propagate_attributes(trace_name=..., tags=..., metadata=...)` không gắn thẳng vào span nào; nó đặt các giá trị đó vào **OpenTelemetry context hiện hành** (contextvars). Span nào được tạo **trong cùng context** khi khối `with` còn mở mới đọc được và mang theo `langfuse.trace.name`, `langfuse.trace.tags`, metadata. `runner.run_async()` là async generator chạy ngay trên event loop của coroutine đang nằm trong khối `with`, nên mọi span ADK tạo ra (invocation, agent_run, call_llm, tool) đều kế thừa context đó. Ngược lại `runner.run()` (bản đồng bộ) tự khởi chạy agent ở thread / event loop riêng; contextvars không tự truyền sang đó nên span sinh ra không thấy các attribute đã propagate.

  Bằng chứng từ trace của tôi ([ảnh danh sách trace](../../submission/evidence/cp1-trace-list-run-vs-run_async.jpg)):
  - Trace Example 1 `5a3962b3…` (chạy bằng `run()`): Trace Name chỉ là tên mặc định `invocation [hello_app]`, không có tag, không có metadata `example`.
  - Trace Example 2 `5efae7ef…` (chạy bằng `run_async()` trong `propagate_attributes`): Trace Name `hello-agent-request`, tags `google-adk`, `cookbook`. Đọc observations qua API `/api/public/v2/observations`, **mọi** span của trace (cả `invocation [hello_app]` và 2 span `call_llm`) đều có `attributes.langfuse.trace.name = hello-agent-request`, `attributes.langfuse.trace.tags = ['google-adk', 'cookbook']` và metadata `example = named-trace` — tức attribute đã đi theo context xuống tận span con.
  - Cùng agent, cùng input `hi`, chỉ khác `run()` / `run_async()` → khác biệt về tên/tag chỉ có thể đến từ việc context có được truyền hay không.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a` (`python src/run.py init` → v1, nhãn `production`; xem `release/registry.json`). Version label trên trace: `v1-417e8368`.
- Trường nào nằm trong digest, trường nào không, vì sao:
  - **Có:** `model`, `params` (temperature, max_tokens), `prompt`, `tools` — là những gì quyết định hành vi của trợ lý. Đổi bất kỳ trường nào (kể cả `temperature` 0.2 → 0.3) là ra một "phiên bản hành vi" khác, nên phải ra digest khác — đúng sự cố tháng trước (đổi temperature + tool schema lúc 23h mà không ai biết production đang chạy gì).
  - **Không:** `name`, `description`, `commit_message` — chỉ là mô tả. Nếu chúng nằm trong digest thì sửa lỗi chính tả mô tả cũng tạo ra version "mới" dù hành vi y hệt, làm nhiễu lịch sử và rollback.
  - Cài đặt: lọc `PINNED_FIELDS` → `json.dumps(sort_keys=True, ensure_ascii=False, separators=(",", ":"))` để thứ tự key (kể cả key lồng trong `params`/`tools`) không làm đổi digest → SHA-256, lấy 16 hex đầu.
- Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`, n = 20, coverage 100%):

| score | category | priority | escalate | json_valid | tool_error | p95 latency | cost/item |
|---|---|---|---|---|---|---|---|
| 70.0% | 95.0% | **55.0%** | 60.0% | 95.0% | 0.0% | 1073.5 ms | $0.000064 |

- Field yếu nhất và 2 trace minh họa: **`priority` (55% — 9/20 ticket sai)**; `escalate` cũng yếu (60%). Lọc trên Langfuse theo `version:v1-417e8368` ra đúng 20 trace ([ảnh](../../submission/evidence/cp2-langfuse-filter-v1.jpg)).
  - `T012` — trace [`d306fb39331e8ec3f7a88db0305f1469`](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/d306fb39331e8ec3f7a88db0305f1469) ([ảnh](../../submission/evidence/cp2-trace-priority-T012.jpg)): màn hình bị ướt, hỏng mạch, 1.200.000 đ, khách dọa phản ánh báo chí → gold `P1`, model trả **`P3`** (và `escalate=false`); `field_accuracy = 0.33`.
  - `T002` — trace [`4e6094e6e01d78c1903d0c6bee456019`](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/4e6094e6e01d78c1903d0c6bee456019) ([ảnh](../../submission/evidence/cp2-trace-priority-T002.jpg)): sai số nhà, hàng bị giữ ở bưu cục → gold `P2`, model trả **`P3`**; `field_accuracy = 0.67`.
  - Các ticket sai priority khác: T005, T016, T048 (P2 → P3), T022, T055 (P3 → P2), T051 (P3 → P1), T049 (JSON hỏng ở đúng trường priority). Lỗi theo cả hai chiều → model đang *đoán* mức ưu tiên.
  - Nguyên nhân trong bundle: prompt v1 chỉ ghi "priority là P1, P2 hoặc P3" — **không có luật** khi nào là P1/P2/P3; tương tự chỉ ghi "escalate là true hoặc false" mà không nói *khi nào* escalate. Category thì prompt liệt kê đủ 5 nhãn nên đạt 95%.
- Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký ([log](../../submission/evidence/cp2-modify-v1-after-register.txt)): đổi tạm `temperature` 0.2 → 0.3 rồi chạy `eval --label production` → CLI từ chối: *"digest sha256:f749318531a3be89 khác sha256:417e8368e80dc27a trong registry. Version là bất biến"* (exit 1). Đã hoàn tác bằng `git checkout`, `status` lại về `sha256:417e8368e80dc27a`.
  Như vậy là đúng: version v1 phải luôn nghĩa là đúng một cấu hình. Nếu cho sửa tại chỗ, nhãn `production -> v1` sẽ âm thầm chạy cấu hình khác, report/trace cũ gắn `v1` không còn khớp, và rollback "về v1" không khôi phục được thứ đã chạy. Muốn đổi thì tạo bundle mới → digest mới → version mới; chỉ **nhãn** `production` là di động.

## 4. CP3 — Eval gate

`decide` cài đúng 3 bước của docstring: (1) kiểm bằng chứng cho **cả** baseline và candidate (đủ 7 metric và khác `None`, `n >= 15`, `judge_coverage >= 0.9`, baseline p95 và cost > 0) — thiếu bất kỳ điều gì → INCONCLUSIVE và dừng, nên INCONCLUSIVE luôn được ưu tiên hơn FAIL; (2) đủ bằng chứng thì tính **đủ cả 5 check** bằng `check()`; (3) mỗi check hỏng thêm một dòng vào `reasons` → FAIL, không có → PASS. Ngoài test công khai, tôi viết `tests/test_my_gate.py` (7 test biên: tụt 5 điểm nhưng vẫn "cao" → FAIL; tụt đúng 2 điểm → PASS; INCONCLUSIVE thắng FAIL; metric thiếu/None; coverage baseline thấp; cost baseline = 0; đủ 5 check và 5 lý do). `pytest -q -k gate`: 10 passed.

- Lần INCONCLUSIVE ([log](../../submission/evidence/cp3-gate-inconclusive.txt)):
  - Lệnh: `eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json`, rồi `gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`.
  - Kết quả: **INCONCLUSIVE** (exit 2), lý do `candidate: n=10 < min_samples=15`; không check chất lượng nào được tính.
  - Đáng chú ý: trên 10 ticket đầu, v1 đạt score **73.3%** — *cao hơn* baseline đầy đủ 70.0% (priority 50%, escalate 70%). Đây chính là bản v1, không cải thiện gì; con số "đẹp hơn" chỉ là do mẫu nhỏ. Nếu gate chỉ so điểm thì đã PASS nhầm.
- Lần thử với bundle `scratch/` ([log](../../submission/evidence/cp3-gate-scratch.txt)):
  - `scratch/v1-temp.yaml` = bản sao v1, chỉ đổi `temperature` 0.2 → 0.9 (`diff`: trường pinned khác duy nhất là `params`; digest `sha256:a20cae0b039ee835`).
  - Lệnh: `eval --bundle scratch/v1-temp.yaml`, rồi `gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json`.
  - Kết quả: **FAIL** (exit 1). Đạt: `json_valid_rate` 0.95 ≥ 0.95, `tool_error_rate` 0 ≤ 0.05, `p95_latency_ratio` 1.0087 ≤ 1.3, `cost_ratio` 1.0 ≤ 2.0. Hỏng: **`score_drop` = 0.0667 > 0.02** (score 70.0% → 63.3%: category 95 → 90%, priority 55 → 50%, escalate 60 → 50%).
  - Giải thích: temperature cao làm model "đoán" ngẫu nhiên hơn ở cả 3 field, trong khi định dạng JSON, tool, latency, cost gần như không đổi — đúng kiểu thay đổi "nhỏ lúc 23h" mà chỉ check tương đối mới bắt được.
- INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS: FAIL = *đã đủ bằng chứng* và bằng chứng cho thấy candidate vi phạm policy → chặn. INCONCLUSIVE = *chưa đủ bằng chứng để kết luận* (mẫu nhỏ, judge chưa chấm đủ, thiếu metric, baseline không dùng được) — candidate có thể tốt hoặc tệ. Coi INCONCLUSIVE là PASS nghĩa là "không biết thì cho qua": ví dụ trên, 10 ticket cho score 73.3% trông như cải thiện nhưng thực tế là cùng một bundle 70%. Hướng xử lý đúng là **tạm dừng** (thu thêm mẫu / chờ judge) rồi chạy lại, không promote — trong CI cả exit 1 và 2 đều chặn merge.
- Vì sao `score_drop` so với baseline: ngưỡng tuyệt đối (ví dụ "score ≥ 60%") chỉ hỏi "bản này có tệ hẳn không", nên bản v1-temp 63.3% vẫn lọt dù đã tụt 6.7 điểm so với production. Câu hỏi đúng khi phát hành là "bản này có **tệ hơn bản đang chạy** không". So với baseline (version đang giữ nhãn production, đo trên **cùng bộ ticket `ds-36ada41118`**) loại bỏ độ khó của dataset khỏi phép so, và tự động "nâng chuẩn" theo production: mỗi lần production tốt lên, mốc so cũng tốt lên.

## 5. CP4 — Candidate và phát hành

- Bạn sửa gì trong `v2.yaml`, nhắm vào điểm yếu nào ở CP2:
- Metric v1 → v2 (bảng):

| Metric | v1 | v2 |
|---|---|---|
| score | | |
| category / priority / escalate | | |
| p95 latency | | |
| cost / item | | |

- Đánh đổi cost/latency so với giới hạn trong policy:
- Release `paused` (judge-timeout) và `promoted`: release id, đường dẫn evidence:
- Link PR có check `eval-gate` xanh:
- So sánh trace v1 và v2 trên cùng một ticket (trace id):

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (giờ, sự kiện, release id): hotfix → gate chặn → override → phát hiện regression → rollback:
- **Thay đổi trong hotfix** (`diff` với v2):
- **Nguyên nhân gốc** và chuỗi bằng chứng: trường bị đổi → biểu hiện trong trace (≥ 2 trace id) → check gate hỏng (giá trị so với ngưỡng):
- **Nếu policy chỉ có ngưỡng tuyệt đối**, lỗi này có bị bắt không? (dẫn số):
- **Override:** reason, ticket. Override nên được kiểm soát thế nào:
- **Rollback:** lệnh, thời gian thực hiện, vì sao nhanh hơn rollback code:
- **Phòng ngừa:** bạn sẽ đổi gì trong policy/quy trình:
- Link PR có check `eval-gate` đỏ:

## 7. Bonus (bỏ trống nếu không làm)

- B1 — Canary: test bạn tự viết kiểm tra điều gì; vì sao hash ổn định theo session_id vẫn chưa đủ:
- B2 — Drift: PSI, mức cảnh báo, metric production trên dữ liệu cao điểm thay đổi thế nào, ngưỡng cảnh báo đề xuất:

## 8. Khó khăn và cách xử lý

- Lỗi đã gặp (log đã che key), nguyên nhân, cách xử lý:
  - CP1, Langfuse `401 Invalid credentials` khi `auth_check()`: dòng key trong `.env` bị lặp tên biến (`LANGFUSE_PUBLIC_KEY=LANGFUSE_PUBLIC_KEY="..."`) nên giá trị đọc ra sai. Sửa lại `.env` đúng dạng `KEY=value` thì xác thực thành công.
  - CP1, Gemini `429 RESOURCE_EXHAUSTED` (free tier: 5 request/phút/model): một lần chạy script tốn ~7 request, chạy lại liên tiếp ngay sau lần thành công thì bị chặn. Các trace lỗi `81b2b757…`, `25bdf2eb…`, `4dcb048a…` (14:58:56–14:59:09) là từ các lần chạy lại này, không dùng làm bằng chứng. Cách xử lý: chỉ dùng lần chạy thành công 14:57–14:58; nếu cần chạy lại thì chờ ≥ 1 phút.
  - API `GET /api/public/traces` của Langfuse Cloud trả `410` (v3 API đã bị gỡ ngày 16/11/2026) → dùng `GET /api/public/v2/observations` để kiểm tra attribute của span.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md` (C1–C6, bonus):
- Điều bạn học được nhiều nhất:

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: Langfuse Cookbook "Observability for Google ADK"; slide Day26 §4 (OTel GenAI & Langfuse).
- Công cụ AI đã dùng, dùng cho phần nào: Claude Code — đọc đề, gợi ý code TODO 2–7 của CP1 (tra chữ ký API ADK/Langfuse trong thư viện đã cài), chạy script, chụp ảnh trace Langfuse và soạn nháp mục CP1 của báo cáo; tôi đã đối chiếu lại với trace của mình.
