# Báo cáo cá nhân · Day26 Release gate — NguyenHoaThanhTung-2A202603519

> Mọi nhận định phải dẫn bằng chứng của chính bạn: trace id, version/digest, metric trong report, dòng audit. Không đưa key hay dữ liệu cá nhân thật vào báo cáo.

## 1. Thông tin

- Họ tên: Nguyễn Hoa Thanh Tùng
- MSSV (trùng `student.yaml`): 2A202603519
- Email: tungnht.d22proptit@gmail.com
- Link repository: https://github.com/blueT52Hz/K5-Track2-DAY26-NguyenHoaThanhTung-2A202603519-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-c2fd2c9e9c` (bộ chính), `ds-4721a0d109` (cao điểm)
- Hệ điều hành / Python: Windows 10 (10.0.19045) / Python 3.13.14 (CI dùng Python 3.11)

## 2. CP1 — Trace agent ADK

| Ví dụ | Trace id | Nội dung thấy được | Ảnh |
|---|---|---|---|
| 1 | `54d033d6f7f3c9ef100ef07c504d4197` | `call_llm` → tool `say_hello` → `call_llm` | `submission/evidence/cp1-1-tool-span.png` |
| 2 `hello-agent-request` | `800336c8c678f53cf0af823c91bdc889` | tag `google-adk`, `cookbook`; metadata `example = named-trace` | `submission/evidence/cp1-2-named-trace.png` |
| 3 `research-pipeline` | `0483e7ef0c0268662c185cc38b50d92a` | span riêng `researcher`, `writer`; 232 tokens | `submission/evidence/cp1-3-pipeline.png` |
| 4 `adk-request` | `b789a9ee73a5ae66da1d9517eab16e14` | score `user-feedback` = 1.00 kèm comment | `submission/evidence/cp1-4-score.png` |

