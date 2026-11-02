/**
 * Demo configuration for TrustLearn frontend dashboard.
 * Contains validated student profiles and candidate content options from existing datasets.
 */

import type { RankingRequest, StudentProfile } from '../types/api';

export const DEMO_STUDENTS: StudentProfile[] = [
  {
    student_id: 'STU_001',
    name: 'Aarav Sharma',
    course: 'Computer Science',
    semester: 1,
    overall_score: 64.0,
    learning_preference: 'visual',
    time_available_minutes: 45,
    programming_experience: 'beginner',
  },
  {
    student_id: 'STU_002',
    name: 'Ananya Verma',
    course: 'Information Technology',
    semester: 2,
    overall_score: 78.0,
    learning_preference: 'textual',
    time_available_minutes: 60,
    programming_experience: 'intermediate',
  },
  {
    student_id: 'STU_003',
    name: 'Rohan Gupta',
    course: 'Software Engineering',
    semester: 3,
    overall_score: 89.5,
    learning_preference: 'interactive',
    time_available_minutes: 75,
    programming_experience: 'advanced',
  },
];

export interface ScenarioPreset {
  id: string;
  name: string;
  description: string;
  student_id: string;
  request: RankingRequest;
}

export const DEMO_SCENARIOS: ScenarioPreset[] = [
  {
    id: 'standard-recommendations',
    name: 'Recommended — High Fit + High Trust (READY)',
    description: 'Evaluates Stacks, Queues, and Arrays candidates for Aarav Sharma (STU_001) with verified evidence claims.',
    student_id: 'STU_001',
    request: {
      student_id: 'STU_001',
      candidates: [
        {
          content_id: 'CNT_002',
          claims: ['A stack operates on a Last-In-First-Out (LIFO) order.'],
        },
        {
          content_id: 'CNT_008',
          claims: ['A queue operates on a First-In-First-Out (FIFO) order.'],
        },
        {
          content_id: 'CNT_009',
          claims: ['Array elements are stored in contiguous memory locations.'],
        },
        {
          content_id: 'CNT_005',
          claims: [],
        },
      ],
      top_k: 4,
    },
  },
  {
    id: 'contradiction-warning',
    name: 'Contradiction Warning (Contradicted Claim)',
    description: 'Injects a contradicted claim into Stack content to demonstrate M6/M7 CONTRADICTION_WARNING safety gate.',
    student_id: 'STU_001',
    request: {
      student_id: 'STU_001',
      candidates: [
        {
          content_id: 'CNT_002',
          claims: ['A stack removes elements in First-In-First-Out order.'], // Contradicted
        },
        {
          content_id: 'CNT_008',
          claims: ['A queue operates on a First-In-First-Out (FIFO) order.'],
        },
      ],
      top_k: 2,
    },
  },
  {
    id: 'personalized-low-trust',
    name: 'High Fit + Low Trust (Reliability Concern)',
    description: 'Demonstrates PERSONALIZED_LOW_TRUST state when content matches student topic but contains unverified assertions.',
    student_id: 'STU_001',
    request: {
      student_id: 'STU_001',
      candidates: [
        {
          content_id: 'CNT_002',
          claims: ['Quantum arrays execute matrix multiplication in sub-nanosecond speeds.'], // Unverified
        },
        {
          content_id: 'CNT_008',
          claims: ['A queue operates on a First-In-First-Out (FIFO) order.'],
        },
      ],
      top_k: 2,
    },
  },
  {
    id: 'mastered-student-mismatch',
    name: 'Pedagogical Mismatch (Low Fit + High Trust)',
    description: 'Evaluates beginner Array content for Rohan Gupta (STU_003) who has already mastered Arrays.',
    student_id: 'STU_003',
    request: {
      student_id: 'STU_003',
      candidates: [
        {
          content_id: 'CNT_009',
          claims: ['Array elements are stored in contiguous memory locations.'],
        },
      ],
      top_k: 1,
    },
  },
  {
    id: 'missing-claims-test',
    name: 'Claim Verification Unavailable (Missing Claims)',
    description: 'Evaluates content without explicit claim data to demonstrate CLAIM_DATA_UNAVAILABLE state.',
    student_id: 'STU_001',
    request: {
      student_id: 'STU_001',
      candidates: [
        {
          content_id: 'CNT_005',
          claims: [],
        },
      ],
      top_k: 1,
    },
  },
];
