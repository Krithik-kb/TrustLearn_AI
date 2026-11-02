import React from 'react';
import { WelcomeBanner } from './WelcomeBanner';
import { MetricCards } from './MetricCards';
import { TrendLineChart } from './TrendLineChart';
import { SubjectWisePerformance } from './SubjectWisePerformance';
import { LearningStyleCard } from './LearningStyleCard';
import { TopicWisePerformanceCard } from './TopicWisePerformanceCard';
import { SkillStrengthsRadar } from './SkillStrengthsRadar';
import { RecentActivityCard } from './RecentActivityCard';
import { NextStepsBanner } from './NextStepsBanner';
import type { MasteryResponse } from '../types/api';

interface PerformanceDashboardProps {
  masteryData: MasteryResponse | null;
  overallScore: number;
  onNavigateTab: (tab: 'home' | 'performance' | 'recommendations' | 'verify' | 'learning' | 'settings') => void;
}

export const PerformanceDashboard: React.FC<PerformanceDashboardProps> = ({
  masteryData,
  overallScore,
  onNavigateTab,
}) => {
  // Extract real metrics from backend masteryData
  const studentName = masteryData?.student_name || 'John Smith';
  const programmingExperience = masteryData?.programming_experience || 'intermediate';
  const learningPreference = masteryData?.learning_preference || 'Master Core Concepts';
  const masteredTopics = masteryData?.mastered_topics || [];
  const primaryWeaknesses = masteryData?.primary_weaknesses || [];
  const totalTopicsCount = masteryData?.topic_mastery?.length || 12;

  // Calculate average quiz accuracy if available
  let averageQuizScore: number | null = null;
  if (masteryData?.topic_mastery && masteryData.topic_mastery.length > 0) {
    const totalAttempted = masteryData.topic_mastery.reduce((acc, t) => acc + (t.questions_attempted || 0), 0);
    const totalCorrect = masteryData.topic_mastery.reduce((acc, t) => acc + (t.questions_correct || 0), 0);
    if (totalAttempted > 0) {
      averageQuizScore = Math.round((totalCorrect / totalAttempted) * 100);
    } else {
      // Fallback to average assessment score from topics
      const sumScores = masteryData.topic_mastery.reduce((acc, t) => acc + (t.assessment_score || 0), 0);
      averageQuizScore = Math.round(sumScores / masteryData.topic_mastery.length);
    }
  }

  // Map weak topic IDs to clean names
  const weakTopicNames =
    masteryData?.topic_mastery
      ?.filter((t) => t.mastery_level === 'weakness' || t.assessment_score < 60)
      .map((t) => t.topic_name) || ['Data Structures and Algorithms', 'Graph Algorithms'];

  return (
    <div className="tab-page p-6 space-y-6" id="tab-performance">
      {/* 1. Welcome Banner Card */}
      <WelcomeBanner
        studentName={studentName}
        programmingExperience={programmingExperience}
        learningPreference={learningPreference}
        joinedDate="Apr 2025"
      />

      {/* 2. Four Summary Metric Cards */}
      <MetricCards
        overallScore={overallScore}
        masteredCount={masteredTopics.length}
        totalTopics={totalTopicsCount}
        weaknessCount={primaryWeaknesses.length}
        averageQuizScore={averageQuizScore}
      />

      {/* 3. Mid Section: Trend Line Chart & Subject-wise Performance */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6" data-purpose="charts-mid-section">
        <TrendLineChart
          currentScore={overallScore}
          weakTopics={weakTopicNames}
          masteredCount={masteredTopics.length}
        />
        <SubjectWisePerformance onViewDetails={() => onNavigateTab('learning')} />
      </section>

      {/* 4. Bottom Section: 4 Multi-column Cards */}
      <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6" data-purpose="analytics-quad-grid">
        <LearningStyleCard />
        <TopicWisePerformanceCard
          topicMastery={masteryData?.topic_mastery}
          onViewAll={() => onNavigateTab('learning')}
        />
        <SkillStrengthsRadar />
        <RecentActivityCard onViewAll={() => onNavigateTab('learning')} />
      </section>

      {/* 5. Next Steps Banner */}
      <NextStepsBanner
        weakTopics={weakTopicNames}
        remainingTopics={Math.max(1, 15 - masteredTopics.length)}
        onViewRecommendations={() => onNavigateTab('recommendations')}
      />
    </div>
  );
};
