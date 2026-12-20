import React, { useEffect, useState } from 'react';
import {
  fetchStudentGoals,
  fetchStudentMastery,
  getApiBaseUrl,
  pingBackendHealth,
  upsertStudentGoal,
} from '../services/api';
import type { StudentGoalV1, TopicMasteryItem } from '../types/api';
import type { UserRole } from '../types/api';

interface SettingsViewProps {
  studentId: string;
  studentName: string;
  userRole?: UserRole;
  username?: string;
  email?: string | null;
  overallScore?: number;
  onSelectStudent?: (id: string) => void;
  availableStudents?: Array<{ id: string; name: string }>;
  onLogout?: () => void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  studentId,
  studentName,
  userRole = 'student',
  username,
  email,
  overallScore,
  onSelectStudent,
  availableStudents = [],
  onLogout,
}) => {
  const [pingStatus, setPingStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [pingMessage, setPingMessage] = useState<string>('');
  const [confirmLogoutOpen, setConfirmLogoutOpen] = useState<boolean>(false);
  const [goals, setGoals] = useState<StudentGoalV1[]>([]);
  const [masteryTopics, setMasteryTopics] = useState<TopicMasteryItem[]>([]);
  const [selectedGoalTopic, setSelectedGoalTopic] = useState('');
  const [targetScore, setTargetScore] = useState('80');
  const [goalsLoading, setGoalsLoading] = useState(false);
  const [goalsError, setGoalsError] = useState<string | null>(null);
  const [goalSaving, setGoalSaving] = useState(false);

  useEffect(() => {
    if (!studentId) {
      setGoals([]);
      setMasteryTopics([]);
      setSelectedGoalTopic('');
      return;
    }
    let active = true;
    setGoalsLoading(true);
    setGoalsError(null);
    Promise.all([fetchStudentGoals(studentId), fetchStudentMastery(studentId)])
      .then(([goalData, masteryData]) => {
        if (!active) return;
        setGoals(goalData.goals);
        setMasteryTopics(masteryData.topic_mastery);
        setSelectedGoalTopic((current) =>
          current || masteryData.topic_mastery[0]?.topic_id || ''
        );
      })
      .catch((err: unknown) => {
        if (!active) return;
        setGoals([]);
        setMasteryTopics([]);
        setGoalsError(err instanceof Error ? err.message : 'Unable to load learning goals.');
      })
      .finally(() => {
        if (active) setGoalsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [studentId]);

  const handleSaveGoal = async () => {
    if (!studentId || !selectedGoalTopic) return;
    const parsedTarget = Number(targetScore);
    if (!Number.isFinite(parsedTarget) || parsedTarget < 0 || parsedTarget > 100) {
      setGoalsError('Target score must be between 0 and 100.');
      return;
    }
    setGoalSaving(true);
    setGoalsError(null);
    try {
      const data = await upsertStudentGoal(studentId, {
        topic_id: selectedGoalTopic,
        target_score: parsedTarget,
      });
      setGoals(data.goals);
    } catch (err: unknown) {
      setGoalsError(err instanceof Error ? err.message : 'Unable to save learning goal.');
    } finally {
      setGoalSaving(false);
    }
  };

  const handleTestConnection = async () => {
    setPingStatus('loading');
    try {
      const data = await pingBackendHealth();
      setPingStatus('success');
      setPingMessage(`Connected: ${data.status} (v${data.version || '1.0'})`);
    } catch (err: unknown) {
      setPingStatus('error');
      setPingMessage(err instanceof Error ? err.message : 'Unable to reach backend API');
    }
  };

  return (
    <div className="tab-page p-6 lg:p-8 space-y-6 max-w-4xl" id="tab-settings">
      <div>
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-secondary-blue text-light-primary text-xs font-bold mb-2">
          <span className="material-symbols-outlined text-[16px]">settings</span>
          <span>Profile &amp; Preferences</span>
        </div>
        <h2 className="text-2xl font-extrabold font-heading text-slate-900">
          Settings &amp; Account
        </h2>
        <p className="text-sm text-slate-600">
          Authenticated session profile, API connectivity diagnostics, and security controls.
        </p>
      </div>

      {/* Profile Overview Card */}
      <div className="bg-light-surface rounded-2xl border border-slate-200/80 card-shadow p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-secondary-blue text-light-primary flex items-center justify-center font-extrabold text-lg">
              {(studentName || username || 'U').slice(0, 2).toUpperCase()}
            </div>
            <div>
              <h3 className="text-base font-extrabold font-heading text-slate-900">
                {studentName || username || 'Authenticated User'}
              </h3>
              <p className="text-xs text-slate-500">
                Role: <span className="font-bold uppercase text-light-primary">{userRole}</span>
                {username ? ` • @${username}` : ''}
                {email ? ` • ${email}` : ''}
              </p>
            </div>
          </div>
          {typeof overallScore === 'number' && studentId && (
            <div className="px-3.5 py-2 rounded-xl bg-warm-cream border border-slate-200 text-xs font-bold text-slate-700">
              Overall Mastery: <span className="text-light-primary">{overallScore}%</span>
            </div>
          )}
        </div>

        {/* Active Student Scope */}
        <div className="space-y-2">
          {userRole === 'admin' && availableStudents.length > 0 && onSelectStudent ? (
            <div>
              <label
                htmlFor="settings-student-select"
                className="block text-xs font-bold text-slate-700 mb-1.5"
              >
                Inspected Student Profile (Admin View)
              </label>
              <select
                id="settings-student-select"
                value={studentId}
                onChange={(e) => onSelectStudent(e.target.value)}
                className="w-full sm:w-80 px-4 py-2.5 bg-warm-cream/60 border border-slate-200 rounded-xl text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-light-primary"
              >
                <option value="">Select a student...</option>
                {availableStudents.map((st) => (
                  <option key={st.id} value={st.id}>
                    {st.name} ({st.id})
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="p-3.5 bg-warm-cream/60 border border-slate-200 rounded-xl text-xs text-slate-600 flex items-center justify-between gap-2">
              <div>
                <span className="font-bold text-slate-800">Linked Student ID:</span>{' '}
                <span className="font-mono">{studentId || 'N/A'}</span>
              </div>
              <span className="text-[11px] text-slate-500">
                Session-bound identity (read-only)
              </span>
            </div>
          )}
        </div>
      </div>

      {studentId && (
        <div className="bg-light-surface rounded-2xl border border-slate-200/80 card-shadow p-6 space-y-4">
          <div>
            <h3 className="text-base font-extrabold font-heading text-slate-900">Learning Goals</h3>
            <p className="text-xs text-slate-500 mt-0.5">Set and review persisted mastery targets.</p>
          </div>
          {goalsLoading ? (
            <p className="text-xs text-slate-500">Loading learning goals...</p>
          ) : goalsError ? (
            <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-rose-700">
              {goalsError}
            </div>
          ) : (
            <>
              {goals.length > 0 && (
                <div className="space-y-2">
                  {goals.map((goal) => (
                    <div key={goal.goal_id} className="px-3 py-2 rounded-lg border border-slate-100 bg-warm-cream/40 text-xs flex justify-between gap-3">
                      <span className="font-bold text-slate-800">{goal.topic_name}</span>
                      <span className="text-light-primary font-bold">{goal.target_score}% target</span>
                    </div>
                  ))}
                </div>
              )}
              {masteryTopics.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-[1fr_140px_auto] gap-3 items-end">
                  <label className="text-xs font-bold text-slate-700">
                    Topic
                    <select
                      value={selectedGoalTopic}
                      onChange={(e) => setSelectedGoalTopic(e.target.value)}
                      className="mt-1.5 w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                    >
                      {masteryTopics.map((topic) => (
                        <option key={topic.topic_id} value={topic.topic_id}>
                          {topic.topic_name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="text-xs font-bold text-slate-700">
                    Target score
                    <input
                      type="number"
                      min="0"
                      max="100"
                      value={targetScore}
                      onChange={(e) => setTargetScore(e.target.value)}
                      className="mt-1.5 w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                    />
                  </label>
                  <button
                    type="button"
                    onClick={() => void handleSaveGoal()}
                    disabled={goalSaving}
                    className="px-4 py-2.5 bg-light-primary text-white rounded-lg text-xs font-bold disabled:opacity-50"
                  >
                    {goalSaving ? 'Saving...' : 'Save Goal'}
                  </button>
                </div>
              ) : (
                <p className="text-xs text-slate-500">No mastery topics available for goal setting.</p>
              )}
            </>
          )}
        </div>
      )}

      {/* Admin-only API Configuration & Health (hidden from student Settings) */}
      {userRole === 'admin' && (
        <div className="bg-light-surface rounded-2xl border border-slate-200/80 card-shadow p-6 space-y-4">
          <div>
            <h3 className="text-base font-extrabold font-heading text-slate-900 flex items-center gap-2">
              <span className="material-symbols-outlined text-light-primary">dns</span>
              Backend API Connection
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              FastAPI verification and adaptive recommendation service endpoint.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center gap-3">
            <div className="flex-1 px-4 py-2.5 bg-warm-cream/60 border border-slate-200 rounded-xl text-xs font-mono text-slate-700">
              {getApiBaseUrl()}
            </div>
            <button
              type="button"
              onClick={() => void handleTestConnection()}
              disabled={pingStatus === 'loading'}
              className="px-4 py-2.5 bg-light-primary hover:bg-blue-900 disabled:opacity-50 text-white rounded-xl text-xs font-bold cursor-pointer transition-colors"
            >
              {pingStatus === 'loading' ? 'Testing...' : 'Ping Backend Health'}
            </button>
          </div>

          {pingStatus !== 'idle' && pingMessage && (
            <div
              className={`p-3 rounded-xl text-xs font-semibold ${
                pingStatus === 'success'
                  ? 'bg-emerald-50 text-status-green border border-emerald-200'
                  : pingStatus === 'error'
                    ? 'bg-rose-50 text-rose-700 border border-rose-200'
                    : 'bg-slate-50 text-slate-600'
              }`}
            >
              {pingMessage}
            </div>
          )}
        </div>
      )}

      {/* Security & Session Management */}
      <div className="bg-light-surface rounded-2xl border border-slate-200/80 card-shadow p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h3 className="text-base font-extrabold font-heading text-slate-900 flex items-center gap-2">
              <span className="material-symbols-outlined text-status-teal">verified_user</span>
              Security &amp; Session
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Authentication uses HttpOnly cookies with CSRF protection on all state-changing
              requests.
            </p>
          </div>
          {onLogout && (
            <button
              type="button"
              onClick={() => setConfirmLogoutOpen(true)}
              className="px-4 py-2.5 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-xl text-xs font-bold cursor-pointer transition-colors"
            >
              Sign Out
            </button>
          )}
        </div>

        {confirmLogoutOpen && onLogout && (
          <div className="p-4 rounded-xl bg-rose-50/70 border border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <span className="text-xs font-semibold text-rose-800">
              End your current TrustLearn session and return to the login screen?
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setConfirmLogoutOpen(false)}
                className="px-3 py-1.5 bg-white border border-slate-200 text-slate-700 rounded-lg text-xs font-bold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  setConfirmLogoutOpen(false);
                  onLogout();
                }}
                className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-bold cursor-pointer"
              >
                Confirm Sign Out
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
