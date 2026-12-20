"""Explainable Personalization Engine Service (PS-4).

Transforms student performance and preference data into personalized, 
explainable learning content recommendations using deterministic scoring.
"""

from typing import Dict, List, Set, Tuple, Optional
import re
from backend.schemas.personalization import (
    PersonalizationResponse,
    RecommendationItem,
    RecommendationFactors,
    StudentProfileSummary
)
from backend.services.content_representation_service import ContentRepresentationService
from backend.db.repositories import (
    get_content_by_id_db,
    get_student_by_id_db,
    get_student_performance_db,
    list_content,
    list_topics_db,
)
from backend.db.seed import ensure_database_seeded


# Central Configuration for Personalization Scoring Factor Weights
PERSONALIZATION_WEIGHTS: Dict[str, float] = {
    "topic_relevance": 0.35,
    "difficulty_fit": 0.25,
    "prerequisite_relevance": 0.15,
    "time_fit": 0.15,
    "preference_match": 0.10,
}


class StudentNotFoundError(Exception):
    """Raised when a requested student_id is not found in the dataset."""
    pass


class ContentNotFoundError(Exception):
    """Raised when a requested content_id is not found in the dataset."""
    pass


class InvalidTopKError(Exception):
    """Raised when top_k parameter is invalid."""
    pass


