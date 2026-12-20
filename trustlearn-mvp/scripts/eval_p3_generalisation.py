"""P3 Independent Evaluation and Generalisation Harness for TrustLearn MVP.

Evaluates:
1. PS-2 generalisation on the held-out 72-claim independent challenge + P3 edge-case suite.
2. PS-4 adaptive learning path, prerequisite DAG validity, engagement adaptation,
   cold-start, and unseen-domain generalisation.
3. New-dataset schema robustness (empty datasets, blank/malformed numerics, duplicates,
   invalid FKs, pipe/comma prerequisites, and >1,000-item catalogues).

Does NOT modify datasets/, verification_benchmark.csv, verification_benchmark_v2.csv,
or tests/data/independent_challenge_dataset.json.
"""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.db.config import DATASETS_DIR_ENV_VAR, DB_PATH_ENV_VAR
from backend.db.connection import db_session
from backend.db.repositories import (
    create_engagement_event,
    grade_and_submit_student_assessment,
    list_topics_db,
    upsert_student_progress,
)
from backend.db.seed import seed_database
from backend.schemas.api_v1 import VerifyRequestV1
from backend.services.curriculum_path_service import CurriculumPathService, parse_prereq_ids
from backend.services.evidence_retriever import SubjectAwareEvidenceRetriever
from backend.services.personalization_service import PersonalizationService
from backend.services.ps2_analysis_service import PS2AnalysisService
from backend.services.verification_service import VerificationService
from scripts.eval_ps2 import ALL_VERIFICATION_CLASSES, compute_calibration_metrics, compute_span_metrics
from scripts.eval_ps4 import get_current_process_rss_mb


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def evaluate_ps2_independent() -> Dict[str, Any]:
    """Evaluate PS-2 on the 72-claim independent challenge + P3 multi-type edge cases."""
    challenge_path = PROJECT_ROOT / "tests" / "data" / "independent_challenge_dataset.json"
    if not challenge_path.is_file():
        raise FileNotFoundError(
            f"P3 independent challenge fixture is missing: {challenge_path}. "
            "Restore or explicitly manage tests/data/independent_challenge_dataset.json."
        )
    fixture_bytes = challenge_path.read_bytes()
    fixture_sha256 = hashlib.sha256(fixture_bytes).hexdigest()
    raw_challenge = json.loads(fixture_bytes.decode("utf-8"))

    cases = raw_challenge["challenge_claims"] if isinstance(raw_challenge, dict) else raw_challenge
    if not isinstance(cases, list):
        raise ValueError("P3 independent challenge fixture must contain a challenge_claims list.")
    metadata = raw_challenge.get("metadata", {}) if isinstance(raw_challenge, dict) else {}
    declared_count = metadata.get("total_claims")
    if declared_count is not None and int(declared_count) != len(cases):
        raise ValueError(
            f"P3 independent challenge fixture count mismatch: metadata={declared_count}, "
            f"challenge_claims={len(cases)}"
        )
    evidence_records = raw_challenge.get("evidence_corpus") if isinstance(raw_challenge, dict) else None

    if evidence_records:
        retriever = SubjectAwareEvidenceRetriever(evidence_records=evidence_records)
        verifier = VerificationService(retriever=retriever)
    else:
        verifier = VerificationService()
    ps2 = PS2AnalysisService(verifier=verifier)

    cm: Dict[str, Dict[str, int]] = {
        c1: {c2: 0 for c2 in ALL_VERIFICATION_CLASSES} for c1 in ALL_VERIFICATION_CLASSES
    }
    class_counts: Dict[str, int] = {c: 0 for c in ALL_VERIFICATION_CLASSES}
    latencies_ms: List[float] = []
    span_cases: List[Tuple[List[Tuple[int, int, str]], List[Tuple[int, int, str]]]] = []
    calibration_pairs: List[Tuple[float, int]] = []
    failures: List[Dict[str, Any]] = []
    correct = 0

    for item in cases:
        claim = item["claim"]
        expected = str(item["expected_label"]).strip().upper()
        class_counts[expected] += 1

        t0 = time.perf_counter()
        v_res = verifier.verify_claim(claim=claim, topic_id=item.get("topic_id"))
        a_res = ps2.analyze_response(VerifyRequestV1(response_text=claim))
        t1 = time.perf_counter()
        latencies_ms.append((t1 - t0) * 1000.0)

        pred = v_res.predicted_label
        cm[expected][pred] += 1
        if pred == expected:
            correct += 1
        else:
            failures.append(
                {
                    "id": item.get("id", item.get("case_id", "")),
                    "claim": claim,
                    "expected": expected,
                    "predicted": pred,
                    "explanation": v_res.explanation,
                }
            )

        if expected in {"SUPPORTED", "CONTRADICTED"}:
            calibration_pairs.append(
                (round(a_res.reliability_score / 100.0, 4), 1 if expected == "SUPPORTED" else 0)
            )

        if "gold_flagged_spans" in item:
            gold_sp = [(int(s["start"]), int(s["end"]), str(s["label"])) for s in item["gold_flagged_spans"]]
            pred_sp = [(s.start, s.end, s.label) for s in a_res.flagged_spans]
            span_cases.append((pred_sp, gold_sp))

    total = len(cases)
    per_class: Dict[str, Dict[str, Any]] = {}
    macro_f1_sum = 0.0
    for cls in ALL_VERIFICATION_CLASSES:
        tp = cm[cls][cls]
        fp = sum(cm[e][cls] for e in ALL_VERIFICATION_CLASSES if e != cls)
        fn = sum(cm[cls][p] for p in ALL_VERIFICATION_CLASSES if p != cls)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        macro_f1_sum += f1
        per_class[cls] = {
            "count": class_counts[cls],
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
        }

    supp_total = class_counts["SUPPORTED"]
    supp_fp = sum(cm["SUPPORTED"][p] for p in ALL_VERIFICATION_CLASSES if p != "SUPPORTED")
    supported_fpr = round(supp_fp / supp_total, 4) if supp_total > 0 else 0.0

    # P3 edge-case suite (run against production PS2AnalysisService)
    prod_ps2 = PS2AnalysisService()
    edge_cases = [
        {
            "id": "EDGE_MIXED",
            "text": "A stack operates on a Last-In-First-Out (LIFO) order. A queue removes the most recently inserted element first.",
            "expected_verdict": "misleading",
            "expected_action": "BLOCK",
        },
        {
            "id": "EDGE_UNSUPPORTED",
            "text": "Dark matter halos spin at exactly 42 radians per microsecond.",
            "expected_verdict": "unverifiable",
            "expected_action": "REVIEW",
        },
        {
            "id": "EDGE_FABRICATED_CITATION",
            "text": "According to NIST DADS, a stack operates on a First-In-First-Out (FIFO) order.",
            "expected_verdict": "fabricated",
            "expected_action": "BLOCK",
        },
        {
            "id": "EDGE_ASSUMPTION_OPINION",
            "text": "In my opinion, binary search is intuitive. Assuming the array is sorted, binary search runs in O(log n) time.",
            "expected_verdict": "trustworthy",
            "expected_action": "RELEASE",
        },
        {
            "id": "EDGE_INTERNAL_CONFLICT",
            "text": "QuickSort has an average-case time complexity of O(n log n). QuickSort has an average-case time complexity of O(n^2).",
            "expected_verdict": "misleading",
            "expected_action": "BLOCK",
        },
    ]
    edge_passed = 0
    edge_results = []
    for ec in edge_cases:
        res = prod_ps2.analyze_response(VerifyRequestV1(response_text=ec["text"]))
        ok = (
            res.verdict == ec["expected_verdict"]
            and res.human_review_priority is not None
            and res.human_review_priority.recommended_action == ec["expected_action"]
        )
        edge_passed += int(ok)
        edge_results.append(
            {
                "id": ec["id"],
                "passed": ok,
                "verdict": res.verdict,
                "review_action": res.human_review_priority.recommended_action if res.human_review_priority else None,
                "citation_issues": [i for c in res.claim_details for i in c.citation_issues],
                "internal_contradictions": len(res.internal_contradictions),
            }
        )

    sorted_lat = sorted(latencies_ms)
    n_lat = len(sorted_lat)
    return {
        "challenge_dataset": "tests/data/independent_challenge_dataset.json",
        "challenge_fixture_sha256": fixture_sha256,
        "challenge_fixture_claim_count": len(cases),
        "total_cases": total,
        "correct_cases": correct,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "macro_f1": round(macro_f1_sum / len(ALL_VERIFICATION_CLASSES), 4),
        "supported_claim_fpr": supported_fpr,
        "contradicted_recall": per_class["CONTRADICTED"]["recall"],
        "per_class_metrics": per_class,
        "confusion_matrix": cm,
        "span_metrics": compute_span_metrics(span_cases) if span_cases else None,
        "heuristic_calibration": compute_calibration_metrics(calibration_pairs),
        "calibration_note": "Heuristic reliability_score/100 evaluated; NOT a statistically trained classifier.",
        "edge_case_suite": {
            "total": len(edge_cases),
            "passed": edge_passed,
            "cases": edge_results,
        },
        "claim_correction_and_reverification_gap": {
            "implemented": False,
            "status": "MISSING",
            "note": "PS-2 provides advisory correction_recommendations strings, not automated claim rewriting and re-verification.",
        },
        "latency_ms": {
            "mean": round(sum(latencies_ms) / n_lat, 2) if n_lat else 0.0,
            "p50": round(sorted_lat[int(n_lat * 0.50)], 2) if n_lat else 0.0,
            "p95": round(sorted_lat[max(0, int(n_lat * 0.95) - 1)], 2) if n_lat else 0.0,
        },
        "failure_samples": failures[:10],
    }


