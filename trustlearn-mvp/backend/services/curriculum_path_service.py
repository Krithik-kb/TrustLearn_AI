"""Prerequisite-Aware Adaptive Learning Path & Curriculum DAG Service (PS-4).

Provides deterministic, offline, CPU-only:
- Prerequisite DAG validation (cycle detection & invalid dependency detection)
- Engagement- and progress-aware format adaptation signals
- Ordered learning-path generation from foundational prerequisites to advanced topics
  (reinforcing weak topics and accelerating mastered topics)
"""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from backend.db.repositories import (
    get_student_by_id_db,
    get_student_performance_db,
    list_content,
    list_engagement_events,
    list_student_progress,
    list_topics_db,
)
from backend.db.seed import ensure_database_seeded


_DIFFICULTY_RANK: Dict[str, int] = {
    "easy": 1,
    "beginner": 1,
    "medium": 2,
    "intermediate": 2,
    "hard": 3,
    "advanced": 3,
}


def parse_prereq_ids(raw: Optional[str]) -> List[str]:
    """Parse pipe- or comma-separated prerequisite topic IDs cleanly."""
    if not raw or not str(raw).strip():
        return []
    return [p.strip() for p in re.split(r"[|,]", str(raw)) if p.strip()]


@dataclass(frozen=True)
class CurriculumValidationResult:
    """Result of validating a curriculum topic prerequisite graph."""

    is_valid_dag: bool
    cycles: List[List[str]] = field(default_factory=list)
    invalid_dependencies: List[str] = field(default_factory=list)
    topological_order: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class LearningPathStep:
    """A single ordered step in a student's adaptive learning path."""

    step_index: int
    topic_id: str
    topic_name: str
    difficulty: str
    mastery_level: str
    mastery_score: Optional[float]
    path_role: str  # prerequisite_foundation | reinforcement | developing | acceleration
    recommended_content_id: Optional[str]
    recommended_content_title: Optional[str]
    recommended_content_type: Optional[str]
    prerequisites_satisfied: bool
    reason: str


@dataclass(frozen=True)
class AdaptiveLearningPath:
    """Complete ordered adaptive learning path for a student."""

    student_id: str
    is_valid_dag: bool
    cycles: List[List[str]]
    invalid_dependencies: List[str]
    preferred_format: Optional[str]
    steps: List[LearningPathStep]


