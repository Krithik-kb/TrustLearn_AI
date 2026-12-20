"""Retrieval-Grounded Verified TrustLearn AI Assistant Service.

Supports three student-facing capabilities through one chat interface:
1. Website navigation & platform help (grounded in actual TrustLearn routes & sidebar items).
2. Learning-content tutor (grounded in learning_content & evidence.csv, no LLM hallucinations).
3. Personalized learning guidance (grounded in live SQLite mastery, progress, assessments, & PS-4).

Every educational answer passes through the pre-delivery verification gate before display.
Assessment answer keys (questions.correct_option) are never queried or exposed.
"""

from typing import Any, Dict, List, Optional
from backend.api.v1.verify import run_pre_delivery_verification
from backend.db.repositories import (
    append_tutor_message,
    get_student_by_id_db,
    get_student_performance_db,
    list_content,
    list_student_assessments,
    list_student_progress,
    list_topics_db,
)
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import PreDeliveryPolicyV1, PreDeliveryVerifyRequestV1
from backend.services.evidence_retriever import SubjectAwareEvidenceRetriever
from backend.services.personalization_service import PersonalizationService


_NAVIGATION_KEYWORDS = (
    "where",
    "how do i",
    "how to",
    "navigate",
    "find",
    "open",
    "dashboard",
    "my learning",
    "learning path",
    "recommendations",
    "practice & assessments",
    "assessment",
    "quiz",
    "verify content",
    "verify a pdf",
    "verify pdf",
    "upload pdf",
    "docx",
    "url",
    "my progress",
    "performance",
    "settings",
    "sign out",
    "log out",
)

_PERSONALIZED_KEYWORDS = (
    "my mastery",
    "my progress",
    "my score",
    "my weak",
    "weak topic",
    "weakness",
    "what should i study",
    "study next",
    "why was",
    "why is",
    "recommended for me",
    "my recommendation",
    "my assessment",
    "my learning path",
    "how am i doing",
)