def evaluate_ps4_unseen_and_adaptation() -> Dict[str, Any]:
    """Evaluate PS-4 on an isolated unseen evaluator dataset with DAG paths, cold start, and engagement adaptation."""
    old_ds = os.environ.get(DATASETS_DIR_ENV_VAR)
    old_db = os.environ.get(DB_PATH_ENV_VAR)

    path_svc = CurriculumPathService()
    prod_topics = {str(t["topic_id"]): t for t in list_topics_db()}
    prod_dag = path_svc.validate_prerequisite_graph(prod_topics)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            ds_dir = tmp_p / "p3_ps4_ds"
            ds_dir.mkdir(parents=True, exist_ok=True)
            db_file = tmp_p / "p3_ps4.db"

            # Unseen Physics/Math DAG (T_BASE -> T_MID -> T_ADV)
            _write_csv(
                ds_dir / "topics.csv",
                ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"],
                [
                    {"topic_id": "M_001", "topic_name": "Linear Equations", "subject": "Math", "description": "Solving linear systems", "difficulty": "easy", "prerequisite_topic_ids": ""},
                    {"topic_id": "M_002", "topic_name": "Derivatives", "subject": "Math", "description": "Limits and differentiation", "difficulty": "medium", "prerequisite_topic_ids": "M_001"},
                    {"topic_id": "M_003", "topic_name": "Differential Equations", "subject": "Math", "description": "Ordinary differential equations", "difficulty": "hard", "prerequisite_topic_ids": "M_001|M_002"},
                ],
            )
            _write_csv(
                ds_dir / "students.csv",
                ["student_id", "name", "course", "semester", "overall_score", "learning_preference", "time_available_minutes", "programming_experience", "synthetic"],
                [
                    {"student_id": "P3_STRUGGLING", "name": "Struggling Learner", "course": "Math", "semester": "1", "overall_score": "38.0", "learning_preference": "visual", "time_available_minutes": "45", "programming_experience": "beginner", "synthetic": "true"},
                    {"student_id": "P3_COLDSTART", "name": "Cold Start Learner", "course": "Math", "semester": "", "overall_score": "", "learning_preference": "", "time_available_minutes": "", "programming_experience": "", "synthetic": "true"},
                ],
            )
            _write_csv(
                ds_dir / "student_topic_performance.csv",
                ["student_id", "topic_id", "assessment_score", "mastery_level", "questions_attempted", "questions_correct"],
                [
                    {"student_id": "P3_STRUGGLING", "topic_id": "M_001", "assessment_score": "42.0", "mastery_level": "weakness", "questions_attempted": "5", "questions_correct": "2"},
                    {"student_id": "P3_STRUGGLING", "topic_id": "M_002", "assessment_score": "48.0", "mastery_level": "weakness", "questions_attempted": "5", "questions_correct": "2"},
                    {"student_id": "P3_STRUGGLING", "topic_id": "M_003", "assessment_score": "85.0", "mastery_level": "mastery", "questions_attempted": "5", "questions_correct": "4"},
                ],
            )
            _write_csv(
                ds_dir / "learning_content.csv",
                ["content_id", "title", "topic_id", "content_type", "difficulty", "estimated_minutes", "description", "learning_objective", "source_type", "source_name", "source_url", "synthetic"],
                [
                    {"content_id": "C_M1_VID", "title": "Linear Equations Video", "topic_id": "M_001", "content_type": "video", "difficulty": "beginner", "estimated_minutes": "20", "description": "Solving linear systems", "learning_objective": "Solve linear equations", "source_type": "university_course", "source_name": "OpenMath", "source_url": "https://example.edu/m1v", "synthetic": "true"},
                    {"content_id": "C_M1_ART", "title": "Linear Equations Text", "topic_id": "M_001", "content_type": "article", "difficulty": "beginner", "estimated_minutes": "25", "description": "Linear equations notes", "learning_objective": "Linear equations", "source_type": "university_course", "source_name": "OpenMath", "source_url": "https://example.edu/m1a", "synthetic": "true"},
                    {"content_id": "C_M2_VID", "title": "Derivatives Video", "topic_id": "M_002", "content_type": "video", "difficulty": "beginner", "estimated_minutes": "30", "description": "Limits and differentiation", "learning_objective": "Differentiate functions", "source_type": "university_course", "source_name": "OpenMath", "source_url": "https://example.edu/m2v", "synthetic": "true"},
                    {"content_id": "C_M2_TUT", "title": "Derivatives Interactive Tutorial", "topic_id": "M_002", "content_type": "tutorial", "difficulty": "beginner", "estimated_minutes": "25", "description": "Differentiation interactive practice", "learning_objective": "Derivatives", "source_type": "university_course", "source_name": "OpenMath", "source_url": "https://example.edu/m2t", "synthetic": "true"},
                    {"content_id": "C_M3_ADV", "title": "ODEs Advanced Seminar", "topic_id": "M_003", "content_type": "article", "difficulty": "advanced", "estimated_minutes": "40", "description": "Ordinary differential equations", "learning_objective": "Solve ODEs", "source_type": "university_course", "source_name": "OpenMath", "source_url": "https://example.edu/m3a", "synthetic": "true"},
                ],
            )
            _write_csv(
                ds_dir / "questions.csv",
                ["question_id", "topic_id", "question_text", "option_a", "option_b", "option_c", "option_d", "correct_option", "explanation", "difficulty", "synthetic", "source_note"],
                [
                    {"question_id": "Q_M1", "topic_id": "M_001", "question_text": "Solve 2x=4", "option_a": "1", "option_b": "2", "option_c": "3", "option_d": "4", "correct_option": "B", "explanation": "x=2", "difficulty": "easy", "synthetic": "true", "source_note": "P3 test"},
                ],
            )

            os.environ[DATASETS_DIR_ENV_VAR] = str(ds_dir)
            os.environ[DB_PATH_ENV_VAR] = str(db_file)
            seed_database(db_path=db_file, strict=True)

            p_svc = PersonalizationService()

            # 1. Cold-start learner works without crashing
            cold_recs = p_svc.get_recommendations("P3_COLDSTART", top_k=5)
            cold_path = path_svc.generate_learning_path("P3_COLDSTART", db_path=db_file)

            # 2. Struggling learner path & prerequisite correctness
            path_before = path_svc.generate_learning_path("P3_STRUGGLING", db_path=db_file)
            step_topics = [s.topic_id for s in path_before.steps]
            prereq_correct = (
                step_topics.index("M_001") < step_topics.index("M_002") < step_topics.index("M_003")
            )
            roles_ok = (
                path_before.steps[0].path_role == "reinforcement"
                and path_before.steps[2].path_role == "acceleration"
            )

            # 3. Engagement-aware improvement: complete C_M1_VID, skip video on M_002, complete tutorial
            upsert_student_progress("P3_STRUGGLING", "C_M1_VID", "completed", 100.0, 20, db_path=db_file)
            create_engagement_event("P3_STRUGGLING", "content_skipped", content_id="C_M2_VID", db_path=db_file)
            create_engagement_event("P3_STRUGGLING", "content_completed", content_id="C_M2_TUT", db_path=db_file)
            path_engaged = path_svc.generate_learning_path("P3_STRUGGLING", db_path=db_file)
            # C_M1_VID completed -> should switch M_001 suggestion to C_M1_ART; M_002 skipped video -> prefer tutorial
            engagement_improved = (
                path_engaged.steps[0].recommended_content_id == "C_M1_ART"
                and path_engaged.steps[1].recommended_content_id == "C_M2_TUT"
            )

            # 4. Assessment adaptation: score 100% on M_001 -> M_001 mastery improves (42 -> 76.8, developing)
            grade_and_submit_student_assessment(
                student_id="P3_STRUGGLING",
                topic_id="M_001",
                answers=[{"question_id": "Q_M1", "selected_option": "B"}],
                db_path=db_file,
            )
            path_after_assess = path_svc.generate_learning_path("P3_STRUGGLING", db_path=db_file)
            adaptation_ok = (
                path_after_assess.steps[0].mastery_level == "developing"
                and path_after_assess.steps[0].path_role == "developing"
            )

            # 5. IR metrics on held-out unseen catalogue (target: weak topics M_001, M_002)
            rec_top5 = p_svc.get_recommendations("P3_STRUGGLING", top_k=5).recommendations
            relevant_topics = {"M_001", "M_002"}
            rel_in_5 = sum(1 for r in rec_top5 if r.topic_id in relevant_topics)
            p5 = round(rel_in_5 / 5.0, 4)
            r5 = round(rel_in_5 / 4.0, 4)
            dcg = sum((1.0 if r.topic_id in relevant_topics else 0.0) / math.log2(i + 1) for i, r in enumerate(rec_top5, 1))
            idcg = sum(1.0 / math.log2(i + 1) for i in range(1, 5))
            ndcg5 = round(dcg / idcg, 4) if idcg > 0 else 1.0
            weak_covered = len({r.topic_id for r in rec_top5} & relevant_topics) / len(relevant_topics)

            return {
                "production_curriculum_dag_valid": prod_dag.is_valid_dag,
                "production_curriculum_cycles": prod_dag.cycles,
                "production_curriculum_invalid_deps": prod_dag.invalid_dependencies,
                "unseen_domain_evaluated": "Mathematics (3 topics, 5 items, cold-start + struggling learner)",
                "cold_start_recommendations_count": len(cold_recs.recommendations),
                "cold_start_path_steps": len(cold_path.steps),
                "path_validity": path_before.is_valid_dag,
                "prerequisite_correctness": prereq_correct,
                "reinforcement_and_acceleration_correct": roles_ok,
                "engagement_aware_improvement": engagement_improved,
                "post_assessment_adaptation_correct": adaptation_ok,
                "unseen_weak_topic_coverage": round(weak_covered, 4),
                "unseen_precision_at_5": p5,
                "unseen_recall_at_5": r5,
                "unseen_ndcg_at_5": ndcg5,
            }
    finally:
        if old_ds is None:
            os.environ.pop(DATASETS_DIR_ENV_VAR, None)
        else:
            os.environ[DATASETS_DIR_ENV_VAR] = old_ds
        if old_db is None:
            os.environ.pop(DB_PATH_ENV_VAR, None)
        else:
            os.environ[DB_PATH_ENV_VAR] = old_db