class CurriculumPathService:
    """Validates prerequisite DAGs and builds engagement-aware adaptive learning paths."""

    @staticmethod
    def validate_prerequisite_graph(
        topics: Dict[str, Dict[str, Any]],
    ) -> CurriculumValidationResult:
        """Validate topic prerequisite DAG via Kahn's algorithm + cycle detection."""
        invalid_deps: List[str] = []
        adj: Dict[str, List[str]] = defaultdict(list)
        in_degree: Dict[str, int] = {tid: 0 for tid in topics}

        for tid, info in sorted(topics.items()):
            for pid in parse_prereq_ids(info.get("prerequisite_topic_ids")):
                if pid not in topics:
                    invalid_deps.append(f"{tid} -> {pid} (missing topic)")
                    continue
                if pid == tid:
                    invalid_deps.append(f"{tid} -> {pid} (self-dependency)")
                    continue
                adj[pid].append(tid)
                in_degree[tid] += 1

        # Kahn's topological sort prioritizing easier/foundational topics first
        ready = sorted(
            [tid for tid, deg in in_degree.items() if deg == 0],
            key=lambda t: (
                _DIFFICULTY_RANK.get(str(topics[t].get("difficulty", "")).lower(), 2),
                t,
            ),
        )
        queue: deque[str] = deque(ready)
        topo: List[str] = []

        while queue:
            curr = queue.popleft()
            topo.append(curr)
            newly_ready: List[str] = []
            for nxt in adj.get(curr, []):
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    newly_ready.append(nxt)
            if newly_ready:
                remaining = list(queue) + newly_ready
                remaining.sort(
                    key=lambda t: (
                        _DIFFICULTY_RANK.get(str(topics[t].get("difficulty", "")).lower(), 2),
                        t,
                    )
                )
                queue = deque(remaining)

        cycles: List[List[str]] = []
        if len(topo) < len(topics):
            # Extract cycle(s) among remaining nodes
            remaining_nodes = {tid for tid in topics if tid not in set(topo)}
            visited: Set[str] = set()
            for start in sorted(remaining_nodes):
                if start in visited:
                    continue
                stack: List[str] = []
                on_stack: Set[str] = set()

                def dfs(node: str) -> None:
                    visited.add(node)
                    stack.append(node)
                    on_stack.add(node)
                    for pid in parse_prereq_ids(topics[node].get("prerequisite_topic_ids")):
                        if pid == node:
                            cycles.append([node, node])
                        elif pid in remaining_nodes:
                            if pid not in visited:
                                dfs(pid)
                            elif pid in on_stack:
                                idx = stack.index(pid)
                                cycles.append(stack[idx:] + [pid])
                    stack.pop()
                    on_stack.remove(node)

                dfs(start)

        return CurriculumValidationResult(
            is_valid_dag=(len(cycles) == 0 and len(invalid_deps) == 0),
            cycles=cycles,
            invalid_dependencies=invalid_deps,
            topological_order=topo,
        )

    @staticmethod
    def infer_engagement_format_preferences(
        student_pref: str,
        progress_rows: List[Dict[str, Any]],
        event_rows: List[Dict[str, Any]],
        content_by_id: Dict[str, Dict[str, Any]],
    ) -> Tuple[Dict[str, float], Set[str], Set[str]]:
        """Compute format affinity adjustments, completed content IDs, and in-progress content IDs."""
        completed_ids: Set[str] = {
            str(p["content_id"]) for p in progress_rows if p.get("status") == "completed"
        }
        in_progress_ids: Set[str] = {
            str(p["content_id"]) for p in progress_rows if p.get("status") == "in_progress"
        }

        format_scores: Counter[str] = Counter()
        if student_pref:
            pref_map = {
                "visual": "video",
                "video": "video",
                "textual": "article",
                "reading": "article",
                "interactive": "tutorial",
                "practice-oriented": "practice",
                "practice": "practice",
            }
            mapped = pref_map.get(student_pref.strip().lower(), student_pref.strip().lower())
            format_scores[mapped] += 2

        for ev in event_rows:
            cid = str(ev.get("content_id") or "")
            c_info = content_by_id.get(cid)
            if not c_info:
                continue
            fmt = str(c_info.get("content_type") or "").lower()
            if not fmt:
                continue
            ev_type = str(ev.get("event_type") or "").lower()
            if ev_type in {"content_completed", "quiz_attempted"}:
                format_scores[fmt] += 2
            elif ev_type in {"content_started", "recommendation_clicked"}:
                format_scores[fmt] += 1
            elif ev_type in {"content_skipped", "skipped"}:
                format_scores[fmt] -= 2

        normalized: Dict[str, float] = {}
        for fmt, raw in format_scores.items():
            normalized[fmt] = max(-0.5, min(1.0, raw / 5.0))
        return normalized, completed_ids, in_progress_ids

    def generate_learning_path(
        self,
        student_id: str,
        goal_topic_id: Optional[str] = None,
        db_path: Optional[Union[str, Path]] = None,
    ) -> AdaptiveLearningPath:
        """Build an ordered, prerequisite-valid, engagement-aware learning path for a student."""
        ensure_database_seeded(db_path=db_path)
        student = get_student_by_id_db(student_id, db_path=db_path)
        if not student:
            raise ValueError(f"Student '{student_id}' not found.")

        topic_rows = list_topics_db(db_path=db_path)
        topics = {str(t["topic_id"]): t for t in topic_rows}
        validation = self.validate_prerequisite_graph(topics)

        perf_rows = get_student_performance_db(student_id, db_path=db_path)
        perf_map = {str(p["topic_id"]): p for p in perf_rows}

        _, all_contents = list_content(db_path=db_path, limit=None, offset=0)
        content_by_id = {str(c["content_id"]): c for c in all_contents}
        content_by_topic: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for c in all_contents:
            content_by_topic[str(c["topic_id"])].append(c)

        _, progress_rows = list_student_progress(student_id=student_id, db_path=db_path, limit=500, offset=0)
        _, event_rows = list_engagement_events(student_id=student_id, db_path=db_path, limit=500, offset=0)

        format_affinities, completed_ids, in_progress_ids = self.infer_engagement_format_preferences(
            str(student.get("learning_preference") or ""),
            progress_rows,
            event_rows,
            content_by_id,
        )

        # If goal_topic_id is specified, restrict to its transitive prerequisite closure + goal
        if goal_topic_id and goal_topic_id in topics:
            target_set: Set[str] = set()
            stack = [goal_topic_id]
            while stack:
                curr = stack.pop()
                if curr in target_set or curr not in topics:
                    continue
                target_set.add(curr)
                for pid in parse_prereq_ids(topics[curr].get("prerequisite_topic_ids")):
                    stack.append(pid)
            ordered_topics = [t for t in validation.topological_order if t in target_set]
        else:
            ordered_topics = list(validation.topological_order)

        # Prioritize: unresolved prerequisites & weak topics first (respecting topological order),
        # then developing/unassessed, then mastered acceleration topics.
        def _role_for_topic(tid: str) -> Tuple[str, Optional[float], str]:
            perf = perf_map.get(tid)
            if not perf:
                return "unassessed", None, "prerequisite_foundation"
            lvl = str(perf.get("mastery_level") or "weakness")
            score = float(perf.get("assessment_score", 0.0))
            if lvl == "weakness":
                return lvl, score, "reinforcement"
            if lvl == "developing":
                return lvl, score, "developing"
            return lvl, score, "acceleration"

        steps: List[LearningPathStep] = []
        for idx, tid in enumerate(ordered_topics, start=1):
            t_info = topics[tid]
            mastery_lvl, mastery_score, role = _role_for_topic(tid)
            prereqs = parse_prereq_ids(t_info.get("prerequisite_topic_ids"))
            prereqs_ok = all(
                perf_map.get(pid, {}).get("mastery_level") in {"developing", "mastery"}
                for pid in prereqs
                if pid in topics
            )

            # Pick best content item for this topic based on role + engagement format affinities
            candidates = content_by_topic.get(tid, [])
            chosen = self._select_content_for_step(
                candidates=candidates,
                role=role,
                format_affinities=format_affinities,
                completed_ids=completed_ids,
                in_progress_ids=in_progress_ids,
            )

            steps.append(
                LearningPathStep(
                    step_index=idx,
                    topic_id=tid,
                    topic_name=str(t_info.get("topic_name") or tid),
                    difficulty=str(t_info.get("difficulty") or "medium"),
                    mastery_level=mastery_lvl,
                    mastery_score=mastery_score,
                    path_role=role,
                    recommended_content_id=str(chosen["content_id"]) if chosen else None,
                    recommended_content_title=str(chosen["title"]) if chosen else None,
                    recommended_content_type=str(chosen["content_type"]) if chosen else None,
                    prerequisites_satisfied=prereqs_ok,
                    reason=(
                        f"Ordered step {idx} ({role}): "
                        + (
                            "reinforces weak topic with foundational content."
                            if role == "reinforcement"
                            else "accelerates mastered topic with advanced material."
                            if role == "acceleration"
                            else "builds prerequisite/developing proficiency."
                        )
                    ),
                )
            )

        best_fmt = max(format_affinities.items(), key=lambda kv: kv[1])[0] if format_affinities else None
        return AdaptiveLearningPath(
            student_id=student_id,
            is_valid_dag=validation.is_valid_dag,
            cycles=validation.cycles,
            invalid_dependencies=validation.invalid_dependencies,
            preferred_format=best_fmt,
            steps=steps,
        )

    @staticmethod
    def _select_content_for_step(
        candidates: List[Dict[str, Any]],
        role: str,
        format_affinities: Dict[str, float],
        completed_ids: Set[str],
        in_progress_ids: Set[str],
    ) -> Optional[Dict[str, Any]]:
        if not candidates:
            return None

        target_diff = "beginner" if role in {"reinforcement", "prerequisite_foundation"} else (
            "advanced" if role == "acceleration" else "intermediate"
        )

        def _score(c: Dict[str, Any]) -> Tuple[float, str]:
            cid = str(c["content_id"])
            diff = str(c.get("difficulty") or "").lower()
            fmt = str(c.get("content_type") or "").lower()
            s = 0.0
            if diff == target_diff:
                s += 1.0
            elif diff == "intermediate":
                s += 0.5
            s += format_affinities.get(fmt, 0.0)
            if cid in in_progress_ids:
                s += 0.6
            if cid in completed_ids:
                s -= 0.8
            return (-s, cid)

        return sorted(candidates, key=_score)[0]