**Vì sao Example 2 phải dùng `run_async()`:** `propagate_attributes` gắn tên trace, tag và metadata qua OpenTelemetry context. `runner.run()` chạy agent trong một thread khác nên context này không được truyền sang, attributes không vào span. `run_async()` chạy trong cùng event loop nên giữ được context. Kết quả là trace `800336c8…` có đủ 2 tag và `example = named-trace`, còn trace Example 1 (`54d033d6…`, chạy bằng `run()`, không đặt attributes) chỉ có tên mặc định.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a`. Mọi digest trong báo cáo là 16 ký tự hex đầu của SHA-256, đúng định dạng đặc tả của `compute_digest`.
- **Trường trong digest:** `model`, `params`, `prompt`, `tools`, vì đây là những thứ quyết định hành vi. `name`, `description`, `commit_message` không vào digest, để sửa phần mô tả không làm đổi định danh của bản đang chạy. JSON được chuẩn hóa với `sort_keys` nên thứ tự key không ảnh hưởng.
- **Metric baseline v1** (n=20, coverage 100%, `submission/reports/eval-v1-417e8368.json`):

| score | category | priority | escalate | json_valid | tool_error | p95 | cost/item |
|---|---|---|---|---|---|---|---|
| 75.0% | 90% | 75% | 60% | 100% | 0% | 1074 ms | $0.000064 |

- **Field yếu nhất: `escalate` (60%, sai 8/20):** 7 ticket chuyển cấp thừa, 1 ticket thiếu.
  - T001, trace `9a8cee42830d4a1db4fa083252fd3c71`: đơn trễ 2 ngày, v1 trả `escalate=true`, gold `false` (`cp2-2-trace-T001.png`).
  - T019, trace `0d071e53c74cbd5f614945cf0ebf519e`: màn hình 11.500.000 đồng bị hỏng, v1 trả `P2` và `escalate=false`, gold `P1` và `true` (`cp2-3-trace-T019.png`).
  - Ảnh lọc theo version `v1-417e8368`: `cp2-1-filter-v1.png`.
- **Sửa bundle sau khi đã đăng ký** (phần này tôi đọc từ code `src/run.py`, không chạy thử): `eval --label production` tính lại digest của file và so với registry. Nếu khác, lệnh dừng và báo file đã bị sửa, yêu cầu hoàn tác và tạo bundle mới. Như vậy là đúng, vì version phải bất biến thì nhãn `production` mới trỏ đúng nội dung đã được đánh giá, và rollback mới khôi phục đúng thứ đã chạy.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** (`submission/evidence/cp3-gate-1-inconclusive.log`): so baseline v1 (n=20) với `eval --bundle release/bundles/v1.yaml --limit 10` (`scratch/eval-v1-limit10.json`). Exit code 2, lý do `candidate n=10 < min_samples=15`.
- **Lần thử với `scratch/v1-temp.yaml`** (`temperature` 0.2 → 0.9, digest `sha256:a20cae0b039ee835`): **FAIL**, exit code 1 (`cp3-gate-2-temperature.log`). `score_drop` = 0.05 > 0.02 (75% → 70%). Bốn check còn lại đạt: json_valid 1.0, tool_error 0.0, latency ×1.0, cost ×1.0.
- **INCONCLUSIVE khác FAIL:** FAIL là có đủ bằng chứng và candidate không đạt. INCONCLUSIVE là chưa đủ bằng chứng để kết luận. Không được coi là PASS vì mẫu nhỏ dao động mạnh: cùng bundle v1, 10 ticket cho `escalate` đúng 3/10 (30%, `scratch/eval-v1-limit10.json`) còn 20 ticket đúng 12/20 (60%).
- **Vì sao `score_drop` so với baseline:** bản `temperature=0.9` vẫn qua mọi ngưỡng tuyệt đối (json_valid 100%, tool_error 0%). Chỉ khi so với bản đang chạy mới thấy nó tụt 5 điểm.

## 5. CP4 — Candidate và phát hành

- **Sửa gì trong `v2.yaml`:** chỉ sửa `prompt`, giữ `logix-mini`, `params` và `tools`. Thêm luật priority P1/P2/P3, luật escalate ("true khi và chỉ khi priority là P1") và ví dụ, nhắm vào `escalate` (60%) và `priority` (75%).
- **Digest của v2:** `sha256:7e41ec15c2eb6615` (`release/registry.json`, file `release/bundles/v2.yaml`). `eval-v2-7e41ec15.json` là report của đúng digest này.
- **Metric v1 → v2** (`rel-5f041261a1-baseline.json`, `rel-5f041261a1-candidate.json`):

| Metric | v1 | v2 |
|---|---|---|
| score | 75.0% | 91.7% |
| category / priority / escalate | 90 / 75 / 60% | 95 / 95 / 85% |
| p95 latency | 1074 ms | 1137 ms |
| cost / item | $0.000064 | $0.000088 |

- **Đánh đổi:** latency ×1.06 (giới hạn ×1.3), cost ×1.375 (giới hạn ×2.0), do prompt dài hơn (T014: 247 → 409 tokens).
- **Hạn chế:** luật "khách VIP là P1" trong v2 không khớp hoàn toàn dữ liệu (T014 là khách VIP nhưng gold là `P2`). Mock LLM chỉ xét prompt có luật hay không, không làm theo nội dung luật, nên metric tăng là do prompt **có** luật priority, luật escalate và ví dụ, không chứng minh nội dung từng luật là đúng. Gate PASS vì so metric, không kiểm nội dung prompt. Cần chỉnh luật này ở bản sau.
- **Release:**
  - `paused` (judge-timeout 0.3): `rel-dcf783d6d4`, coverage 75% < 0.9, production vẫn v1. Evidence: `submission/reports/rel-dcf783d6d4-{baseline,candidate,gate}.json`.
  - `promoted`: `rel-5f041261a1`, gate PASS, production = v2. Evidence: `submission/reports/rel-5f041261a1-{baseline,candidate,gate}.json`.
- **PR và check `eval-gate`:** PR #2 (đã merge): https://github.com/blueT52Hz/K5-Track2-DAY26-NguyenHoaThanhTung-2A202603519-LLMOps-AgentOps-Release-Observability/pull/2. Check không tự gắn vào PR (xem mục 8). Bằng chứng thay thế là lần chạy thủ công (`workflow_dispatch`) trên nhánh của v2, kết quả **success**: https://github.com/blueT52Hz/K5-Track2-DAY26-NguyenHoaThanhTung-2A202603519-LLMOps-AgentOps-Release-Observability/actions/runs/48966829352 (`cp4-ci-green.png`). PR #2 vẫn merge được vì nhánh `main` không bật branch protection, không bắt buộc check nào.
- **So sánh v1 và v2 trên T014:**
  - v1: `8a24fab4e3799d29cbb7ac23462d3717`, `khac / P3 / true`, sai cả 3 field (`cp4-langfuse-v1-T014.png`).
  - v2: `232f322d792d3c8d54abc945322a4c99`, `hoan_tien / P2 / false`, đúng cả 3 field (`cp4-langfuse-v2-T014.png`).

## 6. CP5 — Báo cáo sự cố hotfix

**Timeline** (ngày 2026-12-12, GMT+7):

| Giờ | Sự kiện | release id |
|---|---|---|
| ~18:34 | Sinh `v3-hotfix.yaml` ("Giảm chi phí output token theo yêu cầu tài chính") | |
| 18:34:42 | Gate FAIL → `blocked`, production giữ v2 | `rel-152fbd924e` |
| 18:39:39 | `override-promoted`, production = v3 | `rel-ec6996eba1` |
| 18:39:42 | `eval --label production` thấy regression: score 0%, json_valid 0% | |
| 18:39:50 | `rolled-back` về v2 | `rel-1a3c189ec7` |

- **Thay đổi trong hotfix** (`diff` với v2): chỉ `params.max_tokens` 256 → 40. Digest `sha256:a302541e1503fe0b`.
- **Nguyên nhân gốc:** `max_tokens=40` cắt output giữa chừng → `finish_reason=length` (20/20 ticket) → JSON không parse được.
  - Trace T001 `754d4f60f98d0c10f75654a07a284fae` (`cp5-trace-T001.png`).
  - Trace T014 `f9f6266b525175285f0c4d6800b160d0` (`cp5-trace-T014.png`).
  - Trace production sau override, T001 `f1b678903916db74b7a5e4602729401a`: version `v3-a302541e`, `max_tokens: 40` (`cp5-langfuse-regression.png`).
  - Check hỏng: `json_valid_rate` 0.0 (ngưỡng ≥ 0.95), `score_drop` 0.9167 (ngưỡng ≤ 0.02). Ba check còn lại đạt: tool_error 0.0, latency ×0.88, cost ×0.85.
- **Tác động:** trong thời gian production là v3 (khoảng 11 giây, giữa override và rollback), mọi ticket xử lý bằng bản này đều cho output không dùng được. Lợi ích đổi lại chỉ là cost giảm khoảng 15%. Đây là môi trường lab, không có khách hàng thật bị ảnh hưởng.
- **Nếu policy chỉ có ngưỡng tuyệt đối:** vẫn bắt được, vì `json_valid_rate` = 0% < 95%. Tuy nhiên lỗi nhẹ hơn như `temperature=0.9` ở CP3 (json_valid 100%, score tụt 5 điểm) thì sẽ lọt.
- **Override:** `emergency-promotion-v1`, ticket `INC-1201` (mã ticket mô phỏng trong lab), reason "Sales ép phát hành hotfix giảm chi phí ngay trong tối dù gate FAIL". Cách kiểm soát đề xuất: cần người thứ hai phê duyệt, override có thời hạn, không cho override khi `json_valid_rate` dưới ngưỡng, và bắt buộc đánh giá lại ngay sau khi promote.
- **Rollback:** `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-1201`, mất 2.4 giây. Chỉ cần số version, lý do và ticket. Nhanh hơn rollback code vì chỉ dời nhãn `production` sang một version đã đăng ký, không build, không deploy, không chạy eval. Bằng chứng: dòng `rel-1a3c189ec7` trong `release/audit_log.jsonl` (`decision=ROLLBACK`, `action=rolled-back`, `baseline_version=3`, `production_version_after=2`). Rollback không chạy eval nên không có report riêng.
- **Phòng ngừa:** thêm check `finish_reason=length` hoặc mức sàn `max_tokens` vào gate; yêu cầu PR đổi `params` phải ghi số liệu eval; cảnh báo tự động khi `json_valid_rate` trên production giảm.
- **PR check đỏ:** PR #3 (không merge): https://github.com/blueT52Hz/K5-Track2-DAY26-NguyenHoaThanhTung-2A202603519-LLMOps-AgentOps-Release-Observability/pull/3. Bằng chứng là lần chạy thủ công, kết quả **failure**: https://github.com/blueT52Hz/K5-Track2-DAY26-NguyenHoaThanhTung-2A202603519-LLMOps-AgentOps-Release-Observability/actions/runs/48969724966 (`cp5-ci-red.png`).

## 7. Bonus

**B1 — Canary.** `tests/test_my_canary.py` có 3 test: tăng tỉ lệ 5 → 25 → 50 → 100% không đổi cohort của session đang mở; `abort` đưa session mới về stable và trả đúng danh sách canary cần drain; session đã đóng được gán lại. Ba test là `test_raising_percent_does_not_move_open_sessions`, `test_abort_sends_new_sessions_to_stable_and_drains_canary`, `test_closed_session_is_assigned_again`. `pytest -q tests/test_my_canary.py`: 3 passed; `pytest -q` toàn bộ: 12 passed. Đã kiểm tra: nếu `assign` bốc thăm lại mỗi lượt thì cả 3 test fail.

Hash theo `session_id` chỉ cho một bucket cố định, còn ngưỡng so sánh thì thay đổi. Session có bucket 10 đi stable khi canary 5% nhưng thành canary khi tăng lên 25%. Vì vậy phải lưu cohort ở lượt đầu.

**B2 — Drift.** PSI = **0.3297**, mức `drift` (> 0.2) (`submission/evidence/b2-drift.log`). Phân phối category:

| category | bộ của tôi | cao điểm |
|---|---|---|
| giao_tre | 40.0% | 57.5% |
| hang_hong | 20.0% | 5.0% |
| sai_dia_chi | 20.0% | 17.5% |
| hoan_tien | 15.0% | 10.0% |
| khac | 5.0% | 10.0% |

Cùng bundle v2 (`eval-v2-7e41ec15.json` so với `eval-v2-peak.json`):

| | score | category | priority | escalate |
|---|---|---|---|---|
| dữ liệu thường | 91.7% | 95% | 95% | 85% |
| cao điểm | 93.3% | 90% | 90% | 100% |

Metric đổi dù bundle không đổi, nhưng score tổng không giảm. Với n=20, một ticket bằng 5 điểm %, nên chưa đủ để kết luận chất lượng xấu đi.

Ngưỡng đề xuất: PSI 0.1–0.2 chỉ ghi nhận; cảnh báo khi PSI > 0.2 ở 2 cửa sổ liên tiếp, mỗi cửa sổ ≥ 200 ticket; chỉ gọi người trực khi drift đi kèm chất lượng giảm.

## 8. Khó khăn và cách xử lý

- **Lệnh `py` không tồn tại:** máy dùng Python từ Microsoft Store, tạo venv bằng `python -m venv .venv`.
- **Gemini `429 RESOURCE_EXHAUSTED`** (free tier 20 request/ngày cho `gemini-3.6-flash`): đổi `GEMINI_MODEL` sang `gemini-3.5-flash-lite`.
- **Report bị ghi đè:** `eval --limit 10` trùng tên file với report baseline. Khôi phục bằng `git checkout`, chuyển bản 10 ticket sang `scratch/`, và dùng `--out` cho lần eval cao điểm.
- **`eval-gate` không tự chạy cho PR:** Actions đã bật (`enabled: true`), workflow `active`, nhưng repo không có lần chạy `pull_request` nào. Đã thử đóng/mở lại PR #1, push commit rỗng, mở PR #2 và #3. Chạy thủ công bằng `workflow_dispatch` thì hoạt động. Đã loại trừ: workflow có `on: pull_request` với `paths` gồm `release/bundles/**`, và PR có thêm file trong thư mục đó; PR `mergeable`; repo không có ruleset. Giả thuyết (chưa kiểm chứng được): vấn đề phía GitHub liên quan tới repo là fork từ repo đề bài.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md` (C1–C6, bonus):

| Tiêu chí | Tự chấm | Ghi chú |
|---|---|---|
| C1 — Trace agent ADK | 10/10 | Đủ 4 trace và giải thích `run_async` |
| C2 — Release unit, baseline | 15/15 | |
| C3 — Eval gate | 25/25 | |
| C4 — Candidate, phát hành | 17/20 | Check `eval-gate` không gắn vào PR, chỉ có lần chạy thủ công |
| C5 — Sự cố hotfix | 18/20 | Cùng lý do với PR đỏ |
| C6 — Báo cáo, nộp bài | 10/10 | |
| **Tổng** | **95/100** | |
| Bonus B1, B2 | 10/10 | |

- **Điều tôi học được nhiều nhất:** Một bản thay đổi nhỏ như `max_tokens` 256 → 40, với lý do nghe hợp lý là giảm chi phí, có thể làm hỏng 100% output (`rel-152fbd924e`: `json_valid` 0%) trong khi cost và latency đều đẹp hơn. Vì vậy không thể duyệt một bản phát hành chỉ dựa vào commit message hay một chỉ số, mà phải eval và so với bản đang chạy. Tôi cũng hiểu vì sao release unit cần digest và version bất biến: khi sự cố xảy ra, rollback chỉ là dời nhãn `production` về v2, mất 2.4 giây, và biết chắc mình đang quay về đúng thứ đã chạy.

## 10. Tài liệu tham khảo

- `README.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `SUBMISSION.md` của đề bài; Langfuse Cookbook "Observability for Google ADK".
- Công cụ AI: Claude Code. Dùng để gợi ý code TODO CP1–CP4 và B1, B2 (kể cả test canary), thiết kế `v2.yaml`, chạy các lệnh CLI, hướng dẫn thao tác git/GitHub cho CP4–CP5, hướng dẫn chụp bằng chứng.
