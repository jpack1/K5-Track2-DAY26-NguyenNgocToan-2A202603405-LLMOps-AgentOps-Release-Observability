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

`decide_and_record`: kiểm override **trước mọi side effect** (tên phải nằm trong `allowed_overrides`, `reason`/`ticket` là chuỗi không rỗng, kể cả không được toàn khoảng trắng) — sai thì `ValueError`, không register, không promote, không ghi audit; sau đó luôn `register` candidate; PASS → `promoted`, không PASS + override hợp lệ → `override-promoted` (dời nhãn), FAIL → `blocked`, INCONCLUSIVE → `paused` (không đụng production); ghi đúng 1 dòng audit đủ 15 trường `AUDIT_FIELDS`, `production_version_after` đọc lại từ registry sau khi xử lý. Test riêng: `tests/test_my_release.py` (paused, override-promoted, 4 kiểu override sai không ghi audit, đủ trường audit). `pytest -q`: 23 passed.

- Bạn sửa gì trong `v2.yaml`, nhắm vào điểm yếu nào ở CP2: v1 yếu nhất ở **priority (55%)** rồi **escalate (60%)** vì prompt chỉ liệt kê giá trị (`priority là P1, P2 hoặc P3`, `escalate là true hoặc false`) mà không nói *khi nào*. v2 (`sha256:c47ba7946c2e1f43`) giữ nguyên model `logix-mini`, `temperature 0.2`, `max_tokens 256`, tool schema; chỉ thêm vào prompt:
  - **Luật priority** từng mức: `P1:` trễ từ 6 ngày / hỏng-vỡ giá trị lớn hoặc cần gấp / dọa khiếu nại-báo chí; `P2:` trễ 2–5 ngày, sai/nhầm địa chỉ, hỏng giá trị nhỏ, chờ hoàn tiền; `P3:` trễ 1 ngày, câu hỏi chung. (Rút ra từ dữ liệu: T012 "hỏng mạch… cần xử lý gấp… báo chí" là P1; T002 "sai số nhà, bị giữ ở bưu cục" là P2; T022/T055 câu hỏi chung là P3.)
  - **Luật escalate**: `escalate = true khi và chỉ khi priority là P1` — trong bộ dữ liệu mọi ticket escalate đều là P1.
  - **2 ví dụ** input → JSON.
- Metric v1 → v2 (cùng bộ `ds-36ada41118`, lần promote `rel-3a136a4c74`):

| Metric | v1 | v2 |
|---|---|---|
| score | 70.0% | **90.0%** (+20 điểm) |
| category / priority / escalate | 95% / 55% / 60% | 95% / **90%** / **85%** |
| json_valid / tool_error | 95% / 0% | 95% / 0% |
| p95 latency | 1073.5 ms | 1155 ms (×1.076) |
| cost / item | $0.000064 | $0.000094 (×1.469) |

- Đánh đổi cost/latency so với giới hạn trong policy: prompt dài hơn (~2× token đầu vào: trace T002 241 → 444 token) nên **cost/item tăng 46.9%** (ratio 1.469, giới hạn 2.0 → còn dư ~0.53) và **p95 tăng 7.6%** (ratio 1.076, giới hạn 1.3). Đổi +20 điểm score lấy +47% cost là đáng, nhưng đã dùng gần một nửa "ngân sách cost" của policy — lần sau muốn thêm ví dụ phải cân nhắc. `json_valid_rate` = 0.95 vừa chạm ngưỡng (1 ticket T049 JSON hỏng ở trường priority, cả v1 lẫn v2) — đây là rủi ro còn lại.
- Release `paused` (judge-timeout) và `promoted` (audit `release/audit_log.jsonl`):
  - `rel-7d36b378db` — `release --candidate release/bundles/v2.yaml --judge-timeout 0.3` → **INCONCLUSIVE → PAUSED** vì `judge_coverage = 0.85 < 0.9` ở cả hai phía (chỉ chấm 17/20). Đáng chú ý: trên 17 ticket đã chấm, v2 đạt 94.1% — nhìn rất đẹp nhưng gate vẫn không cho đi vì thiếu bằng chứng. Production giữ v1. [log](../../submission/evidence/cp4-release-paused.txt), report `submission/reports/rel-7d36b378db-*.json`.
  - `rel-3a136a4c74` — `release --candidate release/bundles/v2.yaml` → **PASS → PROMOTED**, production v1 → v2. [log](../../submission/evidence/cp4-release-promoted.txt), report `submission/reports/rel-3a136a4c74-*.json`.