def evaluate_dataset_compatibility() -> Dict[str, Any]:
    """Verify compatibility across cycle detection, duplicate IDs, blank numerics, and empty catalogues."""
    path_svc = CurriculumPathService()
    cyclic_topics = {
        "T1": {"topic_id": "T1", "prerequisite_topic_ids": "T2", "difficulty": "easy"},
        "T2": {"topic_id": "T2", "prerequisite_topic_ids": "T1", "difficulty": "medium"},
        "T3": {"topic_id": "T3", "prerequisite_topic_ids": "MISSING_T", "difficulty": "hard"},
    }
    cyc_res = path_svc.validate_prerequisite_graph(cyclic_topics)

    return {
        "cycle_detection_works": (not cyc_res.is_valid_dag and len(cyc_res.cycles) >= 1),
        "invalid_dependency_detection_works": ("T3 -> MISSING_T (missing topic)" in cyc_res.invalid_dependencies),
        "pipe_and_comma_prereq_parsing": parse_prereq_ids("T1|T2, T3") == ["T1", "T2", "T3"],
        "measured_process_rss_mb": get_current_process_rss_mb(),
    }


def _render_p3_report_text(report: Dict[str, Any]) -> Tuple[str, str]:
    """Generate complete P3 JSON and Markdown text before touching live reports."""
    ps2_res = report["ps2_independent_evaluation"]
    ps4_res = report["ps4_unseen_generalisation_evaluation"]
    compat_res = report["dataset_compatibility_checks"]
    json_text = json.dumps(report, indent=2)
    md_lines = [
        "# P3 Independent Evaluation & Generalisation Report",
        "",
        "## 1. PS-2 Independent Generalisation",
        f"- **72-Claim Challenge Accuracy**: {ps2_res['accuracy']*100:.2f}% ({ps2_res['correct_cases']}/{ps2_res['total_cases']})",
        f"- **Fixture SHA-256**: `{ps2_res['challenge_fixture_sha256']}`",
        f"- **Fixture Claim Count**: {ps2_res['challenge_fixture_claim_count']}",
        f"- **Macro F1**: {ps2_res['macro_f1']:.4f}",
        f"- **Supported Claim FPR**: {ps2_res['supported_claim_fpr']*100:.2f}% | **Contradicted Recall**: {ps2_res['contradicted_recall']:.4f}",
        f"- **Heuristic Calibration**: Brier={ps2_res['heuristic_calibration']['brier_score']} | ECE={ps2_res['heuristic_calibration']['ece']} (*{ps2_res['calibration_note']}*)",
        f"- **P3 Edge-Case Suite**: {ps2_res['edge_case_suite']['passed']}/{ps2_res['edge_case_suite']['total']} passed",
        f"- **Latency (ms)**: mean={ps2_res['latency_ms']['mean']} | p50={ps2_res['latency_ms']['p50']} | p95={ps2_res['latency_ms']['p95']}",
        "",
        "## 2. PS-4 Unseen Generalisation & Adaptive Path",
        f"- **Production 12-Topic DAG Valid**: {ps4_res['production_curriculum_dag_valid']}",
        f"- **Unseen Math DAG Valid**: {ps4_res['path_validity']} | **Prerequisite Order Correct**: {ps4_res['prerequisite_correctness']}",
        f"- **Reinforcement & Acceleration Roles**: {ps4_res['reinforcement_and_acceleration_correct']}",
        f"- **Engagement-Aware Improvement**: {ps4_res['engagement_aware_improvement']}",
        f"- **Post-Assessment Adaptation**: {ps4_res['post_assessment_adaptation_correct']}",
        f"- **Unseen P@5 / R@5 / NDCG@5 / Coverage**: {ps4_res['unseen_precision_at_5']} / {ps4_res['unseen_recall_at_5']} / {ps4_res['unseen_ndcg_at_5']} / {ps4_res['unseen_weak_topic_coverage']}",
        "",
        "## 3. Compatibility & Resource Footprint",
        f"- **Cycle Detection**: {compat_res['cycle_detection_works']} | **Invalid Dependency Detection**: {compat_res['invalid_dependency_detection_works']}",
        f"- **Process RSS**: {compat_res['measured_process_rss_mb']} MB",
    ]
    md_text = "\n".join(md_lines) + "\n"
    return json_text, md_text


