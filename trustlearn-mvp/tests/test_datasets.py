"""Automated dataset validation suite for TrustLearn MVP Milestone 2."""

import csv
import os
import re
from datetime import date
from typing import Dict, List, Set
import pytest

DATASETS_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")


def load_csv(filename: str) -> List[Dict[str, str]]:
    filepath = os.path.join(DATASETS_DIR, filename)
    assert os.path.exists(filepath), f"Dataset file {filename} does not exist."
    with open(filepath, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


class TestDatasetFilesExist:
    """Verify all 6 CSV dataset files exist in datasets/."""
    
    @pytest.mark.parametrize("filename", [
        "topics.csv",
        "students.csv",
        "student_topic_performance.csv",
        "learning_content.csv",
        "evidence.csv",
        "verification_benchmark.csv"
    ])
    def test_file_exists(self, filename: str) -> None:
        filepath = os.path.join(DATASETS_DIR, filename)
        assert os.path.exists(filepath), f"Missing dataset file: {filename}"


class TestTopicsDataset:
    """Validations for topics.csv."""
    
    rows: List[Dict[str, str]]
    topic_ids: Set[str]

    def setup_method(self) -> None:
        self.rows = load_csv("topics.csv")
        self.topic_ids = {r["topic_id"] for r in self.rows}

    def test_required_columns(self) -> None:
        required = {"topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"}
        assert required.issubset(set(self.rows[0].keys()))

    def test_unique_ids(self) -> None:
        ids = [r["topic_id"] for r in self.rows]
        assert len(ids) == len(set(ids)), "Duplicate topic_id found in topics.csv"

    def test_valid_difficulty(self) -> None:
        allowed = {"easy", "medium", "hard"}
        for r in self.rows:
            assert r["difficulty"] in allowed, f"Invalid topic difficulty {r['difficulty']} in topic {r['topic_id']}"

    def test_prerequisites_valid_and_dag(self) -> None:
        # Build adjacency graph
        adj: Dict[str, List[str]] = {}
        for r in self.rows:
            t_id = r["topic_id"]
            prereqs = [p.strip() for p in r["prerequisite_topic_ids"].split("|") if p.strip()]
            for p in prereqs:
                assert p in self.topic_ids, f"Invalid prerequisite topic_id '{p}' referenced by '{t_id}'"
                assert p != t_id, f"Self-referencing prerequisite found in topic '{t_id}'"
            adj[t_id] = prereqs

        # Check for cycles using DFS
        visited: Dict[str, int] = {}  # 0: unvisited, 1: visiting, 2: visited
        for t_id in self.topic_ids:
            visited[t_id] = 0

        def dfs(node: str) -> bool:
            visited[node] = 1
            for neighbor in adj[node]:
                if visited[neighbor] == 1:
                    return False  # Cycle detected
                if visited[neighbor] == 0:
                    if not dfs(neighbor):
                        return False
            visited[node] = 2
            return True

        for t_id in self.topic_ids:
            if visited[t_id] == 0:
                assert dfs(t_id), f"Circular prerequisite dependency detected involving topic {t_id}"


class TestStudentsDataset:
    """Validations for students.csv."""

    rows: List[Dict[str, str]]

    def setup_method(self) -> None:
        self.rows = load_csv("students.csv")

    def test_required_columns(self) -> None:
        required = {"student_id", "name", "course", "semester", "overall_score",
                    "learning_preference", "time_available_minutes", "programming_experience", "synthetic"}
        assert required.issubset(set(self.rows[0].keys()))

    def test_unique_student_ids(self) -> None:
        ids = [r["student_id"] for r in self.rows]
        assert len(ids) == len(set(ids)), "Duplicate student_id found in students.csv"

    def test_score_range(self) -> None:
        for r in self.rows:
            score = float(r["overall_score"])
            assert 0.0 <= score <= 100.0, f"Overall score {score} out of range for student {r['student_id']}"

    def test_time_available(self) -> None:
        for r in self.rows:
            time_mins = int(r["time_available_minutes"])
            assert time_mins > 0, f"Invalid time available {time_mins} for student {r['student_id']}"

    def test_synthetic_flag(self) -> None:
        for r in self.rows:
            assert r["synthetic"] in {"true", "false"}, f"Invalid synthetic flag in student {r['student_id']}"


class TestStudentTopicPerformanceDataset:
    """Validations for student_topic_performance.csv."""

    rows: List[Dict[str, str]]
    student_ids: Set[str]
    topic_ids: Set[str]

    def setup_method(self) -> None:
        self.rows = load_csv("student_topic_performance.csv")
        self.student_ids = {r["student_id"] for r in load_csv("students.csv")}
        self.topic_ids = {r["topic_id"] for r in load_csv("topics.csv")}

    def test_foreign_keys(self) -> None:
        for r in self.rows:
            assert r["student_id"] in self.student_ids, f"Unknown student_id '{r['student_id']}' in performance record"
            assert r["topic_id"] in self.topic_ids, f"Unknown topic_id '{r['topic_id']}' in performance record"

    def test_score_and_mastery_alignment(self) -> None:
        allowed_mastery = {"weakness", "developing", "mastery"}
        for r in self.rows:
            score = float(r["assessment_score"])
            mastery = r["mastery_level"]
            assert 0.0 <= score <= 100.0, f"Assessment score {score} out of range"
            assert mastery in allowed_mastery, f"Invalid mastery_level '{mastery}'"
            
            if score < 60.0:
                assert mastery == "weakness", f"Score {score} should map to weakness, got {mastery}"
            elif score < 80.0:
                assert mastery == "developing", f"Score {score} should map to developing, got {mastery}"
            else:
                assert mastery == "mastery", f"Score {score} should map to mastery, got {mastery}"

    def test_questions_attempted_and_correct(self) -> None:
        for r in self.rows:
            attempted = int(r["questions_attempted"])
            correct = int(r["questions_correct"])
            assert attempted > 0, "questions_attempted must be > 0"
            assert 0 <= correct <= attempted, f"questions_correct ({correct}) cannot exceed attempted ({attempted})"


class TestLearningContentDataset:
    """Validations for learning_content.csv."""

    rows: List[Dict[str, str]]
    topic_ids: Set[str]

    def setup_method(self) -> None:
        self.rows = load_csv("learning_content.csv")
        self.topic_ids = {r["topic_id"] for r in load_csv("topics.csv")}

    def test_unique_content_ids(self) -> None:
        ids = [r["content_id"] for r in self.rows]
        assert len(ids) == len(set(ids)), "Duplicate content_id found in learning_content.csv"

    def test_foreign_key_topic_id(self) -> None:
        for r in self.rows:
            assert r["topic_id"] in self.topic_ids, f"Unknown topic_id '{r['topic_id']}' in content {r['content_id']}"

    def test_allowed_content_types_and_difficulties(self) -> None:
        allowed_types = {"article", "video", "tutorial", "practice", "quiz"}
        allowed_diffs = {"beginner", "intermediate", "advanced"}
        for r in self.rows:
            assert r["content_type"] in allowed_types, f"Invalid content_type '{r['content_type']}' in {r['content_id']}"
            assert r["difficulty"] in allowed_diffs, f"Invalid difficulty '{r['difficulty']}' in {r['content_id']}"

    def test_anti_hallucination_urls(self) -> None:
        url_pattern = re.compile(r"^https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/.*)?$")
        for r in self.rows:
            is_synthetic = r["synthetic"] == "true"
            url = r["source_url"].strip()
            if is_synthetic:
                assert url == "", f"Synthetic content {r['content_id']} must have empty source_url, got '{url}'"
            else:
                assert url != "", f"Non-synthetic content {r['content_id']} missing source_url"
                assert url_pattern.match(url), f"Non-synthetic content {r['content_id']} has invalid URL format: '{url}'"


class TestEvidenceDataset:
    """Validations for evidence.csv."""

    rows: List[Dict[str, str]]
    topic_ids: Set[str]

    def setup_method(self) -> None:
        self.rows = load_csv("evidence.csv")
        self.topic_ids = {r["topic_id"] for r in load_csv("topics.csv")}

    def test_unique_evidence_ids(self) -> None:
        ids = [r["evidence_id"] for r in self.rows]
        assert len(ids) == len(set(ids)), "Duplicate evidence_id found in evidence.csv"

    def test_foreign_key_topic_id(self) -> None:
        for r in self.rows:
            assert r["topic_id"] in self.topic_ids, f"Unknown topic_id '{r['topic_id']}' in evidence {r['evidence_id']}"

    def test_allowed_authorities(self) -> None:
        allowed_auth = {"high", "medium", "low"}
        for r in self.rows:
            assert r["source_authority"] in allowed_auth, f"Invalid source_authority '{r['source_authority']}'"

    def test_anti_hallucination_evidence_urls(self) -> None:
        url_pattern = re.compile(r"^https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/.*)?$")
        for r in self.rows:
            is_synthetic = r["synthetic"] == "true"
            url = r["source_url"].strip()
            if is_synthetic:
                assert url == "", f"Synthetic evidence {r['evidence_id']} must have empty source_url"
            else:
                assert url != "", f"Non-synthetic evidence {r['evidence_id']} missing source_url"
                assert url_pattern.match(url), f"Non-synthetic evidence {r['evidence_id']} has invalid URL: '{url}'"

    def test_required_provenance_fields(self) -> None:
        required = {
            "evidence_id",
            "topic_id",
            "claim",
            "evidence_text",
            "source_name",
            "source_url",
            "source_type",
            "source_authority",
            "retrieved_or_accessed_date",
            "synthetic",
        }
        assert required.issubset(set(self.rows[0].keys()))

        for r in self.rows:
            assert r["claim"].strip(), f"Evidence {r['evidence_id']} is missing claim text"
            assert r["evidence_text"].strip(), f"Evidence {r['evidence_id']} is missing evidence text"
            assert r["source_name"].strip(), f"Evidence {r['evidence_id']} is missing source_name"
            assert r["source_type"].strip(), f"Evidence {r['evidence_id']} is missing source_type"
            assert r["synthetic"] in {"true", "false"}, (
                f"Evidence {r['evidence_id']} has invalid synthetic flag"
            )

            is_synthetic = r["synthetic"] == "true"
            accessed = r["retrieved_or_accessed_date"].strip()
            if is_synthetic:
                assert not accessed, (
                    f"Synthetic evidence {r['evidence_id']} must not claim an access date"
                )
            else:
                assert accessed, (
                    f"Non-synthetic evidence {r['evidence_id']} is missing retrieved_or_accessed_date"
                )
                date.fromisoformat(accessed)

    def test_no_duplicate_claims_or_evidence_text(self) -> None:
        claims = [r["claim"].strip().lower() for r in self.rows]
        evidence_text = [r["evidence_text"].strip().lower() for r in self.rows]
        assert len(claims) == len(set(claims)), "Duplicate evidence claim text found"
        assert len(evidence_text) == len(set(evidence_text)), "Duplicate evidence text found"

    def test_external_source_metadata_is_consistent(self) -> None:
        for r in self.rows:
            if r["synthetic"] == "true":
                assert r["source_url"].strip() == ""
                assert r["retrieved_or_accessed_date"].strip() == ""
                continue
            assert r["source_name"].strip()
            assert r["source_url"].strip().startswith(("http://", "https://"))
            assert r["source_authority"] in {"high", "medium", "low"}


class TestVerificationBenchmarkDataset:
    """Validations for verification_benchmark.csv."""

    rows: List[Dict[str, str]]
    topic_ids: Set[str]
    evidence_ids: Set[str]

    def setup_method(self) -> None:
        self.rows = load_csv("verification_benchmark.csv")
        self.topic_ids = {r["topic_id"] for r in load_csv("topics.csv")}
        self.evidence_ids = {r["evidence_id"] for r in load_csv("evidence.csv")}

    def test_unique_benchmark_ids(self) -> None:
        ids = [r["benchmark_id"] for r in self.rows]
        assert len(ids) == len(set(ids)), "Duplicate benchmark_id found in verification_benchmark.csv"

    def test_foreign_keys(self) -> None:
        for r in self.rows:
            assert r["topic_id"] in self.topic_ids, f"Unknown topic_id '{r['topic_id']}' in benchmark {r['benchmark_id']}"
            assert r["evidence_id"] in self.evidence_ids, f"Unknown evidence_id '{r['evidence_id']}' in benchmark {r['benchmark_id']}"

    def test_expected_label_values(self) -> None:
        allowed_labels = {"SUPPORTED", "CONTRADICTED", "PARTIALLY_SUPPORTED", "INSUFFICIENT_EVIDENCE"}
        for r in self.rows:
            label = r["expected_label"]
            assert label in allowed_labels, f"Invalid expected_label '{label}' in benchmark {r['benchmark_id']}"


class TestVerificationBenchmarkV2Dataset:
    """Validations for held-out verification_benchmark_v2.csv and gold span annotations."""

    rows: List[Dict[str, str]]
    topic_ids: Set[str]
    evidence_ids: Set[str]

    def setup_method(self) -> None:
        self.rows = load_csv("verification_benchmark_v2.csv")
        self.topic_ids = {r["topic_id"] for r in load_csv("topics.csv")}
        self.evidence_ids = {r["evidence_id"] for r in load_csv("evidence.csv")}

    def test_required_columns_and_unique_ids(self) -> None:
        required = {
            "benchmark_id", "topic_id", "claim", "expected_label",
            "evidence_id", "category", "difficulty", "gold_flagged_spans", "reason",
        }
        assert len(self.rows) >= 30
        assert required.issubset(set(self.rows[0].keys()))
        ids = [r["benchmark_id"] for r in self.rows]
        assert len(ids) == len(set(ids)), "Duplicate benchmark_id found in verification_benchmark_v2.csv"

    def test_foreign_keys_and_labels(self) -> None:
        allowed_labels = {"SUPPORTED", "CONTRADICTED", "PARTIALLY_SUPPORTED", "INSUFFICIENT_EVIDENCE"}
        for r in self.rows:
            assert r["topic_id"] in self.topic_ids
            assert r["evidence_id"] in self.evidence_ids
            assert r["expected_label"] in allowed_labels

    def test_gold_span_bounds_and_exact_substrings(self) -> None:
        import json
        allowed_labels = {"CONTRADICTED", "PARTIALLY_SUPPORTED", "INSUFFICIENT_EVIDENCE"}
        for r in self.rows:
            claim = r["claim"]
            spans = json.loads(r["gold_flagged_spans"])
            assert isinstance(spans, list)
            if r["expected_label"] == "SUPPORTED":
                assert spans == []
            else:
                assert len(spans) >= 1
            for s in spans:
                start, end, lbl = s["start"], s["end"], s["label"]
                assert lbl in allowed_labels
                assert isinstance(start, int) and isinstance(end, int)
                assert 0 <= start < end <= len(claim)
                sub = claim[start:end]
                assert sub == sub.strip() and len(sub) > 0


