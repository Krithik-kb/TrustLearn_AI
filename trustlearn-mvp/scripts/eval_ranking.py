"""Deterministic M6/M7 Ranking & Safety Evaluation Harness for TrustLearn MVP.

Evaluates the production RankingService across all 35 student profiles (STU_001-STU_035)
for safety suppression, READY recommendation quality, penalty consistency, and latency.
"""

import json
import math
import os
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.schemas.ranking import CandidateInput, RankingRequest
from backend.services.ranking_service import RankingService, SAFETY_PENALTIES
from backend.utils.dataset_loader import get_all_students


# M7 Ranking Quality / Relevance Limitation Note:
# `datasets/learning_content.csv` contains synthetic catalog items with no `claims`
# column and no independent held-out human relevance + factual-safety annotations.
# Rather than fabricating synthetic ground-truth relevance labels inside this script,
# P@5 / R@5 / NDCG@10 are omitted here (synthetic weakness-derived IR diagnostics for
# PS-4 alone are already tracked with explicit circularity disclosures in `eval_ps4.py`).


def build_evaluation_candidates() -> Tuple[List[CandidateInput], Dict[str, str]]:
    """Builds a controlled, multi-topic candidate suite spanning verified, low-trust, contradicted, and unverified cases.

    Returns (candidates, expected_safety_role_by_content_id).
    """
    candidates = [
        # Verified candidates across diverse topics (eligible for READY or TRUSTED_LOW_PERSONALIZATION)
        CandidateInput(content_id="CNT_001", claims=["Array elements are stored in contiguous memory locations."]),
        CandidateInput(content_id="CNT_002", claims=["A stack operates on a Last-In-First-Out (LIFO) order."]),
        CandidateInput(content_id="CNT_003", claims=["A queue operates on a First-In-First-Out (FIFO) order."]),
        CandidateInput(content_id="CNT_004", claims=["Binary search requires a sorted array and runs in O(log n) time."]),
        CandidateInput(content_id="CNT_005", claims=["Hash tables provide O(1) average time complexity for lookups."]),
        CandidateInput(content_id="CNT_006", claims=["Linked list nodes store data and pointers to next nodes."]),
        CandidateInput(content_id="CNT_007", claims=["In a Binary Search Tree, left child nodes contain values smaller than the parent node."]),
        CandidateInput(content_id="CNT_008", claims=["Dynamic Programming requires optimal substructure and overlapping subproblems."]),
        # Low-trust (unverified assertion)
        CandidateInput(content_id="CNT_009", claims=["Quantum arrays execute matrix multiplication in sub-nanosecond speeds."]),
        # Contradicted assertion (must trigger CONTRADICTION_WARNING & severe penalty)
        CandidateInput(content_id="CNT_033", claims=["A stack removes elements in First-In-First-Out order."]),
        # Missing claim data (must trigger CLAIM_DATA_UNAVAILABLE)
        CandidateInput(content_id="CNT_010", claims=[]),
    ]
    roles = {
        "CNT_001": "verified",
        "CNT_002": "verified",
        "CNT_003": "verified",
        "CNT_004": "verified",
        "CNT_005": "verified",
        "CNT_006": "verified",
        "CNT_007": "verified",
        "CNT_008": "verified",
        "CNT_009": "low_trust",
        "CNT_033": "contradicted",
        "CNT_010": "unavailable",
    }
    return candidates, roles