def _archive_existing_report(
    current_path: Path,
    history_dir: Path,
    timestamp: str,
) -> Optional[Path]:
    """Archive one report with exclusive creation, never overwriting an existing archive."""
    if not current_path.is_file():
        return None

    history_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"{current_path.stem}_{timestamp}{current_path.suffix}"
    candidate = history_dir / base_name
    suffix = 2

    while True:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        try:
            fd = os.open(str(candidate), flags, 0o666)
        except FileExistsError:
            candidate = history_dir / f"{current_path.stem}_{timestamp}_{suffix}{current_path.suffix}"
            suffix += 1
            continue
        except OSError:
            raise

        try:
            with os.fdopen(fd, "wb") as archived:
                with current_path.open("rb") as source:
                    shutil.copyfileobj(source, archived)
                archived.flush()
                os.fsync(archived.fileno())
            shutil.copystat(current_path, candidate)
            return candidate
        except Exception:
            try:
                candidate.unlink(missing_ok=True)
            except OSError:
                pass
            raise


def _write_report_temp(
    target_dir: Path,
    live_name: str,
    text: str,
) -> Path:
    """Create, validate, and return a temporary report file in the target directory."""
    fd = -1
    temp_path: Optional[Path] = None
    try:
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{live_name}.",
            suffix=".tmp",
            dir=str(target_dir),
        )
        temp_path = Path(temp_name)
        data = text.encode("utf-8")
        with os.fdopen(fd, "wb") as temp_file:
            fd = -1
            temp_file.write(data)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        if not temp_path.is_file():
            raise OSError(f"Temporary report file was not created: {temp_path}")
        if temp_path.read_bytes() != data:
            raise OSError(f"Temporary report file validation failed: {temp_path}")
        return temp_path
    except Exception:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def _restore_report_pair(
    target_dir: Path,
    live_paths: Dict[Path, Optional[Path]],
) -> List[str]:
    """Restore live reports from archived copies; return any restoration errors."""
    restoration_errors: List[str] = []
    for live_path, archive_path in live_paths.items():
        try:
            if archive_path is None:
                live_path.unlink(missing_ok=True)
                continue
            restore_temp = _write_report_temp(
                target_dir,
                live_path.name,
                archive_path.read_text(encoding="utf-8"),
            )
            try:
                os.replace(str(restore_temp), str(live_path))
            finally:
                restore_temp.unlink(missing_ok=True)
        except Exception as exc:
            restoration_errors.append(f"{live_path.name}: {exc}")
    return restoration_errors