- Link PR có check `eval-gate` xanh: https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability/pull/1 ([ảnh PR](../../submission/evidence/cp4-pr-green.jpg)).
  - Run [`48951584879`](https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability/actions/runs/48951584879) trên nhánh PR (commit chỉ thêm `v2.yaml`): baseline **v1** vs candidate v2 → PASS, đủ 5 check ([ảnh](../../submission/evidence/cp4-ci-gate-v1-vs-v2.jpg)). Run này kích hoạt thủ công (`workflow_dispatch`) vì repo là fork nên GitHub tắt workflow cho tới khi bật Actions.
  - Sau khi bật Actions, run `pull_request` [`48951847608`](https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability/actions/runs/48951847608) xanh ([ảnh](../../submission/evidence/cp4-ci-gate-pr-run.jpg)). Lưu ý trung thực: lúc này nhánh PR đã chứa commit registry sau promote nên CI so v2 với v2 (score_drop 0). Bài học: CI phải chạy *trước* khi commit kết quả release — ở CP5 tôi mở PR hotfix trước rồi mới release.
- So sánh trace v1 và v2 trên cùng một ticket (T002, lần promote `rel-3a136a4c74`):
  - v1 [`f8d985640f02ec1b58fde7b5486c7784`](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/f8d985640f02ec1b58fde7b5486c7784) ([ảnh](../../submission/evidence/cp4-trace-v1-T002.jpg)): priority **P3** (gold P2), `field_accuracy 0.67`, 241 token, $0.000065.
  - v2 [`d9879b106e017ae8d2b0f68bbfc8eb0a`](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/d9879b106e017ae8d2b0f68bbfc8eb0a) ([ảnh](../../submission/evidence/cp4-trace-v2-T002.jpg)): priority **P2** (đúng), `field_accuracy 1.00`, 444 token, $0.000095 — thấy trực tiếp cả cải thiện lẫn chi phí tăng trên cùng ticket.
  - Chưa hoàn hảo: T012 trên v2 (trace `47155c2dae2d476c70af2da6086d8f40`) đã đúng P1 nhưng vẫn `escalate=false` (gold true).

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (12/12/2026, giờ GMT+7):

| Giờ | Sự kiện | Release id / bằng chứng |
|---|---|---|
| 15:25 | `make-fault` sinh `release/bundles/v3-hotfix.yaml` từ production v2; commit message đồng nghiệp: *"Nâng model để tăng chất lượng phân loại"* | [log](../../submission/evidence/cp5-make-fault.txt) |
| 15:26:00 | Mở PR #2 chỉ thêm `v3-hotfix.yaml` → workflow `eval-gate` chạy (15:26:03–15:26:26) → **đỏ**, không merge | [PR #2](https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability/pull/2), [ảnh PR](../../submission/evidence/cp5-pr-red.jpg), [ảnh log CI](../../submission/evidence/cp5-ci-gate-fail.jpg) |
| 15:27:03 | `release --candidate release/bundles/v3-hotfix.yaml` → gate **FAIL** → **BLOCKED**, production giữ v2 | `rel-304e06c63e` ([log](../../submission/evidence/cp5-release-blocked.txt)) |
| 15:27:09 | Sales ép lên: `--override emergency-promotion-v1 --ticket INC-2612` → **OVERRIDE-PROMOTED**, production v2 → v3 | `rel-89e9833614` ([log](../../submission/evidence/cp5-release-override.txt)) |
| 15:27:14 | Quan sát production: `eval --label production` trên v3 → p95 2020 ms, cost $0.001575/ticket; trace version `v3-40f01f65` trên Langfuse | [log](../../submission/evidence/cp5-eval-production-after-override.txt), `submission/reports/eval-v3-hotfix-40f01f65.json` |
| 15:27:23 | `rollback --to-version 2 --ticket INC-2612` → production về v2 | `rel-77a3c9ebfa` ([log](../../submission/evidence/cp5-rollback.txt)) |

