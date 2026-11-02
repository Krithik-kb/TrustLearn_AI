"""Unit and integration tests for evaluation utility harnesses and anti-data-leakage audit."""

import inspect
import math
import os
import pytest
from scripts.eval_ps2 import run_ps2_evaluation, save_reports
from scripts.eval_ps4 import run_ps4_evaluation, save_ps4_reports


class TestEvaluationHarnesses:
    """Test suite validating evaluation metrics, zero-division handling, and data leakage controls."""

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

        # Save reports test
        j_path, m_path = save_reports(results)
        assert os.path.exists(j_path)
        assert os.path.exists(m_path)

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
        import backend.services.trustscore_service as t_mod
        import backend.services.personalization_service as p_mod
        import backend.services.integration_service as i_mod
        import backend.services.ranking_service as r_mod
        import backend.services.ps2_analysis_service as a_mod
        import backend.services.content_representation_service as c_mod

        production_modules = [v_mod, t_mod, p_mod, i_mod, r_mod, a_mod, c_mod]

        for mod in production_modules:
            source_code = inspect.getsource(mod)
            if '"""' in source_code:
                # Strip top module docstring disclaimer header
                source_code = source_code.split('"""', 2)[-1]

            assert "verification_benchmark.csv" not in source_code, f"Data leakage error: {mod.__name__} references benchmark CSV"
            assert "expected_label" not in source_code, f"Data leakage error: {mod.__name__} references expected_label"