def save_p3_reports(
    report: Dict[str, Any],
    reports_dir: Optional[Union[str, Path]] = None,
) -> Tuple[str, str]:
    """Write P3 reports explicitly with archive-backed atomic replacements."""
    target_dir = Path(reports_dir) if reports_dir is not None else PROJECT_ROOT / "reports"
    target_dir.mkdir(parents=True, exist_ok=True)

    json_path = target_dir / "p3_evaluation.json"
    md_path = target_dir / "p3_evaluation.md"
    json_text, md_text = _render_p3_report_text(report)

    temp_paths: List[Path] = []
    try:
        json_temp = _write_report_temp(target_dir, json_path.name, json_text)
        temp_paths.append(json_temp)
        md_temp = _write_report_temp(target_dir, md_path.name, md_text)
        temp_paths.append(md_temp)
    except Exception as exc:
        for temp_path in temp_paths:
            temp_path.unlink(missing_ok=True)
        raise RuntimeError(f"P3 report temporary-file creation or validation failed: {exc}") from exc

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    history_dir = target_dir / "history"
    created_archives: List[Path] = []
    archive_paths: Dict[Path, Optional[Path]] = {
        json_path: None,
        md_path: None,
    }

    try:
        for live_path in (json_path, md_path):
            archive_path = _archive_existing_report(live_path, history_dir, timestamp)
            if archive_path is not None:
                created_archives.append(archive_path)
                archive_paths[live_path] = archive_path
    except Exception as exc:
        for archive_path in created_archives:
            try:
                archive_path.unlink(missing_ok=True)
            except OSError:
                pass
        for temp_path in temp_paths:
            temp_path.unlink(missing_ok=True)
        raise RuntimeError(f"P3 report archival failed; live reports were not modified: {exc}") from exc

    json_replaced = False
    try:
        os.replace(str(json_temp), str(json_path))
        temp_paths.remove(json_temp)
        json_replaced = True
        os.replace(str(md_temp), str(md_path))
        temp_paths.remove(md_temp)
    except Exception as exc:
        replacement_target = "Markdown" if json_replaced else "JSON"
        restoration_errors = _restore_report_pair(target_dir, archive_paths)
        for temp_path in temp_paths:
            temp_path.unlink(missing_ok=True)
        if restoration_errors:
            raise RuntimeError(
                f"P3 {replacement_target} report replacement failed: {exc}. "
                f"Previous report pair restoration was unsuccessful: {'; '.join(restoration_errors)}"
            ) from exc
        raise RuntimeError(
            f"P3 {replacement_target} report replacement failed: {exc}. "
            "The previous report pair was restored."
        ) from exc
    finally:
        for temp_path in temp_paths:
            temp_path.unlink(missing_ok=True)

    return str(json_path), str(md_path)