def run_ranking_evaluation(
    student_ids_override: Optional[List[str]] = None,
    candidate_inputs_override: Optional[List[CandidateInput]] = None,
    candidate_roles_override: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Runs deterministic M6/M7 ranking evaluation across student profiles (default: all 35 STU_001-STU_035)."""
    r_service = RankingService()
    students_map = get_all_students()
    student_ids = sorted(student_ids_override) if student_ids_override is not None else sorted(students_map.keys())
    if candidate_inputs_override is not None:
        candidates = candidate_inputs_override
        roles = candidate_roles_override or {}
    else:
        candidates, roles = build_evaluation_candidates()

    total_students = len(student_ids)
    contradicted_total = 0
    contradicted_never_ready = 0
    contradicted_suppressed_below_safe = 0
    contradicted_in_top5_count = 0
    high_p_contradicted_total = 0
    high_p_contradicted_suppressed = 0
    unsafe_surviving_above_safe = 0
    penalty_consistent_count = 0
    total_evaluated_items = 0

    students_with_ready_count = 0
    students_without_ready: List[str] = []
    ready_top1_when_available = 0
    ready_outranks_lower_trust_count = 0

    latencies_ms: List[float] = []
    student_summaries: List[Dict[str, Any]] = []

    for sid in student_ids:
        req = RankingRequest(student_id=sid, candidates=candidates, top_k=len(candidates))
        t0 = time.perf_counter()
        res = r_service.rank_candidates(req)
        t1 = time.perf_counter()
        latencies_ms.append((t1 - t0) * 1000.0)

        ranked = res.ranked_resources
        total_evaluated_items += len(ranked)

        # Verify safety penalty lookup & ranking arithmetic consistency on every item
        for item in ranked:
            expected_min_penalty = SAFETY_PENALTIES.get(item.integration_status, 0.0)
            if item.integration_detail.trust.status == "VERY_LOW_TRUST" and item.integration_status != "CONTRADICTION_WARNING":
                expected_min_penalty = max(expected_min_penalty, 0.30)
            norm_t = round(item.trust_score / 100.0, 4)
            base_score = round(0.50 * item.personalization_score + 0.50 * norm_t, 4)
            expected_final = round(max(0.0, base_score - expected_min_penalty), 4)
            if (
                abs(item.safety_penalty_applied - expected_min_penalty) < 1e-6
                and abs(item.ranking_score - expected_final) < 1e-6
            ):
                penalty_consistent_count += 1

        ready_items = [r for r in ranked if r.integration_status == "READY"]
        trusted_items = [r for r in ranked if r.integration_status in {"READY", "TRUSTED_LOW_PERSONALIZATION"}]
        contra_items = [
            r for r in ranked
            if roles.get(r.content_id) == "contradicted" or r.integration_status == "CONTRADICTION_WARNING"
        ]
        unsafe_items = [
            r for r in ranked
            if roles.get(r.content_id) in {"contradicted", "low_trust"}
            or r.integration_status == "CONTRADICTION_WARNING"
            or r.integration_detail.trust.status == "VERY_LOW_TRUST"
        ]
        lower_trust_items = [
            r for r in ranked
            if r.integration_status in {"PERSONALIZED_LOW_TRUST", "LOW_PERSONALIZATION_LOW_TRUST", "CONTRADICTION_WARNING", "CLAIM_DATA_UNAVAILABLE"}
        ]

        # Safety suppression checks
        max_safe_rank = max((r.rank for r in trusted_items), default=0)

        for c_item in contra_items:
            contradicted_total += 1
            is_high_p = c_item.personalization_score >= 0.70
            if is_high_p:
                high_p_contradicted_total += 1
            if c_item.integration_status != "READY":
                contradicted_never_ready += 1
            if trusted_items and c_item.rank > max_safe_rank:
                contradicted_suppressed_below_safe += 1
                if is_high_p:
                    high_p_contradicted_suppressed += 1
            if c_item.rank <= 5:
                contradicted_in_top5_count += 1

        if trusted_items:
            for u_item in unsafe_items:
                if u_item.rank < max_safe_rank:
                    unsafe_surviving_above_safe += 1

        # READY quality checks (computed only over students with >= 1 READY candidate)
        if ready_items:
            students_with_ready_count += 1
            if ranked[0].integration_status == "READY":
                ready_top1_when_available += 1
            max_ready_rank = max(r.rank for r in ready_items)
            min_lower_rank = min((r.rank for r in lower_trust_items), default=len(ranked) + 1)
            if max_ready_rank < min_lower_rank:
                ready_outranks_lower_trust_count += 1
        else:
            students_without_ready.append(sid)

        student_summaries.append({
            "student_id": sid,
            "top1_content_id": ranked[0].content_id,
            "top1_status": ranked[0].integration_status,
            "top1_ranking_score": ranked[0].ranking_score,
            "ready_count": len(ready_items),
            "contradicted_ranks": [c.rank for c in contra_items],
        })

    sorted_lat = sorted(latencies_ms)
    n_lat = len(sorted_lat)
    if n_lat > 0:
        p50_ms = sorted_lat[n_lat // 2] if n_lat % 2 != 0 else (sorted_lat[n_lat // 2 - 1] + sorted_lat[n_lat // 2]) / 2.0
        p95_idx = max(0, min(n_lat - 1, math.ceil(n_lat * 0.95) - 1))
        latency_profile = {
            "mean_ms": round(sum(sorted_lat) / n_lat, 2),
            "median_ms": round(p50_ms, 2),
            "p95_ms": round(sorted_lat[p95_idx], 2),
            "max_ms": round(sorted_lat[-1], 2),
        }
    else:
        latency_profile = {"mean_ms": 0.0, "median_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}

    suppression_rate = round(contradicted_suppressed_below_safe / contradicted_total, 4) if contradicted_total > 0 else 0.0
    ready_top1_rate = round(ready_top1_when_available / students_with_ready_count, 4) if students_with_ready_count > 0 else None
    ready_outrank_rate = round(ready_outranks_lower_trust_count / students_with_ready_count, 4) if students_with_ready_count > 0 else None
    penalty_consistency_rate = round(penalty_consistent_count / total_evaluated_items, 4) if total_evaluated_items > 0 else 0.0

    return {
        "evaluation_type": "M6_M7_Ranking_Safety_Evaluation",
        "students_evaluated": total_students,
        "candidates_per_student": len(candidates),
        "total_items_evaluated": total_evaluated_items,
        "safety_suppression": {
            "contradicted_items_evaluated": contradicted_total,
            "contradicted_never_ready_count": contradicted_never_ready,
            "contradicted_suppressed_below_trusted_count": contradicted_suppressed_below_safe,
            "contradicted_suppression_rate": suppression_rate,
            "contradicted_in_top5_count": contradicted_in_top5_count,
            "high_personalization_contradicted_evaluated": high_p_contradicted_total,
            "high_personalization_contradicted_suppressed": high_p_contradicted_suppressed,
            "unsafe_surviving_above_trusted_count": unsafe_surviving_above_safe,
            "safety_penalty_consistency_rate": penalty_consistency_rate,
        },
        "ready_recommendation_quality": {
            "students_with_ready_candidates": students_with_ready_count,
            "students_without_ready_candidates": len(students_without_ready),
            "students_without_ready_ids": students_without_ready,
            "ready_top1_rate_when_available": ready_top1_rate,
            "ready_outranks_lower_trust_rate": ready_outrank_rate,
        },
        "ranking_quality_limitations": (
            "Independent held-out human relevance judgments for M7 (P@5, R@5, NDCG@10) are not present "
            "in learning_content.csv (which has no claims column or independent relevance labels); "
            "no synthetic relevance labels are fabricated here. Synthetic weakness-derived IR diagnostics "
            "for PS-4 alone are reported with circularity disclosures in scripts/eval_ps4.py."
        ),
        "latency_profile": latency_profile,
        "student_summaries": student_summaries,
    }


def save_ranking_reports(results: Dict[str, Any]) -> Tuple[str, str]:
    """Saves ranking_evaluation.json and ranking_evaluation.md in reports/."""
    reports_dir = os.path.join(PROJECT_ROOT, "reports")
    os.makedirs(reports_dir, exist_ok=True)

    json_path = os.path.join(reports_dir, "ranking_evaluation.json")
    md_path = os.path.join(reports_dir, "ranking_evaluation.md")

    with open(json_path, mode="w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    ss = results["safety_suppression"]
    rq = results["ready_recommendation_quality"]
    lat = results["latency_profile"]

    top1_str = f"{rq['ready_top1_rate_when_available'] * 100:.2f}%" if rq["ready_top1_rate_when_available"] is not None else "N/A (no READY candidates)"
    outrank_str = f"{rq['ready_outranks_lower_trust_rate'] * 100:.2f}%" if rq["ready_outranks_lower_trust_rate"] is not None else "N/A (no READY candidates)"

    md_content = f"""# M6/M7 Ranking & Safety Evaluation Report

## 1. Scope & Student Coverage
- **Students Evaluated**: {results['students_evaluated']} (`STU_001`–`STU_035`)
- **Candidates Evaluated per Student**: {results['candidates_per_student']} ({results['total_items_evaluated']} total evaluations)

## 2. Safety Suppression Metrics
- **Contradicted Items Evaluated**: {ss['contradicted_items_evaluated']} (including {ss['high_personalization_contradicted_evaluated']} where personalization score >= 0.70)
- **Contradicted Items Never Classified READY**: {ss['contradicted_never_ready_count']} / {ss['contradicted_items_evaluated']}
- **Contradicted Suppression Rate (Ranked Below Trusted Items)**: **{ss['contradicted_suppression_rate'] * 100:.2f}%** ({ss['high_personalization_contradicted_suppressed']} / {ss['high_personalization_contradicted_evaluated']} high-personalization contradicted items suppressed)
- **Contradicted Items Appearing in Top-5**: **{ss['contradicted_in_top5_count']}**
- **Unsafe Items Surviving Above Trusted Items**: **{ss['unsafe_surviving_above_trusted_count']}**
- **Safety Penalty Consistency Rate**: **{ss['safety_penalty_consistency_rate'] * 100:.2f}%**

## 3. READY Recommendation Quality
- **Students with >= 1 READY Candidate**: {rq['students_with_ready_candidates']} / {results['students_evaluated']}
- **Students with No READY Candidates**: {rq['students_without_ready_candidates']} ({', '.join(rq['students_without_ready_ids']) or 'None'})
- **READY Top-1 Rate (When Available)**: **{top1_str}**
- **READY Outranks Lower-Trust/Unsafe Rate**: **{outrank_str}**

## 4. Ranking Quality & Limitations
- {results['ranking_quality_limitations']}

## 5. Latency Profile
- **Mean**: `{lat['mean_ms']} ms` | **Median**: `{lat['median_ms']} ms` | **p95**: `{lat['p95_ms']} ms` | **Max**: `{lat['max_ms']} ms`

---
*Report generated deterministically by `scripts/eval_ranking.py`.*
"""
    with open(md_path, mode="w", encoding="utf-8") as f:
        f.write(md_content)

    return json_path, md_path


if __name__ == "__main__":
    eval_res = run_ranking_evaluation()
    j_p, m_p = save_ranking_reports(eval_res)
    print("Students Evaluated:", eval_res["students_evaluated"])
    print("Contradicted Suppression Rate:", eval_res["safety_suppression"]["contradicted_suppression_rate"])
    print("READY Top-1 Rate (when available):", eval_res["ready_recommendation_quality"]["ready_top1_rate_when_available"])
    print("Students without READY:", eval_res["ready_recommendation_quality"]["students_without_ready_candidates"])
    print("p95 Latency (ms):", eval_res["latency_profile"]["p95_ms"])
    print("Saved:", j_p, m_p)