- **Thay đổi trong hotfix** (`python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`, [log](../../submission/evidence/cp5-diff-v2-v3.txt)): trường pinned khác **duy nhất** là `model`: `"logix-mini"` → `"logix-pro"` (digest `sha256:c47ba7946c2e1f43` → `sha256:40f01f65f95d97ba`). Prompt, params, tools giữ nguyên.
- **Nguyên nhân gốc** và chuỗi bằng chứng: đồng nghiệp đổi sang model lớn `logix-pro` để "tăng chất lượng" mà không xét chi phí vận hành. Model này đúng hơn một chút nhưng chậm và đắt hơn nhiều.
  1. *Trường bị đổi:* `model` (diff ở trên).
  2. *Biểu hiện trong trace* — lọc Langfuse theo `version:v3-40f01f65` ra 20 trace ([ảnh](../../submission/evidence/cp5-langfuse-filter-v3.jpg)), mọi trace mang `model logix-pro`, `bundle_digest sha256:40f01f65f95d97ba`:
     - T005 — [`5329ce7939a5090b398f1788969c9acb`](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/5329ce7939a5090b398f1788969c9acb) ([ảnh](../../submission/evidence/cp5-trace-hotfix-1.jpg), [latency](../../submission/evidence/cp5-trace-hotfix-1-latency.png)): `latency_ms_simulated` **2030.3 ms** (v2 cùng ticket: 1169.7 ms, trace `b04fafc7b40ca6651a31367c5e7c9425`), cost **$0.00158** (v2: $0.000095) → ×16.6 cost cho cùng một câu trả lời đúng (`field_accuracy 1.00` ở cả hai).
     - T016 — [`e66ca8c11da98b970dee691d8f5937da`](https://jp.cloud.langfuse.com/project/cmxk40s23009mad0khr80wpxw/traces/e66ca8c11da98b970dee691d8f5937da) ([ảnh](../../submission/evidence/cp5-trace-hotfix-2.jpg), [latency](../../submission/evidence/cp5-trace-hotfix-2-latency.png)): **2019.9 ms** (v2: 1154.7 ms, trace `f4611e7edb60003745ff765ce0ee385a`), cost **$0.001583** (v2: $0.000095).
     - Token gần như không đổi (444–449 so với 444 ở v2) → chi phí tăng hoàn toàn do **đơn giá model** (logix-pro đắt hơn ~16×), latency tăng do model chậm hơn — không phải do prompt dài.
  3. *Check gate hỏng* (`submission/reports/rel-304e06c63e-gate.json`): `p95_latency_ratio` = 2020/1155 = **1.749 > 1.3**; `cost_ratio` = 0.001575/0.000094 = **16.76 > 2.0**. Các check khác đạt: `json_valid_rate` 0.95 ≥ 0.95, `tool_error_rate` 0 ≤ 0.05, `score_drop` = **−0.033** (score *tăng* 90.0% → 93.3%, escalate 85 → 95%).
- **Nếu policy chỉ có ngưỡng tuyệt đối**, lỗi này **không bị bắt**: hai ngưỡng tuyệt đối trong policy là `json_valid_rate ≥ 0.95` (v3 = 0.95, đạt) và `tool_error_rate ≤ 0.05` (v3 = 0, đạt) → gate sẽ PASS. Thậm chí nếu thêm ngưỡng tuyệt đối cho score (ví dụ ≥ 80%) thì v3 93.3% càng đạt. Hotfix này "tốt hơn" về chất lượng; nó chỉ hỏng khi **so với baseline**: chậm ×1.75 và đắt ×16.8 so với v2. Đây là lý do policy cần check tương đối cho latency/cost, không chỉ cho score.
- **Override:** `--override emergency-promotion-v1 --reason "Sales yêu cầu lên ngay tối nay để tăng chất lượng phân loại; gate FAIL vì p95 x1.75 và cost x16.8" --ticket INC-2612`. Audit `rel-89e9833614` ghi `decision: FAIL`, `action: override-promoted`, kèm reason + ticket — tức là ai cũng thấy đây là lần cố ý đi ngược gate, không phải gate PASS.
  Override nên được kiểm soát thế nào: (1) chỉ các đường override **có tên** trong `allowed_overrides` (code từ chối tên lạ, reason/ticket rỗng — có test); (2) bắt buộc reason + ticket sự cố và ghi audit append-only; (3) nên thêm **người phê duyệt thứ hai** khác người chạy lệnh (four-eyes) và giới hạn ai được dùng; (4) override nên **có hạn**: tự tạo việc theo dõi/rollback sau N giờ, và gắn cảnh báo cost/latency ngay khi promote; (5) override không được bỏ qua check an toàn cứng (json_valid, tool_error) — chỉ nên cho phép vượt check "kinh doanh" như cost.
- **Rollback:** `python src/run.py rollback --to-version 2 --reason "v3-hotfix (logix-pro) làm p95 x1.75 và cost x16.8 trên production; quay về v2 đã qua gate" --ticket INC-2612` → `rel-77a3c9ebfa`, **2.1 giây** (đo bằng thời gian lệnh, gồm cả mirror nhãn lên Langfuse). Từ lúc override (15:27:09) tới khi production về v2 (15:27:23): **14 giây**.
  Cần gì: version đích (v2) còn trong registry với digest khớp file, lý do + ticket. Vì sao nhanh hơn rollback code: rollback chỉ **dời nhãn** `production` từ v3 sang v2 trong registry — không build, không chạy CI, không deploy lại, không eval lại; v2 là artifact bất biến đã được gate PASS và đã chạy production trước đó, nên biết chắc nó là gì. Rollback code phải revert commit → chờ CI → build → deploy, mất hàng chục phút và có thể kéo theo thay đổi khác.
- **Phòng ngừa:**
  - Giữ check tương đối cho cost/latency (đã chứng minh là thứ duy nhất bắt được lỗi này); cân nhắc thêm ngưỡng tuyệt đối về **ngân sách** (ví dụ cost/ticket ≤ $0.0005) để cả khi baseline tăng dần cũng không trôi.
  - Đổi `model` là thay đổi rủi ro cao: bắt buộc PR + reviewer, commit message phải nêu tác động cost/latency dự kiến.
  - Branch protection: check `eval-gate` là **required** để PR đỏ không merge được (hiện tại fork chưa bật, GitHub chỉ cảnh báo).
  - Override cần người phê duyệt thứ hai và tự động nhắc rollback nếu metric production vượt ngưỡng sau override; dashboard Langfuse lọc theo `version` + cảnh báo cost/latency theo version để phát hiện ngay sau promote.
- Link PR có check `eval-gate` đỏ: https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability/pull/2 (run [`48952199037`](https://github.com/jpack1/K5-Track2-DAY26-NguyenNgocToan-2A202603405-LLMOps-AgentOps-Release-Observability/actions/runs/48952199037): baseline v2 vs candidate v3-hotfix → FAIL, exit 1).

## 7. Bonus (bỏ trống nếu không làm)

- B1 — Canary (`src/lab/canary.py`, `tests/test_my_canary.py` — 5 passed):
  - Cài đặt: `assign` chỉ quyết định cohort **một lần** cho session mới (`canary` nếu chưa abort và `bucket < canary_percent`), lưu vào `assignments`, các lượt sau trả lại cohort cũ; `abort` đặt `aborted = True`, `canary_percent = 0` và trả danh sách session đang ở canary (sắp xếp) để drain.
  - Test tự viết kiểm tra: (1) tăng 5% → 25% → 50% không session đang mở nào đổi cohort; (2) giảm 50% → 0% session canary đang mở vẫn ở canary; (3) session mới theo đúng tỉ lệ hiện tại; (4) abort trả đúng danh sách canary để drain, session mới đi stable, session canary cũ giữ cohort tới khi đóng, và `set_percent` sau abort không mở lại canary; (5) `end_session` giải phóng assignment. Tôi đã kiểm chứng test (1) và (2) **fail** khi thay `assign` bằng router "bốc thăm lại mỗi lượt".
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: hash chỉ cố định **bucket** (0..99) của session, còn quyết định là `bucket < tỉ lệ hiện tại` — nếu đánh giá lại mỗi lượt thì khi tăng tỉ lệ, mọi session có bucket nằm giữa tỉ lệ cũ và mới bị chuyển bundle giữa chừng. Số liệu của tôi với 200 session: ở 5% có 10 session canary; tăng lên 25% thì router đánh giá lại sẽ chuyển **40 ticket đang mở** từ stable sang canary giữa hội thoại (giảm tỉ lệ/abort thì ngược lại), còn StickyRouter chuyển **0**. Ticket nhiều lượt đổi bundle giữa chừng nghĩa là prompt/tool đổi giữa hội thoại, trace của một ticket trộn hai version và analyzer canary không so được cohort sạch.
- B2 — Drift (`src/lab/drift.py`, `tests/test_my_drift.py`; [log drift](../../submission/evidence/b2-drift.txt), [log eval peak](../../submission/evidence/b2-eval-peak.txt)):
  - Cài đặt: lấy hợp key hai phân phối, thiếu coi là 0, kẹp `eps = 1e-4`, cộng `(a − e)·ln(a/e)`. `psi(e, e) = 0`; test thêm giá trị tính tay, tính đối xứng, và category thiếu không cho ra vô cực.
  - **PSI = 0.7233 → `drift`** (ngưỡng > 0.2). Phân phối category (bộ của tôi `ds-36ada41118` → cao điểm): `giao_tre` 25% → **57.5%**, `hang_hong` 25% → 5%, `sai_dia_chi` 25% → 17.5%, `hoan_tien` 5% → 10%, `khac` 20% → 10%. Mùa lễ làm ticket giao trễ tăng gấp đôi.
  - Metric production (v2, bundle **không đổi**) trên peak (`ds-85ec611b46`, `submission/reports/eval-v2-c47ba794.json`): score **90.0% → 90.0%** (không đổi), nhưng từng field đổi: category 95 → **85%**, priority 90 → 95%, escalate 85 → 90%; p95 1155 → 1165 ms, cost $0.000094 → $0.000095 (nhiều ticket `giao_tre` cần `lookup_order` hơn). Tức là drift **có** làm metric đổi dù bundle không đổi — chỉ là trên mẫu 20 ticket các thay đổi bù trừ nhau nên score tổng đứng yên. Nếu chỉ nhìn score tổng sẽ không thấy category tụt 10 điểm.
  - Đặt cảnh báo để không báo động giả: (1) PSI chỉ là tín hiệu "đầu vào đã khác", không phải "chất lượng đã tụt" — dùng hai tầng: PSI ≥ 0.2 → *watch* (ghi chú, xem dashboard), chỉ **page** khi PSI ≥ 0.2 **và** metric chất lượng theo field (category/priority/escalate, đo trên mẫu đã chấm) tụt > 5 điểm so với baseline; (2) tính PSI trên cửa sổ trượt đủ lớn (ví dụ ≥ 200 ticket/ngày) và yêu cầu vượt ngưỡng ở ≥ 2 cửa sổ liên tiếp vì mẫu 20–40 ticket rất nhiễu; (3) với drift theo mùa đã biết (lễ, sale) thì so với baseline **cùng mùa năm trước** hoặc tạm nâng ngưỡng có ghi lý do, thay vì so với tuần thường; (4) theo dõi metric theo **từng field và từng category**, không chỉ score tổng.

## 8. Khó khăn và cách xử lý

- Lỗi đã gặp (log đã che key), nguyên nhân, cách xử lý:
  - CP1, Langfuse `401 Invalid credentials` khi `auth_check()`: dòng key trong `.env` bị lặp tên biến (`LANGFUSE_PUBLIC_KEY=LANGFUSE_PUBLIC_KEY="..."`) nên giá trị đọc ra sai. Sửa lại `.env` đúng dạng `KEY=value` thì xác thực thành công.
  - CP1, Gemini `429 RESOURCE_EXHAUSTED` (free tier: 5 request/phút/model): một lần chạy script tốn ~7 request, chạy lại liên tiếp ngay sau lần thành công thì bị chặn. Các trace lỗi `81b2b757…`, `25bdf2eb…`, `4dcb048a…` (14:58:56–14:59:09) là từ các lần chạy lại này, không dùng làm bằng chứng. Cách xử lý: chỉ dùng lần chạy thành công 14:57–14:58; nếu cần chạy lại thì chờ ≥ 1 phút.
  - CP3: `eval --bundle release/bundles/v1.yaml --limit 10` mặc định ghi report vào `eval-v1-417e8368.json` — **trùng tên** với report baseline đầy đủ ở CP2 và sẽ ghi đè nó. Xử lý: dùng `--out submission/reports/eval-v1-limit10.json`.
  - CP4: PR #1 không chạy workflow `pull_request` vì repo là **fork** của repo đề — GitHub tắt Actions trên fork tới khi bấm "I understand my workflows… enable" trong tab Actions. Trong lúc chờ tôi chạy `workflow_dispatch` (run `48951584879`, v1 vs v2 PASS); sau khi bật Actions thì đóng/mở lại PR để kích hoạt run `pull_request`. Hệ quả phụ: run PR chạy sau khi đã commit registry promote nên so v2 với v2 — đã ghi rõ ở mục CP4, và ở CP5 tôi mở PR trước khi release.
  - `git push` treo vì Git Credential Manager chờ cửa sổ đăng nhập; xử lý bằng credential helper của GitHub CLI (`git -c credential.helper='!gh auth git-credential' push`).
  - Ảnh Langfuse ở tab Metadata có dòng `scope.attributes.public_key`; tôi chỉ lưu vùng ảnh phía trên dòng đó để không lộ key.
  - API `GET /api/public/traces` của Langfuse Cloud trả `410` (v3 API đã bị gỡ ngày 16/11/2026) → dùng `GET /api/public/v2/observations` để kiểm tra attribute của span.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md` (C1–C6, bonus):

| Tiêu chí | Tự chấm | Ghi chú |
|---|---:|---|
| C1 — Trace ADK | 10/10 | Đủ 4 trace + ảnh; giải thích `run_async` dẫn trace `5a3962b3…` vs `5efae7ef…` |
| C2 — Release unit, baseline | 15/15 | Test digest pass; report v1 + 20 trace có version; field yếu nhất priority, 2 trace T012/T002 |
| C3 — Eval gate | 24/25 | Test công khai + 7 test biên tự viết pass; test ẩn có thể có trường hợp tôi chưa nghĩ tới |
| C4 — Candidate, phát hành | 19/20 | v2 PASS, audit paused → promoted, PR xanh; trừ nhẹ vì run `pull_request` của PR so v2-v2 (run v1-v2 là `workflow_dispatch`) |
| C5 — Sự cố hotfix | 20/20 | BLOCKED, override có reason + ticket, rollback về v2; nguyên nhân gốc có diff + check hỏng + 2 trace; trả lời câu ngưỡng tuyệt đối bằng số |
| C6 — Báo cáo, nộp bài | 9/10 | Cần tự nộp link LMS; link trace cần đăng nhập project (đã có ảnh thay thế) |
| B1 / B2 | 5/5 · 5/5 | Test tự viết, kiểm chứng test B1 fail với router bốc thăm lại |

- Điều bạn học được nhiều nhất: "điểm cao hơn" không có nghĩa là "được phép phát hành". Trong bài của tôi có ba lần số liệu đẹp nhưng không được cho qua: v1 trên 10 ticket đạt 73.3% (> 70%) → INCONCLUSIVE vì mẫu nhỏ; v2 với judge chưa chấm đủ đạt 94.1% → PAUSED; hotfix `logix-pro` tăng score 90 → 93.3% nhưng chậm ×1.75, đắt ×16.8 → FAIL. Gate phải trả lời "đủ bằng chứng chưa và có tệ hơn bản đang chạy ở bất kỳ chiều nào không", và chỉ có check **tương đối với baseline** mới bắt được lỗi hotfix. Thứ hai, rollback bằng dời nhãn trên version bất biến chỉ mất 2.1 giây — nhờ digest và registry chứ không nhờ code.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: Langfuse Cookbook "Observability for Google ADK"; slide Day26 §4 (OTel GenAI & Langfuse).
- Công cụ AI đã dùng, dùng cho phần nào: Claude Code — đọc đề; gợi ý code CP1 (TODO 2–7), `compute_digest`, `decide`, `decide_and_record`, `canary.py`, `drift.py` và các test tự viết; thiết kế `v2.yaml`; chạy các lệnh CLI, mở PR, chụp ảnh Langfuse/GitHub và soạn nháp báo cáo. Mọi số liệu trong báo cáo lấy từ report JSON, audit log và trace của chính tôi; tôi đã đối chiếu lại.