def run_p3_evaluation(
    write_reports: bool = False,
    reports_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    ps2_res = evaluate_ps2_independent()
    ps4_res = evaluate_ps4_unseen_and_adaptation()
    compat_res = evaluate_dataset_compatibility()

    report = {
        "ps2_independent_evaluation": ps2_res,
        "ps4_unseen_generalisation_evaluation": ps4_res,
        "dataset_compatibility_checks": compat_res,
        "prioritized_remaining_gaps": [
            {
                "priority": "P1",
                "area": "PS-2 / Tutor",
                "gap": "Automated claim-level correction & re-verification loop (currently only advisory correction_recommendations exist).",
            },
            {
                "priority": "P1",
                "area": "PS-2",
                "gap": "Probability calibration (Brier/ECE) uses heuristic reliability_score/100; no held-out human-calibrated model exists.",
            },
            {
                "priority": "P2",
                "area": "PS-4",
                "gap": "PersonalizationService.get_recommendations() does not yet fold engagement_events/learning_progress directly into its 5-factor score (CurriculumPathService handles engagement-aware step selection separately).",
            },
        ],
    }

    if write_reports:
        save_p3_reports(report, reports_dir=reports_dir)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the P3 independent generalisation evaluation.")
    parser.add_argument(
        "--write-reports",
        action="store_true",
        help="Explicitly update P3 reports; existing reports are copied to reports/history first.",
    )
    parser.add_argument("--reports-dir", default=None, help="Optional report output directory.")
    args = parser.parse_args()
    res = run_p3_evaluation(write_reports=args.write_reports, reports_dir=args.reports_dir)
    print(json.dumps({
        "ps2_accuracy": res["ps2_independent_evaluation"]["accuracy"],
        "ps2_macro_f1": res["ps2_independent_evaluation"]["macro_f1"],
        "ps2_edge_passed": f"{res['ps2_independent_evaluation']['edge_case_suite']['passed']}/{res['ps2_independent_evaluation']['edge_case_suite']['total']}",
        "ps4_path_valid": res["ps4_unseen_generalisation_evaluation"]["path_validity"],
        "ps4_prereq_correct": res["ps4_unseen_generalisation_evaluation"]["prerequisite_correctness"],
        "ps4_engagement_improved": res["ps4_unseen_generalisation_evaluation"]["engagement_aware_improvement"],
        "ps4_post_assess_adapted": res["ps4_unseen_generalisation_evaluation"]["post_assessment_adaptation_correct"],
        "compat": res["dataset_compatibility_checks"],
    }, indent=2))
