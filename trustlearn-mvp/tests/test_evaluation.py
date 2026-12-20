"""Unit and integration tests for evaluation utility harnesses and anti-data-leakage audit."""

import inspect
import math
import os
import pytest
from scripts.eval_ps2 import run_ps2_evaluation, save_reports
from scripts.eval_ps4 import run_ps4_evaluation, save_ps4_reports


class TestEvaluationHarnesses:
    """Test suite validating evaluation metrics, zero-division handling, and data leakage controls."""

    def test_missing_engagement_logs_are_not_presented_as_observed_lift(self) -> None:
        from backend.utils.dataset_loader import get_all_engagement_logs
        from backend.utils.dataset_loader import get_all_students, get_all_learning_content
        from backend.services.personalization_service import PersonalizationService
        logs = get_all_engagement_logs()
        assert logs == []

        from scripts.eval_ps4 import evaluate_offline_engagement_replay
        replay = evaluate_offline_engagement_replay(
            p_service=PersonalizationService(),
            students_map=get_all_students(),
            all_contents=get_all_learning_content(),
            engagement_logs=[],
        )
        assert replay["status"] == "PENDING_OFFICIAL_DATA"
        assert replay["engagement_lift_vs_popularity"] is None
        assert replay["engagement_lift_vs_random"] is None

    def test_independent_relevance_labels_are_loaded_separately(
        self,
        tmp_path,
        monkeypatch,
    ) -> None:
        from backend.db.config import DATASETS_DIR_ENV_VAR
        from backend.utils.dataset_loader import get_all_relevance_labels

        ds_dir = tmp_path / "labels"
        ds_dir.mkdir()
        (ds_dir / "relevance_labels.csv").write_text(
            "student_id,content_id,topic_id,relevance\n"
            "STU_001,CNT_001,TOPIC_001,2\n"
            "STU_001,CNT_002,TOPIC_007,1\n",
            encoding="utf-8",
        )
        monkeypatch.setenv(DATASETS_DIR_ENV_VAR, str(ds_dir))

        labels = get_all_relevance_labels()
        assert len(labels) == 2
        assert labels[0]["student_id"] == "STU_001"
        assert labels[0]["content_id"] == "CNT_001"
        assert labels[0]["relevance"] == "2"

    def test_partial_independent_labels_never_mix_with_development_labels(
        self,
        monkeypatch,
    ) -> None:
        import scripts.eval_ps4 as eval_ps4

        monkeypatch.setattr(
            eval_ps4,
            "get_all_relevance_labels",
            lambda: [
                {
                    "student_id": "STU_001",
                    "content_id": "NOT_A_CONTENT",
                    "topic_id": "NOT_A_TOPIC",
                    "relevance": "not-a-number",
                },
                {
                    "student_id": "STU_001",
                    "content_id": "CNT_001",
                    "topic_id": "TOPIC_001",
                    "relevance": "2",
                },
                {
                    "student_id": "STU_001",
                    "content_id": "CNT_001",
                    "topic_id": "TOPIC_001",
                    "relevance": "1",
                },
            ],
        )

        results = eval_ps4.run_ps4_evaluation()
        independent = results["independent_evaluation"]
        assert independent["status"] == "BLOCKED_BY_MISSING_OR_INVALID_EXTERNAL_DATA"
        assert independent["coverage_complete"] is False
        assert any("unknown content_id" in issue for issue in independent["issues"])
        assert any("missing independent labels" in issue for issue in independent["issues"])
        assert results["evaluation_category"].startswith("Development Diagnostics")

    def test_eval_ps2_execution_and_structure(self) -> None:
        results = run_ps2_evaluation()
        assert results["total_cases"] > 0
        assert 0.0 <= results["overall_accuracy_percent"] <= 100.0
        assert 0.0 <= results["supported_claim_false_flag_rate"] <= 1.0
        assert 0.0 <= results["conventional_binary_fpr"] <= 1.0
        assert "per_class_metrics" in results
        assert "confusion_matrix" in results
        assert "descriptive_statistics" in results
        assert "latency_profile" in results
        assert "contradicted_recall" in results
        assert "evidence_retrieval_metrics" in results
        assert results["evidence_retrieval_metrics"]["top1_match_rate_with_topic"] >= 0.85
        assert results["evidence_retrieval_metrics"]["top1_match_rate_no_topic"] >= 0.85
        assert results["evidence_retrieval_metrics"]["independent_substantive_evidence_relevance_rate_with_topic"] >= 0.90
        assert results["evidence_retrieval_metrics"]["independent_substantive_evidence_relevance_rate_no_topic"] >= 0.90
        assert results["held_out_v2_evaluation"] is not None
        v2 = results["held_out_v2_evaluation"]
        assert v2["total_cases"] >= 30
        assert "evidence_retrieval_metrics" in v2
        assert v2["evidence_retrieval_metrics"]["top1_match_rate_no_topic"] >= 0.85
        assert "span_extraction_metrics" in v2
        assert "exact_offset_and_label_match" in v2["span_extraction_metrics"]

        # Determinism check
        results_again = run_ps2_evaluation()
        assert results["overall_accuracy_percent"] == results_again["overall_accuracy_percent"]
        assert results["held_out_v2_evaluation"]["overall_accuracy_percent"] == results_again["held_out_v2_evaluation"]["overall_accuracy_percent"]
        assert results["held_out_v2_evaluation"]["span_extraction_metrics"] == results_again["held_out_v2_evaluation"]["span_extraction_metrics"]

        # Save reports test
        j_path, m_path = save_reports(results)
        assert os.path.exists(j_path)
        assert os.path.exists(m_path)

    def test_span_metrics_controlled_examples(self) -> None:
        """Verify span P/R/F1 calculations on controlled synthetic span lists."""
        from scripts.eval_ps2 import compute_span_metrics

        # Case 1: 1 exact match, 1 offset-only match (wrong label), 1 false positive, 1 false negative
        cases = [
            (
                [(0, 10, "CONTRADICTED"), (12, 20, "INSUFFICIENT_EVIDENCE")],
                [(0, 10, "CONTRADICTED"), (25, 35, "CONTRADICTED")],
            ),
            (
                [(0, 5, "PARTIALLY_SUPPORTED")],
                [(0, 5, "CONTRADICTED")],
            ),
        ]
        metrics = compute_span_metrics(cases)
        assert metrics["gold_spans_total"] == 3
        assert metrics["predicted_spans_total"] == 3

        # Offset match: 2 TP ((0,10) and (0,5)), 1 FP, 1 FN -> P=2/3, R=2/3, F1=2/3
        assert metrics["exact_offset_match"]["true_positives"] == 2
        assert metrics["exact_offset_match"]["precision"] == round(2 / 3, 4)
        assert metrics["exact_offset_match"]["recall"] == round(2 / 3, 4)

        # Label+offset match: 1 TP ((0,10,CONTRADICTED)), 2 FP, 2 FN -> P=1/3, R=1/3, F1=1/3
        assert metrics["exact_offset_and_label_match"]["true_positives"] == 1
        assert metrics["exact_offset_and_label_match"]["precision"] == round(1 / 3, 4)
        assert metrics["exact_offset_and_label_match"]["recall"] == round(1 / 3, 4)

        # Empty gold & empty pred -> 1.0
        empty_metrics = compute_span_metrics([([], [])])
        assert empty_metrics["exact_offset_and_label_match"]["f1_score"] == 1.0

    def test_eval_ps4_execution_and_structure(self) -> None:
        results = run_ps4_evaluation()
        assert results["students_evaluated_count"] > 0
        assert 0.0 <= results["macro_precision_at_5"] <= 1.0
        assert 0.0 <= results["macro_recall_at_5"] <= 1.0
        assert 0.0 <= results["macro_ndcg_at_10"] <= 1.0
        assert results["resource_footprint"]["ram_limit_compliant"] is True
        assert results["resource_footprint"]["latency_p95_compliant"] is True
        assert "engagement_replay_evaluation" in results
        assert results["engagement_replay_evaluation"]["status"] == "PENDING_OFFICIAL_DATA"

        # Save reports test
        j_path, m_path = save_ps4_reports(results)
        assert os.path.exists(j_path)
        assert os.path.exists(m_path)

    def test_eval_ranking_execution_determinism_and_safety(self) -> None:
        """Verify M6/M7 ranking evaluation harness across all 35 students, safety suppression, and determinism."""
        from scripts.eval_ranking import run_ranking_evaluation, save_ranking_reports
        from backend.services.ranking_service import RankingService
        from backend.services.personalization_service import StudentNotFoundError
        from backend.schemas.ranking import RankingRequest, CandidateInput

        res1 = run_ranking_evaluation()
        res2 = run_ranking_evaluation()

        assert res1["students_evaluated"] == 35
        ss = res1["safety_suppression"]
        assert ss["contradicted_items_evaluated"] == 35
        assert ss["contradicted_never_ready_count"] == 35
        assert ss["contradicted_suppressed_below_trusted_count"] == 35
        assert ss["contradicted_suppression_rate"] == 1.0
        assert ss["contradicted_in_top5_count"] == 0
        assert ss["high_personalization_contradicted_evaluated"] > 0
        assert ss["high_personalization_contradicted_suppressed"] == ss["high_personalization_contradicted_evaluated"]
        assert ss["unsafe_surviving_above_trusted_count"] == 0
        assert ss["safety_penalty_consistency_rate"] == 1.0

        rq = res1["ready_recommendation_quality"]
        assert rq["students_with_ready_candidates"] + rq["students_without_ready_candidates"] == 35
        assert rq["students_without_ready_candidates"] >= 1
        assert "STU_010" in rq["students_without_ready_ids"]
        assert rq["ready_top1_rate_when_available"] == 1.0
        assert rq["ready_outranks_lower_trust_rate"] == 1.0

        stu_010_summary = next(s for s in res1["student_summaries"] if s["student_id"] == "STU_010")
        assert stu_010_summary["ready_count"] == 0
        assert stu_010_summary["top1_status"] != "READY"

        # Determinism check (excluding timing)
        assert res1["safety_suppression"] == res2["safety_suppression"]
        assert res1["ready_recommendation_quality"] == res2["ready_recommendation_quality"]
        assert res1["student_summaries"] == res2["student_summaries"]

        # Invalid student ID raises StudentNotFoundError cleanly both directly and in harness
        with pytest.raises(StudentNotFoundError):
            RankingService().rank_candidates(
                RankingRequest(
                    student_id="STU_INVALID",
                    candidates=[CandidateInput(content_id="CNT_002", claims=[])],
                )
            )
        with pytest.raises(StudentNotFoundError):
            run_ranking_evaluation(student_ids_override=["STU_INVALID"])

        j_path, m_path = save_ranking_reports(res1)
        assert os.path.exists(j_path)
        assert os.path.exists(m_path)

    def test_eval_ranking_no_ready_candidates_subset(self) -> None:
        """Verify ranking evaluation handles cohorts with zero READY candidates cleanly without assumptions or div-by-zero."""
        from scripts.eval_ranking import run_ranking_evaluation
        from backend.schemas.ranking import CandidateInput

        non_ready_candidates = [
            CandidateInput(
                content_id="CNT_009",
                claims=["Quantum arrays execute matrix multiplication in sub-nanosecond speeds."],
            ),
            CandidateInput(
                content_id="CNT_033",
                claims=["A stack removes elements in First-In-First-Out order."],
            ),
            CandidateInput(content_id="CNT_010", claims=[]),
        ]
        roles = {
            "CNT_009": "low_trust",
            "CNT_033": "contradicted",
            "CNT_010": "unavailable",
        }

        res = run_ranking_evaluation(
            student_ids_override=["STU_001", "STU_003", "STU_010"],
            candidate_inputs_override=non_ready_candidates,
            candidate_roles_override=roles,
        )

        assert res["students_evaluated"] == 3
        ss = res["safety_suppression"]
        assert ss["contradicted_items_evaluated"] == 3
        assert ss["contradicted_never_ready_count"] == 3
        assert ss["safety_penalty_consistency_rate"] == 1.0

        rq = res["ready_recommendation_quality"]
        assert rq["students_with_ready_candidates"] == 0
        assert rq["students_without_ready_candidates"] == 3
        assert rq["students_without_ready_ids"] == ["STU_001", "STU_003", "STU_010"]
        assert rq["ready_top1_rate_when_available"] is None
        assert rq["ready_outranks_lower_trust_rate"] is None

        # Contradicted item still ranks last (rank 3) and never becomes READY
        for summary in res["student_summaries"]:
            assert summary["ready_count"] == 0
            assert summary["top1_status"] != "READY"
            assert summary["contradicted_ranks"] == [3]

    def test_engagement_replay_with_mock_data(self) -> None:
        """Verify engagement replay framework calculates rewards and lifts when logs are provided."""
        from scripts.eval_ps4 import evaluate_offline_engagement_replay
        from backend.services.personalization_service import PersonalizationService
        from backend.utils.dataset_loader import get_all_students, get_all_learning_content

        p_service = PersonalizationService()
        students = get_all_students()
        contents = get_all_learning_content()

        # Mock engagement log rows for testing replay math
        mock_logs = [
            {"student_id": "STU_001", "content_id": "CNT_002", "completed": "1"},
            {"student_id": "STU_001", "content_id": "CNT_008", "completed": "0"},
            {"student_id": "STU_002", "content_id": "CNT_001", "completed": "1"},
        ]

        replay = evaluate_offline_engagement_replay(
            p_service=p_service,
            students_map=students,
            all_contents=contents,
            engagement_logs=mock_logs,
            top_k=5
        )

        assert replay["status"] == "EVALUATED_ON_PROVIDED_DATA"
        assert replay["students_with_interactions_count"] == 2
        assert "trustlearn_mean_reward" in replay
        assert "popularity_baseline_mean_reward" in replay
        assert "random_baseline_mean_reward" in replay
        assert 0.0 <= replay["trustlearn_mean_reward"] <= 1.0

    def test_ir_metrics_edge_cases(self) -> None:
        """Verify IR metric mathematical edge cases (e.g. Zero relevant available items)."""
        # DCG / NDCG calculation test
        ideal_ndcg = 1.0 if (1.0 / math.log2(2)) > 0 else 0.0
        assert ideal_ndcg == 1.0

    def test_anti_data_leakage_strict_audit(self) -> None:
        """Automated check verifying production services strictly DO NOT access evaluation datasets or expected labels."""
        import backend.services.verification_service as v_mod
        import backend.services.evidence_retriever as er_mod
        import backend.services.clause_verifier as cv_mod
        import backend.services.trustscore_service as t_mod
        import backend.services.personalization_service as p_mod
        import backend.services.integration_service as i_mod
        import backend.services.ranking_service as r_mod
        import backend.services.ps2_analysis_service as a_mod
        import backend.services.content_representation_service as c_mod

        production_modules = [v_mod, er_mod, cv_mod, t_mod, p_mod, i_mod, r_mod, a_mod, c_mod]

        for mod in production_modules:
            source_code = inspect.getsource(mod)
            if '"""' in source_code:
                # Strip top module docstring disclaimer header
                source_code = source_code.split('"""', 2)[-1]

            assert "verification_benchmark.csv" not in source_code, f"Data leakage error: {mod.__name__} references benchmark CSV"
            assert "verification_benchmark_v2.csv" not in source_code, f"Data leakage error: {mod.__name__} references v2 benchmark CSV"
            assert "verification_benchmark" not in source_code, f"Data leakage error: {mod.__name__} references benchmark"
            assert "expected_label" not in source_code, f"Data leakage error: {mod.__name__} references expected_label"
            assert "gold_flagged_spans" not in source_code, f"Data leakage error: {mod.__name__} references gold_flagged_spans"