class PersonalizationService:
    """Service class executing the PS-4 Personalization Engine pipeline."""

    def __init__(self, representation_service: Optional[ContentRepresentationService] = None) -> None:
        self.weights = PERSONALIZATION_WEIGHTS
        self.rep_service = representation_service or ContentRepresentationService()

    @staticmethod
    def _safe_positive_int(raw_value: object, default: int, minimum: int = 1) -> int:
        """Safely parse optional numeric values (handles None, '', malformed strings)."""
        if raw_value is None:
            return default
        if isinstance(raw_value, bool):
            return default
        if isinstance(raw_value, (int, float)):
            val = int(raw_value)
            return val if val >= minimum else default
        text = str(raw_value).strip()
        if not text:
            return default
        try:
            val = int(float(text))
            return val if val >= minimum else default
        except (ValueError, TypeError):
            return default

    @staticmethod
    def _safe_text_token(raw_value: object, default: str = "") -> str:
        """Safely normalize optional string metadata without crashing on None."""
        if raw_value is None:
            return default
        text = str(raw_value).strip().lower()
        return text if text else default

    def evaluate_content_by_id(
        self, student_id: str, content_id: str, context_topic: Optional[str] = None
    ) -> RecommendationItem:
        """Evaluates PS-4 Personalization Score and factor breakdown for a single candidate content item."""
        ensure_database_seeded()
        student = get_student_by_id_db(student_id)
        if not student:
            raise StudentNotFoundError(f"Student with ID '{student_id}' not found.")

        topics = {t["topic_id"]: t for t in list_topics_db()}
        performance_records = get_student_performance_db(student_id)
        content = get_content_by_id_db(content_id)
        if not content:
            raise ContentNotFoundError(f"Learning content with ID '{content_id}' not found.")

        perf_map: Dict[str, Dict[str, str]] = {p["topic_id"]: p for p in performance_records}
        
        primary_weaknesses: List[str] = []
        developing_topics: List[str] = []
        mastered_topics: List[str] = []

        for t_id, perf in perf_map.items():
            level = perf.get("mastery_level")
            if level == "weakness":
                primary_weaknesses.append(t_id)
            elif level == "developing":
                developing_topics.append(t_id)
            elif level == "mastery":
                mastered_topics.append(t_id)

        unresolved_prerequisites: Set[str] = set()
        for weak_tid in primary_weaknesses:
            topic_info = topics.get(weak_tid)
            if topic_info and topic_info.get("prerequisite_topic_ids"):
                prereqs = [p.strip() for p in re.split(r"[|,]", topic_info["prerequisite_topic_ids"]) if p.strip()]
                for prereq_id in prereqs:
                    prereq_perf = perf_map.get(prereq_id)
                    if not prereq_perf or prereq_perf.get("mastery_level") in {"weakness", "developing"}:
                        unresolved_prerequisites.add(prereq_id)

        student_time = self._safe_positive_int(student.get("time_available_minutes"), default=60)
        student_pref = self._safe_text_token(student.get("learning_preference"), default="")
        student_exp = self._safe_text_token(student.get("programming_experience"), default="intermediate")
        if student_exp not in {"beginner", "intermediate", "advanced"}:
            student_exp = "intermediate"

        c_id = content["content_id"]
        t_id = content["topic_id"]
        topic_info = topics.get(t_id, {})
        t_name = str(topic_info.get("topic_name") or "General Topic")
        content_diff = self._safe_text_token(content.get("difficulty"), default="beginner")
        content_type = self._safe_text_token(content.get("content_type"), default="article")
        est_minutes = self._safe_positive_int(content.get("estimated_minutes"), default=30)

        topic_rel_score, topic_reason_part = self._score_topic_relevance(
            t_id, primary_weaknesses, developing_topics, mastered_topics, unresolved_prerequisites, perf_map
        )
        
        diff_score, diff_reason_part = self._score_difficulty_fit(
            content_diff, t_id, perf_map, student_exp
        )

        prereq_score, prereq_reason_part = self._score_prerequisite_relevance(
            t_id, topics, perf_map, unresolved_prerequisites
        )

        time_score, time_reason_part = self._score_time_fit(
            est_minutes, student_time
        )

        pref_score, pref_reason_part = self._score_preference_match(
            content_type, student_pref
        )

        # Content Representation TF-IDF Cosine Similarity
        if context_topic and context_topic.strip():
            ctx_key = context_topic.strip()
            if ctx_key in topics:
                query_text = f"{topics[ctx_key].get('topic_name', '')} {topics[ctx_key].get('description', '')}"
            else:
                query_text = ctx_key
            if ctx_key == t_id or ctx_key.lower() == t_name.lower():
                topic_rel_score = min(1.0, topic_rel_score + 0.25)
        else:
            query_text = f"{t_name} {topic_info.get('description', '')}"

        semantic_sim = self.rep_service.similarity(query_text, c_id)

        factors = RecommendationFactors(
            topic_relevance=round(topic_rel_score, 4),
            difficulty_fit=round(diff_score, 4),
            prerequisite_relevance=round(prereq_score, 4),
            time_fit=round(time_score, 4),
            preference_match=round(pref_score, 4),
            semantic_similarity=round(semantic_sim, 4)
        )

        comp_score = (
            factors.topic_relevance * self.weights["topic_relevance"] +
            factors.difficulty_fit * self.weights["difficulty_fit"] +
            factors.prerequisite_relevance * self.weights["prerequisite_relevance"] +
            factors.time_fit * self.weights["time_fit"] +
            factors.preference_match * self.weights["preference_match"]
        )
        comp_score = round(comp_score, 4)

        explanation = self._generate_explanation(
            t_name=t_name,
            c_type=content_type,
            diff=content_diff,
            est_mins=est_minutes,
            student_time=student_time,
            factors=factors,
            topic_reason=topic_reason_part,
            diff_reason=diff_reason_part,
            prereq_reason=prereq_reason_part
        )

        return RecommendationItem(
            content_id=c_id,
            title=content["title"],
            topic_id=t_id,
            topic_name=t_name,
            content_type=content_type,
            difficulty=content_diff,
            estimated_minutes=est_minutes,
            personalization_score=comp_score,
            reason=explanation,
            factors=factors
        )


    def get_recommendations(
        self, student_id: str, top_k: Optional[int] = 5, context_topic: Optional[str] = None
    ) -> PersonalizationResponse:
        """Main pipeline method returning top_k (or all when top_k is None) recommendations for student_id."""
        if top_k is not None and top_k < 1:
            raise InvalidTopKError("top_k must be a positive integer greater than or equal to 1.")
        if not student_id or not str(student_id).strip():
            raise StudentNotFoundError("student_id must be a non-empty string.")

        ensure_database_seeded()
        student = get_student_by_id_db(student_id)
        if not student:
            raise StudentNotFoundError(f"Student with ID '{student_id}' not found.")

        topics = {t["topic_id"]: t for t in list_topics_db()}
        performance_records = get_student_performance_db(student_id)
        _, candidate_contents = list_content(limit=None, offset=0)

        # Step 1: Topic Performance & Weakness Analysis
        perf_map: Dict[str, Dict[str, str]] = {p["topic_id"]: p for p in performance_records}
        
        primary_weaknesses: List[str] = []
        developing_topics: List[str] = []
        mastered_topics: List[str] = []

        for t_id, perf in perf_map.items():
            level = perf.get("mastery_level")
            if level == "weakness":
                primary_weaknesses.append(t_id)
            elif level == "developing":
                developing_topics.append(t_id)
            elif level == "mastery":
                mastered_topics.append(t_id)

        profile_summary = StudentProfileSummary(
            primary_weaknesses=sorted(primary_weaknesses),
            developing_topics=sorted(developing_topics),
            mastered_topics=sorted(mastered_topics)
        )

        # Step 2: Prerequisite Analysis
        unresolved_prerequisites: Set[str] = set()
        for weak_tid in primary_weaknesses:
            topic_info = topics.get(weak_tid)
            if topic_info and topic_info.get("prerequisite_topic_ids"):
                prereqs = [p.strip() for p in re.split(r"[|,]", topic_info["prerequisite_topic_ids"]) if p.strip()]
                for prereq_id in prereqs:
                    prereq_perf = perf_map.get(prereq_id)
                    # If prerequisite is unassessed or weak, mark it as unresolved
                    if not prereq_perf or prereq_perf.get("mastery_level") in {"weakness", "developing"}:
                        unresolved_prerequisites.add(prereq_id)

        # Step 3: Candidate Content Scoring
        recommendations: List[RecommendationItem] = []
        seen_content_ids: Set[str] = set()
        valid_candidates: List[Dict[str, str]] = []
        for content in candidate_contents:
            c_id = str(content.get("content_id") or "").strip()
            t_id = str(content.get("topic_id") or "").strip()
            if not c_id or not t_id or t_id not in topics or c_id in seen_content_ids:
                continue
            seen_content_ids.add(c_id)
            valid_candidates.append(content)
        candidate_contents = valid_candidates
        student_time = self._safe_positive_int(student.get("time_available_minutes"), default=60)
        student_pref = self._safe_text_token(student.get("learning_preference"), default="")
        student_exp = self._safe_text_token(student.get("programming_experience"), default="intermediate")
        if student_exp not in {"beginner", "intermediate", "advanced"}:
            student_exp = "intermediate"

        for content in candidate_contents:
            c_id = content["content_id"]
            t_id = content["topic_id"]
            topic_info = topics.get(t_id, {})
            t_name = str(topic_info.get("topic_name") or "General Topic")
            content_diff = self._safe_text_token(content.get("difficulty"), default="beginner")
            content_type = self._safe_text_token(content.get("content_type"), default="article")
            est_minutes = self._safe_positive_int(content.get("estimated_minutes"), default=30)

            # Calculate individual factor scores (0.0 to 1.0)
            topic_rel_score, topic_reason_part = self._score_topic_relevance(
                t_id, primary_weaknesses, developing_topics, mastered_topics, unresolved_prerequisites, perf_map
            )
            
            diff_score, diff_reason_part = self._score_difficulty_fit(
                content_diff, t_id, perf_map, student_exp
            )

            prereq_score, prereq_reason_part = self._score_prerequisite_relevance(
                t_id, topics, perf_map, unresolved_prerequisites
            )

            time_score, time_reason_part = self._score_time_fit(
                est_minutes, student_time
            )

            pref_score, pref_reason_part = self._score_preference_match(
                content_type, student_pref
            )

            # Content Representation TF-IDF Cosine Similarity
            if context_topic and context_topic.strip():
                ctx_key = context_topic.strip()
                if ctx_key in topics:
                    query_text = f"{topics[ctx_key].get('topic_name', '')} {topics[ctx_key].get('description', '')}"
                else:
                    query_text = ctx_key
                if ctx_key == t_id or ctx_key.lower() == t_name.lower():
                    topic_rel_score = min(1.0, topic_rel_score + 0.25)
            else:
                query_text = f"{t_name} {topic_info.get('description', '')}"

            semantic_sim = self.rep_service.similarity(query_text, c_id)

            factors = RecommendationFactors(
                topic_relevance=round(topic_rel_score, 4),
                difficulty_fit=round(diff_score, 4),
                prerequisite_relevance=round(prereq_score, 4),
                time_fit=round(time_score, 4),
                preference_match=round(pref_score, 4),
                semantic_similarity=round(semantic_sim, 4)
            )

            # Composite Personalization Score
            comp_score = (
                factors.topic_relevance * self.weights["topic_relevance"] +
                factors.difficulty_fit * self.weights["difficulty_fit"] +
                factors.prerequisite_relevance * self.weights["prerequisite_relevance"] +
                factors.time_fit * self.weights["time_fit"] +
                factors.preference_match * self.weights["preference_match"]
            )
            comp_score = round(comp_score, 4)

            # Generate Human-readable Explanation
            explanation = self._generate_explanation(
                t_name=t_name,
                c_type=content_type,
                diff=content_diff,
                est_mins=est_minutes,
                student_time=student_time,
                factors=factors,
                topic_reason=topic_reason_part,
                diff_reason=diff_reason_part,
                prereq_reason=prereq_reason_part
            )

            recommendations.append(
                RecommendationItem(
                    content_id=c_id,
                    title=content["title"],
                    topic_id=t_id,
                    topic_name=t_name,
                    content_type=content_type,
                    difficulty=content_diff,
                    estimated_minutes=est_minutes,
                    personalization_score=comp_score,
                    reason=explanation,
                    factors=factors
                )
            )


        # Step 4: Deterministic Ranking (Highest score first, tie-break by content_id ascending)
        recommendations.sort(key=lambda r: (-r.personalization_score, r.content_id))

        top_recommendations = recommendations[:top_k] if top_k is not None else recommendations

        return PersonalizationResponse(
            student_id=student["student_id"],
            student_name=student["name"],
            profile_summary=profile_summary,
            total_candidates_evaluated=len(candidate_contents),
            recommendations=top_recommendations
        )

    # ---------------------------------------------------------
    # Helper Scoring Methods
    # ---------------------------------------------------------
    def _score_topic_relevance(
        self,
        t_id: str,
        weaknesses: List[str],
        developing: List[str],
        mastered: List[str],
        unresolved_prereqs: Set[str],
        perf_map: Dict[str, Dict[str, str]]
    ) -> Tuple[float, str]:
        if t_id in unresolved_prereqs:
            return 0.95, "is an essential prerequisite for your target weak topics"
        elif t_id in weaknesses:
            score_val = perf_map[t_id].get("assessment_score", "50")
            return 1.0, f"targets an identified primary weakness (assessment score: {score_val}%)"
        elif t_id in developing:
            score_val = perf_map[t_id].get("assessment_score", "70")
            return 0.75, f"targets a developing topic (assessment score: {score_val}%)"
        elif t_id in mastered:
            return 0.2, "is an already mastered topic (recommended for advanced maintenance)"
        else:
            # Unassessed topic
            return 0.5, "covers an unassessed foundational topic"

    def _score_difficulty_fit(
        self, content_diff: str, t_id: str, perf_map: Dict[str, Dict[str, str]], student_exp: str
    ) -> Tuple[float, str]:
        perf = perf_map.get(t_id)
        mastery = perf.get("mastery_level") if perf else None

        if mastery == "weakness":
            if content_diff == "beginner":
                return 1.0, "beginner difficulty matches your weakness recovery level"
            elif content_diff == "intermediate":
                return 0.6, "intermediate difficulty provides moderate challenge"
            else:
                return 0.2, "advanced difficulty may be too challenging for a weak topic"
        elif mastery == "developing":
            if content_diff == "intermediate":
                return 1.0, "intermediate difficulty matches your developing level"
            elif content_diff == "beginner":
                return 0.7, "beginner difficulty provides foundational review"
            else:
                return 0.5, "advanced difficulty offers extension challenge"
        elif mastery == "mastery":
            if content_diff == "advanced":
                return 1.0, "advanced difficulty challenges your mastered skill level"
            elif content_diff == "intermediate":
                return 0.6, "intermediate difficulty offers solid reinforcement"
            else:
                return 0.3, "beginner difficulty is below your mastery level"
        else:
            # Fallback to student general programming experience
            if content_diff == student_exp:
                return 1.0, f"{content_diff} difficulty matches your overall {student_exp} experience"
            elif (content_diff == "beginner" and student_exp == "intermediate") or \
                 (content_diff == "intermediate" and student_exp == "advanced"):
                return 0.7, f"{content_diff} difficulty is suitable for review"
            else:
                return 0.4, f"{content_diff} difficulty differs from your {student_exp} background"

    def _score_prerequisite_relevance(
        self, t_id: str, topics: Dict[str, Dict[str, str]], perf_map: Dict[str, Dict[str, str]], unresolved_prereqs: Set[str]
    ) -> Tuple[float, str]:
        if t_id in unresolved_prereqs:
            return 1.0, "builds foundational prerequisite knowledge required before advancing"

        topic_info = topics.get(t_id, {})
        prereq_ids = [p.strip() for p in re.split(r"[|,]", topic_info.get("prerequisite_topic_ids", "")) if p.strip()]

        if not prereq_ids:
            return 0.9, "has no prerequisites and is immediately accessible"

        # Check if all prerequisites are mastered/developing vs weak
        weak_prereqs = [pid for pid in prereq_ids if perf_map.get(pid, {}).get("mastery_level") == "weakness"]
        if weak_prereqs:
            return 0.3, f"has unfulfilled weak prerequisites ({', '.join(weak_prereqs)})"

        return 0.9, "has all prerequisite topics satisfied"

    def _score_time_fit(self, est_mins: int, avail_mins: int) -> Tuple[float, str]:
        if est_mins <= avail_mins:
            return 1.0, f"estimated duration ({est_mins} mins) fits well within your available {avail_mins} minutes"
        else:
            over = est_mins - avail_mins
            score = max(0.0, round(1.0 - (over / avail_mins), 2))
            return score, f"estimated duration ({est_mins} mins) exceeds your available {avail_mins} mins by {over} mins"

    def _score_preference_match(self, c_type: str, pref: str) -> Tuple[float, str]:
        # Mapping preference to content_type
        pref_mapping = {
            "video": ["video"],
            "textual": ["article", "tutorial"],
            "interactive": ["tutorial", "practice", "quiz"],
            "visual": ["video", "tutorial"],
            "practice-oriented": ["practice", "quiz"]
        }

        matching_types = pref_mapping.get(pref, [])
        if c_type in matching_types:
            return 1.0, f"format ({c_type}) matches your preferred {pref} learning style"
        else:
            return 0.5, f"format ({c_type}) differs slightly from your preferred {pref} learning style"

    def _generate_explanation(
        self,
        t_name: str,
        c_type: str,
        diff: str,
        est_mins: int,
        student_time: int,
        factors: RecommendationFactors,
        topic_reason: str,
        diff_reason: str,
        prereq_reason: str
    ) -> str:
        """Constructs a deterministic, human-readable rationale sentence."""
        reasons = [
            f"Recommended because this {c_type} on {t_name} {topic_reason}.",
            f"The {diff_reason}.",
            f"Additionally, the {est_mins}-minute length fits your {student_time}-minute available session." if factors.time_fit == 1.0 else f"It has an estimated completion time of {est_mins} minutes."
        ]
        return " ".join(reasons)
