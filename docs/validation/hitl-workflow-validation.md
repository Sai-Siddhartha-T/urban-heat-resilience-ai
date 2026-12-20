# Heatwise HITL Approval Workflow Validation

**Date:** December 21, 2026

## 1. Approval Gate Architecture
- **Graph routing (`backend/app/agents/graph.py`):**
  - `intent="thermal_map"` or `"heat_analysis"` skips `approval_gate` (`steps_completed: ["supervisor", "data_quality", "report"]`).
  - `intent="full_plan"` routes strictly through `approval_gate` (`steps_completed: ["supervisor", "data_quality", "approval_gate", "report"]`) and creates a `pending` approval record.
- **Valid decisions (`backend/app/services/approvals.py`):** `approved`, `changes_requested`, `rejected`. Invalid values raise `ValueError` → HTTP `400`.
- **Evidence attached:** `assessment`, `ward_count`, `boundary_status`, `boundary_used_for_allocation: False`, `boundary_verified`, and `geographic_scope`.

## 2. Verification Summary
- Automated tests: `test_agent_thermal_map_skips_approval_gate`, `test_agent_full_plan_creates_hitl_approval`, `test_approvals_create_list_decide`, `test_city_filters_before_limit`.
- Live Chrome UI monitoring (`http://127.0.0.1:8000/#/assistant?city=Ahmedabad`): pending review card displayed with `Approve`, `Request changes`, and `Reject` buttons, sampled-location geographic scope, `Ward allocation used: No`, boundary availability/verification status, and preliminary regional-rules disclaimer.

## 3. Remaining Limitations
- Approvals and jobs use local JSON files (`backend/data/approvals.json`, `backend/data/jobs.json`) guarded by in-process `threading.Lock`, which is sufficient for single-worker local deployments but would require PostgreSQL-backed locking for multi-worker production scaling.
