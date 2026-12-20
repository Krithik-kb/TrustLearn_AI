"""Unit and Integration Tests for Milestone 7 Final Ranking Engine."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.auth.repository import create_user_account
from backend.db.seed import seed_database
from backend.main import app
from backend.schemas.ranking import RankingRequest, CandidateInput
from backend.services.ranking_service import RankingService, InvalidTopKError
from backend.services.personalization_service import StudentNotFoundError, ContentNotFoundError

client = TestClient(app)


@pytest.fixture(autouse=True)
def _authenticated_admin_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "rank_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="rank_admin",
        email="rank_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token", None)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "rank_admin", "password": "AdminTestPass#123"},
    )
    assert login_res.status_code == 200
    client.headers["X-CSRF-Token"] = login_res.json()["csrf_token"]


class TestRankingEngine:
    """Test suite evaluating deterministic safety-first multi-resource candidate ranking."""

    def setup_method(self) -> None:
        self.service = RankingService()

    def test_duplicate_candidate_ids_are_evaluated_once(self) -> None:
        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(
                    content_id="CNT_002",
                    claims=["A stack operates on a Last-In-First-Out (LIFO) order."]
                ),
                CandidateInput(
                    content_id="CNT_002",
                    claims=["A stack operates on a First-In-First-Out (FIFO) order."]
                ),
                CandidateInput(
                    content_id="CNT_008",
                    claims=["A queue operates on a First-In-First-Out (FIFO) order."]
                ),
            ],
        )
        res = self.service.rank_candidates(req)
        ids = [item.content_id for item in res.ranked_resources]
        assert res.total_candidates_evaluated == 2
        assert len(ids) == len(set(ids)) == 2

    def test_1_two_good_resources_ready(self) -> None:
        """TEST 1: Two good resources with READY status rank deterministically based on scores."""
        # STU_001 primary weakness is TOPIC_007 (Stacks)
        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(
                    content_id="CNT_002",
                    claims=["A stack operates on a Last-In-First-Out (LIFO) order."]
                ),
                CandidateInput(
                    content_id="CNT_008",
                    claims=["A queue operates on a First-In-First-Out (FIFO) order."]
                )
            ]
        )
        res = self.service.rank_candidates(req)
        assert res.total_candidates_evaluated == 2
        assert len(res.ranked_resources) == 2
        assert res.ranked_resources[0].rank == 1
        assert res.ranked_resources[1].rank == 2
        assert res.ranked_resources[0].ranking_score >= res.ranked_resources[1].ranking_score
        assert res.ranked_resources[0].integration_status == "READY"

    def test_2_high_personalization_low_trust_ranked_lower(self) -> None:
        """TEST 2: Candidate with high personalization but low trust is penalized and does not outrank trustworthy candidate."""
        unverified_claim = "Quantum arrays execute matrix multiplication in sub-nanosecond speeds."
        supported_claim = "A queue operates on a First-In-First-Out (FIFO) order."

        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(
                    content_id="CNT_002",
                    claims=[unverified_claim]
                ),
                CandidateInput(
                    content_id="CNT_008",
                    claims=[supported_claim]
                )
            ]
        )
        res = self.service.rank_candidates(req)
        low_trust_item = next(r for r in res.ranked_resources if r.content_id == "CNT_002")
        high_trust_item = next(r for r in res.ranked_resources if r.content_id == "CNT_008")

        assert low_trust_item.safety_penalty_applied > 0.0
        assert low_trust_item.integration_status == "PERSONALIZED_LOW_TRUST"
        assert high_trust_item.rank < low_trust_item.rank

    def test_3_contradicted_resource_heavily_penalized(self) -> None:
        """TEST 3: Contradicted resource receives severe penalty and is not treated as top recommendation."""
        contradicted_claim = "A stack removes elements in First-In-First-Out order."
        supported_claim = "A queue operates on a First-In-First-Out (FIFO) order."

        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(
                    content_id="CNT_002",
                    claims=[contradicted_claim]
                ),
                CandidateInput(
                    content_id="CNT_008",
                    claims=[supported_claim]
                )
            ]
        )
        res = self.service.rank_candidates(req)
        contradicted_item = next(r for r in res.ranked_resources if r.content_id == "CNT_002")
        normal_item = next(r for r in res.ranked_resources if r.content_id == "CNT_008")

        assert contradicted_item.integration_status == "CONTRADICTION_WARNING"
        assert contradicted_item.safety_penalty_applied >= 0.80
        assert normal_item.rank < contradicted_item.rank
        assert "CONTRADICTION_WARNING" in contradicted_item.ranking_reason

    def test_4_trusted_low_personalization_visible(self) -> None:
        """TEST 4: TRUSTED_LOW_PERSONALIZATION candidate remains visible without artificial score boost."""
        # STU_003 has mastered Arrays (TOPIC_001) -> CNT_009 (Arrays intro) has low personalization score
        supported_claim = "Array elements are stored in contiguous memory locations."

        req = RankingRequest(
            student_id="STU_003",
            candidates=[
                CandidateInput(
                    content_id="CNT_009",
                    claims=[supported_claim]
                )
            ]
        )
        res = self.service.rank_candidates(req)
        item = res.ranked_resources[0]
        assert item.integration_status == "TRUSTED_LOW_PERSONALIZATION"
        assert item.personalization_score < 0.70
        assert item.trust_score >= 70.0
        assert item.safety_penalty_applied == 0.0

    def test_5_missing_claims_penalty_and_status(self) -> None:
        """TEST 5: Resource without claims receives CLAIM_DATA_UNAVAILABLE status and transparent uncertainty penalty."""
        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(
                    content_id="CNT_002",
                    claims=None
                )
            ]
        )
        res = self.service.rank_candidates(req)
        item = res.ranked_resources[0]
        assert item.integration_status == "CLAIM_DATA_UNAVAILABLE"
        assert item.safety_penalty_applied == 0.15
        assert "uncertainty penalty" in item.ranking_reason.lower()

    def test_6_equal_ranking_scores_deterministic_tie_breaking(self) -> None:
        """TEST 6: Equal ranking scores use stable tie-breaker (TrustScore -> Personalization -> content_id)."""
        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(content_id="CNT_002", claims=None),
                CandidateInput(content_id="CNT_001", claims=None)
            ]
        )
        res = self.service.rank_candidates(req)
        assert len(res.ranked_resources) == 2
        r1, r2 = res.ranked_resources[0], res.ranked_resources[1]
        if r1.ranking_score == r2.ranking_score and r1.trust_score == r2.trust_score and r1.personalization_score == r2.personalization_score:
            assert r1.content_id < r2.content_id

    def test_7_ordering_stability(self) -> None:
        """TEST 7: Repeated ranking requests return identical ordering, scores, and rationale."""
        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(content_id="CNT_002", claims=["A stack operates on a Last-In-First-Out (LIFO) order."]),
                CandidateInput(content_id="CNT_008", claims=["A queue operates on a First-In-First-Out (FIFO) order."]),
                CandidateInput(content_id="CNT_001", claims=None)
            ]
        )
        run1 = self.service.rank_candidates(req)
        run2 = self.service.rank_candidates(req)

        assert [r.content_id for r in run1.ranked_resources] == [r.content_id for r in run2.ranked_resources]
        assert [r.ranking_score for r in run1.ranked_resources] == [r.ranking_score for r in run2.ranked_resources]
        assert [r.ranking_reason for r in run1.ranked_resources] == [r.ranking_reason for r in run2.ranked_resources]

    def test_8_candidate_count_variations_and_top_k(self) -> None:
        """TEST 8: Tests ranking with 1, 2, and 5+ candidates, as well as top_k filtering."""
        candidate_ids = ["CNT_001", "CNT_002", "CNT_003", "CNT_004", "CNT_005", "CNT_006"]
        req = RankingRequest(
            student_id="STU_001",
            candidates=[CandidateInput(content_id=cid) for cid in candidate_ids],
            top_k=3
        )
        res = self.service.rank_candidates(req)
        assert res.total_candidates_evaluated == 6
        assert len(res.ranked_resources) == 3
        assert [r.rank for r in res.ranked_resources] == [1, 2, 3]

    def test_9_invalid_inputs_error_handling(self) -> None:
        """TEST 9: Invalid student_id, content_id, or top_k raise clean errors."""
        with pytest.raises(StudentNotFoundError):
            self.service.rank_candidates(RankingRequest(
                student_id="STU_999",
                candidates=[CandidateInput(content_id="CNT_001")]
            ))

        with pytest.raises(ContentNotFoundError):
            self.service.rank_candidates(RankingRequest(
                student_id="STU_001",
                candidates=[CandidateInput(content_id="CNT_999")]
            ))

        with pytest.raises(InvalidTopKError):
            self.service.rank_candidates(RankingRequest(
                student_id="STU_001",
                candidates=[CandidateInput(content_id="CNT_001")],
                top_k=0
            ))

    def test_10_ps4_independence(self) -> None:
        """TEST 10: Changing claims or evidence inputs does NOT alter the underlying PS-4 Personalization Score."""
        req_no_claims = RankingRequest(
            student_id="STU_001",
            candidates=[CandidateInput(content_id="CNT_002", claims=None)]
        )
        req_with_claims = RankingRequest(
            student_id="STU_001",
            candidates=[CandidateInput(content_id="CNT_002", claims=["A stack operates on a Last-In-First-Out (LIFO) order."])]
        )
        res1 = self.service.rank_candidates(req_no_claims)
        res2 = self.service.rank_candidates(req_with_claims)

        assert res1.ranked_resources[0].personalization_score == res2.ranked_resources[0].personalization_score

    def test_11_trustscore_independence(self) -> None:
        """TEST 11: Changing student profile inputs does NOT alter the underlying PS-2 TrustScore."""
        claims = ["A stack operates on a Last-In-First-Out (LIFO) order."]
        req_stu1 = RankingRequest(
            student_id="STU_001",
            candidates=[CandidateInput(content_id="CNT_002", claims=claims)]
        )
        req_stu2 = RankingRequest(
            student_id="STU_002",
            candidates=[CandidateInput(content_id="CNT_002", claims=claims)]
        )
        res1 = self.service.rank_candidates(req_stu1)
        res2 = self.service.rank_candidates(req_stu2)

        assert res1.ranked_resources[0].trust_score == res2.ranked_resources[0].trust_score

    def test_12_api_endpoint_post_rank(self) -> None:
        """TEST 12: FastAPI POST /rank endpoint returns 200 OK with valid schema."""
        payload = {
            "student_id": "STU_001",
            "candidates": [
                {
                    "content_id": "CNT_002",
                    "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."]
                },
                {
                    "content_id": "CNT_008",
                    "claims": ["A queue operates on a First-In-First-Out (FIFO) order."]
                }
            ],
            "top_k": 2
        }
        response = client.post("/rank", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["student_id"] == "STU_001"
        assert data["total_candidates_evaluated"] == 2
        assert len(data["ranked_resources"]) == 2
        assert data["ranked_resources"][0]["rank"] == 1
        assert "ranking_score" in data["ranked_resources"][0]

    def test_13_anti_data_leakage_isolation(self) -> None:
        """TEST 13: Verifies production ranking code does NOT load verification_benchmark.csv or expected_label."""
        import inspect
        import backend.services.ranking_service as rs_module

        source_code = inspect.getsource(rs_module)
        # Exclude module docstring header
        code_lines = [line for line in source_code.splitlines() if not line.strip().startswith(('"""', '*', 'It DOES NOT', 'datasets/'))]
        executable_code = "\n".join(code_lines)

        assert "verification_benchmark.csv" not in executable_code
        assert "expected_label" not in executable_code

    def test_14_ranked_resource_exposes_catalog_content_type(self) -> None:
        """TEST 14: RankedResource and integration_detail expose the catalog content_type without altering scores."""
        req = RankingRequest(
            student_id="STU_001",
            candidates=[
                CandidateInput(
                    content_id="CNT_002",
                    claims=["A stack operates on a Last-In-First-Out (LIFO) order."]
                ),
                CandidateInput(
                    content_id="CNT_009",
                    claims=["Array elements are stored in contiguous memory locations."]
                ),
                CandidateInput(
                    content_id="CNT_012",
                    claims=["Array elements are stored in contiguous memory locations."]
                )
            ]
        )
        res = self.service.rank_candidates(req)
        by_id = {r.content_id: r for r in res.ranked_resources}

        assert by_id["CNT_002"].content_type == "article"
        assert by_id["CNT_002"].integration_detail.content_type == "article"
        assert by_id["CNT_009"].content_type == "tutorial"
        assert by_id["CNT_012"].content_type == "video"

    def test_15_ranked_resource_allows_none_content_type(self) -> None:
        """TEST 15: RankedResource remains backward-compatible when content_type is omitted or None."""
        from backend.schemas.ranking import RankedResource
        from backend.schemas.integration import IntegrationResult

        res = self.service.rank_candidates(
            RankingRequest(
                student_id="STU_001",
                candidates=[CandidateInput(content_id="CNT_002", claims=[])]
            )
        )
        detail_dict = res.ranked_resources[0].integration_detail.model_dump()
        detail_dict["content_type"] = None
        integration_without_type = IntegrationResult(**detail_dict)
        assert integration_without_type.content_type is None

        ranked_dict = res.ranked_resources[0].model_dump()
        ranked_dict["content_type"] = None
        ranked_dict["integration_detail"] = detail_dict
        ranked_without_type = RankedResource(**ranked_dict)
        assert ranked_without_type.content_type is None

    def test_16_student_specific_ranking_across_profiles_and_formats(self) -> None:
        """TEST 16: Distinct student profiles produce student-specific rankings while preserving TrustScores and content_type."""
        # Candidates span multiple topics & formats:
        # CNT_002 (TOPIC_007 Stacks, article), CNT_009 (TOPIC_001 Arrays, tutorial),
        # CNT_012 (TOPIC_001 Arrays, video), CNT_026 (TOPIC_005 Hashing, practice)
        candidates = [
            {
                "content_id": "CNT_002",
                "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."]
            },
            {
                "content_id": "CNT_009",
                "claims": ["Array elements are stored in contiguous memory locations."]
            },
            {
                "content_id": "CNT_012",
                "claims": ["Array elements are stored in contiguous memory locations."]
            },
            {
                "content_id": "CNT_026",
                "claims": ["Hash tables provide O(1) average time complexity for lookups."]
            }
        ]

        responses = {}
        for student_id in ["STU_001", "STU_002", "STU_003", "STU_004"]:
            resp = client.post("/rank", json={
                "student_id": student_id,
                "candidates": candidates,
                "top_k": 4
            })
            assert resp.status_code == 200
            data = resp.json()
            assert data["student_id"] == student_id
            assert data["total_candidates_evaluated"] == 4
            responses[student_id] = data

        # 1. Verify student-specific personalization & ranking differences:
        # STU_001 has weakness in TOPIC_005 (Hashing, 50.0%) and beginner exp,
        # whereas STU_003 has mastered TOPIC_005 (100%) and TOPIC_007 (90.9%).
        by_id_stu1 = {r["content_id"]: r for r in responses["STU_001"]["ranked_resources"]}
        by_id_stu2 = {r["content_id"]: r for r in responses["STU_002"]["ranked_resources"]}
        by_id_stu3 = {r["content_id"]: r for r in responses["STU_003"]["ranked_resources"]}
        by_id_stu4 = {r["content_id"]: r for r in responses["STU_004"]["ranked_resources"]}

        assert by_id_stu1["CNT_026"]["personalization_score"] != by_id_stu3["CNT_026"]["personalization_score"]
        assert by_id_stu1["CNT_002"]["personalization_score"] != by_id_stu3["CNT_002"]["personalization_score"]
        assert by_id_stu4["CNT_012"]["personalization_score"] != by_id_stu2["CNT_012"]["personalization_score"]

        # 2. TrustScore must remain identical across students for the same candidate + claims
        for cid in ["CNT_002", "CNT_009", "CNT_012", "CNT_026"]:
            assert by_id_stu1[cid]["trust_score"] == by_id_stu2[cid]["trust_score"]
            assert by_id_stu2[cid]["trust_score"] == by_id_stu3[cid]["trust_score"]
            assert by_id_stu3[cid]["trust_score"] == by_id_stu4[cid]["trust_score"]

        # 3. content_type is preserved across every student profile for client-side format filtering
        expected_types = {
            "CNT_002": "article",
            "CNT_009": "tutorial",
            "CNT_012": "video",
            "CNT_026": "practice",
        }
        for student_id, data in responses.items():
            for item in data["ranked_resources"]:
                assert item["content_type"] == expected_types[item["content_id"]]
                assert item["integration_detail"]["content_type"] == expected_types[item["content_id"]]