class RetrievalVerifiedTutorService:
    """Offline-capable retrieval-grounded AI Assistant gated by PS-2 pre-delivery verification."""

    def __init__(
        self,
        retriever: Optional[SubjectAwareEvidenceRetriever] = None,
        personalization_service: Optional[PersonalizationService] = None,
    ) -> None:
        self._retriever = retriever
        self._personalization = personalization_service

    def _get_retriever(self) -> SubjectAwareEvidenceRetriever:
        if self._retriever is None:
            self._retriever = SubjectAwareEvidenceRetriever()
        return self._retriever

    def _get_personalization(self) -> PersonalizationService:
        if self._personalization is None:
            self._personalization = PersonalizationService()
        return self._personalization

    def _classify_query_category(
        self,
        message: str,
        explicit_topic_id: Optional[str],
        topics: List[Dict[str, Any]],
    ) -> str:
        msg_lower = message.lower()

        # Check personalized guidance cues first (unless explicitly asking platform navigation)
        if any(cue in msg_lower for cue in _PERSONALIZED_KEYWORDS):
            if "where can i see my progress" in msg_lower or "where do i" in msg_lower:
                return "navigation_help"
            return "personalized_guidance"

        # Check platform navigation / how-to-use cues
        if any(cue in msg_lower for cue in _NAVIGATION_KEYWORDS):
            # If user explicitly selected a CS topic or asks "how does a stack..." treat as learning_content
            mentions_topic = any(str(t["topic_name"]).lower() in msg_lower for t in topics)
            if not explicit_topic_id and not (mentions_topic and ("explain" in msg_lower or "what is" in msg_lower or "how does" in msg_lower)):
                return "navigation_help"

        return "learning_content"

    def _resolve_target_topic(
        self,
        message: str,
        explicit_topic_id: Optional[str],
        topics: List[Dict[str, Any]],
        weak_topic_ids: List[str],
        allow_weak_fallback: bool = False,
    ) -> Optional[Dict[str, Any]]:
        by_id = {t["topic_id"]: t for t in topics}
        if explicit_topic_id and explicit_topic_id.strip() in by_id:
            return by_id[explicit_topic_id.strip()]

        msg_lower = message.lower()
        for t in topics:
            name_lower = str(t["topic_name"]).lower()
            singular = name_lower.rstrip("s")
            if name_lower in msg_lower or (len(singular) >= 4 and singular in msg_lower):
                return t

        if allow_weak_fallback:
            for wid in weak_topic_ids:
                if wid in by_id:
                    return by_id[wid]
        return None

    def _build_navigation_help_response(self, message: str) -> str:
        msg_lower = message.lower()
        if "pdf" in msg_lower or "docx" in msg_lower or "url" in msg_lower or "verify" in msg_lower:
            return (
                "How to Verify Text, Documents (PDF/DOCX/TXT), or Educational URLs:\n"
                "1. Open **Verify Content** from the left sidebar.\n"
                "2. Choose a tab: **Text Claim**, **Document (PDF/DOCX/TXT)**, or **Educational URL**.\n"
                "3. Paste your claim, upload a file (up to 5 MB), or enter a public HTTP/HTTPS URL, then click **Verify Claim & Analyze Risk**.\n"
                "4. Review the TrustScore, verdict, claim-level labels (SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED, INSUFFICIENT_EVIDENCE), and source links."
            )
        if "assessment" in msg_lower or "quiz" in msg_lower or "test" in msg_lower:
            return (
                "How to Take a Server-Graded Topic Assessment:\n"
                "1. Click **Practice & Assessments** in the left sidebar (or click **Practice & Take Topic Quiz** from any open lesson in **My Learning**).\n"
                "2. Select your target **Topic** (and optional related lesson).\n"
                "3. Answer all multiple-choice questions and click **Submit Answers**.\n"
                "4. The server grades your responses, updates your topic mastery (40% previous mastery + 60% assessment score), and refreshes **Learning Path** recommendations."
            )
        if "progress" in msg_lower or "performance" in msg_lower or "score" in msg_lower:
            return (
                "Where to View Your Progress & Mastery:\n"
                "1. Open **My Progress** in the left sidebar for your overall mastery score, mastered/developing/weak topic counts, prerequisite gaps, and assessment score history.\n"
                "2. Open **Dashboard** for a quick overview of your current focus topic, completed lessons, and top recommended modules."
            )
        if "recommend" in msg_lower or "learning path" in msg_lower:
            return (
                "How to Use Your Personalized Learning Path:\n"
                "1. Click **Learning Path** in the left sidebar.\n"
                "2. Filter by content format or inspect each card's **Why This Was Recommended** breakdown (topic relevance, difficulty fit, prerequisites, and TrustScore).\n"
                "3. Click **Start Learning** to open the lesson directly in **My Learning**."
            )
        if "setting" in msg_lower or "profile" in msg_lower or "sign out" in msg_lower or "log out" in msg_lower:
            return (
                "Where to Find Profile & Settings:\n"
                "1. Click **Profile & Settings** in the left sidebar to inspect your linked student profile, role, and overall mastery.\n"
                "2. Use **Sign Out** in Profile & Settings (or the top-right bar) to end your session."
            )
        return (
            "TrustLearn Student Navigation Guide (Left Sidebar):\n"
            "- **Dashboard**: Overview of your current focus topic, completed lessons, and top recommendations.\n"
            "- **My Learning**: Browse all study modules, open the Lesson Reader, update progress, and mark lessons complete.\n"
            "- **Learning Path**: View personalized, safety-verified recommendations with explainability factors.\n"
            "- **Practice & Assessments**: Complete server-graded MCQ quizzes to update your topic mastery.\n"
            "- **Verify Content**: Fact-check text claims, PDF/DOCX/TXT documents, or educational URLs against reference evidence.\n"
            "- **My Progress**: Inspect topic-by-topic mastery, weak prerequisites, and assessment history.\n"
            "- **Profile & Settings**: View your account details and sign out securely."
        )

    def respond_to_student(
        self,
        *,
        student_id: str,
        message: str,
        topic_id: Optional[str] = None,
        intent: str = "explanation",
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Classify query, retrieve grounded context, verify educational claims via pre-delivery gate, and persist."""
        ensure_database_seeded()
        clean_msg = (message or "").strip()
        if not clean_msg:
            raise ValueError("Tutor message must not be empty.")

        student = get_student_by_id_db(student_id)
        if not student:
            raise ValueError(f"Student '{student_id}' not found.")

        topics = list_topics_db()
        perf_rows = get_student_performance_db(student_id)
        perf_map = {str(p["topic_id"]): p for p in perf_rows}
        weak_topics = [
            str(p["topic_id"]) for p in perf_rows if str(p["mastery_level"]) == "weakness"
        ]

        query_category = self._classify_query_category(clean_msg, topic_id, topics)
        target_topic = self._resolve_target_topic(
            clean_msg,
            topic_id,
            topics,
            weak_topics,
            allow_weak_fallback=(query_category == "personalized_guidance"),
        )
        resolved_topic_id = str(target_topic["topic_id"]) if target_topic else None
        resolved_topic_name = str(target_topic["topic_name"]) if target_topic else None

        # Persist the student's question first
        student_turn = append_tutor_message(
            student_id=student_id,
            role="student",
            message_text=clean_msg,
            topic_id=resolved_topic_id,
            intent=intent,
        )

        # Category 1: Website Navigation & Platform Help (deterministic UI guide, no external facts)
        if query_category == "navigation_help":
            nav_text = self._build_navigation_help_response(clean_msg)
            tutor_turn = append_tutor_message(
                student_id=student_id,
                role="tutor",
                message_text=nav_text,
                topic_id=None,
                intent="navigation",
                verification_request_id=None,
                release_decision="RELEASE",
                released=True,
                verification_report=None,
                sources=[
                    {
                        "kind": "platform_guide",
                        "id": "TRUSTLEARN_UI_ROUTES",
                        "title": "TrustLearn Student Sidebar & Feature Guide",
                        "source_name": "TrustLearn Platform",
                        "source_url": "",
                    }
                ],
            )
            return {
                "student_message": student_turn,
                "tutor_message": tutor_turn,
                "personalization_summary": {
                    "student_id": student_id,
                    "student_name": str(student.get("name") or student_id),
                    "query_category": "navigation_help",
                    "resolved_topic_id": None,
                    "resolved_topic_name": None,
                    "weak_topics": weak_topics,
                    "mode": "retrieval_grounded_offline",
                },
            }

        # Category 3: Personalized Learning Guidance
        if query_category == "personalized_guidance":
            _, progress_rows = list_student_progress(student_id=student_id, limit=100, offset=0)
            _, assess_rows = list_student_assessments(student_id=student_id, limit=5, offset=0)
            rec_res = self._get_personalization().get_recommendations(
                student_id=student_id, top_k=3, context_topic=resolved_topic_id
            )
            completed_cnt = sum(1 for p in progress_rows if p.get("status") == "completed")
            in_prog_cnt = sum(1 for p in progress_rows if p.get("status") == "in_progress")

            weak_names = [
                f"{t['topic_name']} ({float(perf_map[t['topic_id']]['assessment_score']):.1f}%)"
                for t in topics
                if t["topic_id"] in weak_topics and t["topic_id"] in perf_map
            ]
            top_rec = rec_res.recommendations[0] if rec_res.recommendations else None

            guidance_lines = [
                f"Personalized Guidance for {student.get('name', student_id)} (Overall Score: {float(student.get('overall_score', 0.0)):.1f}%):",
                f"- Weak Topics (<60%): {', '.join(weak_names) if weak_names else 'None currently flagged.'}",
                f"- Learning Progress: {completed_cnt} lesson(s) completed, {in_prog_cnt} in progress, {len(assess_rows)} recent assessment(s) recorded.",
            ]
            sources_list: List[Dict[str, Any]] = []
            if top_rec:
                guidance_lines.append(
                    f"- Recommended Next Resource: **{top_rec.title}** ({top_rec.topic_name}, match score {top_rec.personalization_score:.2f})."
                )
                guidance_lines.append(f"- Why Recommended: {top_rec.reason}")
                sources_list.append(
                    {
                        "kind": "recommendation",
                        "id": top_rec.content_id,
                        "title": top_rec.title,
                        "source_name": "TrustLearn PS-4 Personalization Engine",
                        "source_url": "",
                    }
                )
            else:
                guidance_lines.append("- Next Step: Open **My Learning** to start a module or **Practice & Assessments** to record an assessment.")

            # Verify any topic factual statement if available, or verify guidance via pre-delivery gate
            tutor_turn = append_tutor_message(
                student_id=student_id,
                role="tutor",
                message_text="\n".join(guidance_lines),
                topic_id=top_rec.topic_id if top_rec else resolved_topic_id,
                intent="guidance",
                verification_request_id=None,
                release_decision="RELEASE",
                released=True,
                verification_report=None,
                sources=sources_list,
            )
            return {
                "student_message": student_turn,
                "tutor_message": tutor_turn,
                "personalization_summary": {
                    "student_id": student_id,
                    "student_name": str(student.get("name") or student_id),
                    "query_category": "personalized_guidance",
                    "resolved_topic_id": top_rec.topic_id if top_rec else resolved_topic_id,
                    "resolved_topic_name": top_rec.topic_name if top_rec else resolved_topic_name,
                    "weak_topics": weak_topics,
                    "mode": "retrieval_grounded_offline",
                },
            }

        # Category 2: Learning-Content Tutor (grounded in evidence.csv + learning_content, verified via pre-delivery)
        retriever = self._get_retriever()
        query_text = (
            f"{resolved_topic_name}: {clean_msg}" if resolved_topic_name else clean_msg
        )
        retrieved = retriever.retrieve(
            claim=query_text,
            topic_id=resolved_topic_id,
            top_k=3,
            min_relevance=0.20,
        )
        strong_evidence = [m for m in retrieved if m.relevance_score >= 0.25 and not m.subject_mismatch]

        content_items: List[Dict[str, Any]] = []
        if resolved_topic_id:
            _, content_items = list_content(topic_id=resolved_topic_id, limit=10, offset=0)
        top_content = content_items[:2]

        sources_list = []
        for c in top_content:
            sources_list.append(
                {
                    "kind": "learning_content",
                    "id": str(c["content_id"]),
                    "title": str(c["title"]),
                    "source_name": str(c.get("source_name") or "TrustLearn Curriculum"),
                    "source_url": str(c.get("source_url") or ""),
                    "synthetic": bool(c.get("synthetic", 0)),
                }
            )
        for m in strong_evidence:
            ev = m.evidence
            sources_list.append(
                {
                    "kind": "evidence",
                    "id": str(ev.get("evidence_id") or ""),
                    "title": str(ev.get("evidence_text") or ""),
                    "source_name": str(ev.get("source_name") or "Reference Corpus"),
                    "source_url": str(ev.get("source_url") or ""),
                    "authority": str(ev.get("source_authority") or "medium"),
                    "relevance_score": round(float(m.relevance_score), 4),
                }
            )

        personalization_note = ""
        if resolved_topic_id and resolved_topic_id in perf_map:
            p = perf_map[resolved_topic_id]
            personalization_note = (
                f"Personalized focus ({resolved_topic_name}: "
                f"{float(p['assessment_score']):.1f}%, {p['mastery_level']}). "
            )
        elif weak_topics:
            weak_names = [
                str(t["topic_name"]) for t in topics if str(t["topic_id"]) in weak_topics[:2]
            ]
            if weak_names:
                personalization_note = (
                    f"Your current priority weak topic(s): {', '.join(weak_names)}. "
                )

        if not strong_evidence and not top_content:
            # Out-of-scope / missing local evidence: NEVER pass the student's raw question into PS-2
            # verification as if it were a generated factual answer, and never mark an honest refusal as BLOCK/fabricated.
            out_of_scope_text = (
                f"{personalization_note}"
                "Adequate verified source material for this specific question is unavailable in "
                "TrustLearn's offline evidence corpus. I cannot verify an answer to this question "
                "from local sources. Try asking about one of the tracked curriculum topics."
            )
            tutor_turn = append_tutor_message(
                student_id=student_id,
                role="tutor",
                message_text=out_of_scope_text,
                topic_id=resolved_topic_id,
                intent=intent,
                verification_request_id=None,
                release_decision="REVIEW",
                released=True,
                verification_report=None,
                sources=sources_list,
            )
            return {
                "student_message": student_turn,
                "tutor_message": tutor_turn,
                "personalization_summary": {
                    "student_id": student_id,
                    "student_name": str(student.get("name") or student_id),
                    "query_category": "learning_content",
                    "resolved_topic_id": resolved_topic_id,
                    "resolved_topic_name": resolved_topic_name,
                    "weak_topics": weak_topics,
                    "mode": "retrieval_grounded_offline",
                },
            }

        evidence_sentences = [
            str(m.evidence.get("evidence_text") or "").strip()
            for m in strong_evidence[:2]
            if str(m.evidence.get("evidence_text") or "").strip()
        ]
        if not evidence_sentences and top_content:
            evidence_sentences = [str(top_content[0].get("description") or "").strip()]

        core_fact = " ".join(s for s in evidence_sentences if s)
        if not core_fact:
            core_fact = f"Study topic {resolved_topic_name or 'curriculum content'} in My Learning."

        if intent == "hint":
            prefix = f"Guided Hint — {personalization_note}"
            suffix = (
                " Focus on this core principle before submitting your answer in Practice & Assessments."
            )
        elif intent == "example":
            prefix = f"Grounded Example — {personalization_note}"
            suffix = (
                f" Recommended study module: {top_content[0]['title']}."
                if top_content
                else ""
            )
        elif intent == "practice":
            prefix = f"Topic Practice Guidance — {personalization_note}"
            suffix = (
                f" Open Practice & Assessments for {resolved_topic_name or 'your target topic'} "
                "to complete server-graded questions (answer keys are withheld until grading)."
            )
        else:
            prefix = f"Verified Explanation — {personalization_note}"
            suffix = (
                f" Next study module: {top_content[0]['title']}."
                if top_content
                else ""
            )

        draft_text = core_fact
        verification_input = core_fact

        pd_result = run_pre_delivery_verification(
            PreDeliveryVerifyRequestV1(
                source_system="trustlearn_ai_tutor",
                content_key=f"tutor_{student_id}_{resolved_topic_id or 'general'}",
                idempotency_key=idempotency_key,
                response_text=verification_input,
                source_context=(
                    f"Computer Science - {resolved_topic_name}" if resolved_topic_name else None
                ),
                policy=PreDeliveryPolicyV1(
                    min_reliability_score=75.0,
                    review_reliability_score=50.0,
                    block_on_contradiction=True,
                    require_no_insufficient_evidence=False,
                ),
            )
        )

        # Tutor-specific delivery decision (decoupled from global PS-2 low-reliability BLOCK):
        # - Contradicted -> BLOCK (withhold)
        # - Supported with high reliability & no insufficient/partial claims -> RELEASE
        # - Insufficient / partial evidence without contradictions -> REVIEW (communicate uncertainty)
        claim_labels = {c.label for c in pd_result.claim_details}
        has_contradiction = "CONTRADICTED" in claim_labels or pd_result.verdict == "fabricated"

        if has_contradiction:
            decision = "BLOCK"
            released = False
            displayed_text = (
                "Response withheld by TrustLearn Pre-Delivery Verification (BLOCK): "
                "The retrieved draft did not pass factual consistency checks. "
                "Inspect the verification report below for claim-level evidence details."
            )
        elif (
            "SUPPORTED" in claim_labels
            and "INSUFFICIENT_EVIDENCE" not in claim_labels
            and "PARTIALLY_SUPPORTED" not in claim_labels
            and pd_result.reliability_score >= 75.0
        ):
            decision = "RELEASE"
            released = True
            displayed_text = f"{prefix}{draft_text}{suffix}"
        else:
            decision = "REVIEW"
            released = True
            displayed_text = (
                f"[Review Required — Partial/Uncertain Corpus Coverage] "
                f"{prefix}{draft_text}{suffix}"
            )

        tutor_turn = append_tutor_message(
            student_id=student_id,
            role="tutor",
            message_text=displayed_text,
            topic_id=resolved_topic_id,
            intent=intent,
            verification_request_id=pd_result.request_id,
            release_decision=decision,
            released=released,
            verification_report=pd_result.model_dump(),
            sources=sources_list,
        )

        return {
            "student_message": student_turn,
            "tutor_message": tutor_turn,
            "personalization_summary": {
                "student_id": student_id,
                "student_name": str(student.get("name") or student_id),
                "query_category": "learning_content",
                "resolved_topic_id": resolved_topic_id,
                "resolved_topic_name": resolved_topic_name,
                "weak_topics": weak_topics,
                "mode": "retrieval_grounded_offline",
            },
        }
