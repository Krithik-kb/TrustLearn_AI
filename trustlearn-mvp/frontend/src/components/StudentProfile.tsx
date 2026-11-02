import React from 'react';
import type { StudentProfile as StudentProfileType } from '../types/api';
import { DEMO_STUDENTS, DEMO_SCENARIOS } from '../services/demoConfig';

interface StudentProfileProps {
  student: StudentProfileType;
  onSelectStudent: (student: StudentProfileType) => void;
  selectedScenarioId: string;
  onSelectScenario: (scenarioId: string) => void;
}

export const StudentProfile: React.FC<StudentProfileProps> = ({
  student,
  onSelectStudent,
  selectedScenarioId,
  onSelectScenario,
}) => {
  return (
    <div className="panel student-profile-panel">
      <div className="panel-header">
        <div className="panel-title-group">
          <span className="panel-icon">👤</span>
          <h2 className="panel-title">Student Profile & Learning Context</h2>
        </div>
        <div className="controls-group">
          <label className="select-label">
            Select Student:
            <select
              value={student.student_id}
              onChange={(e) => {
                const found = DEMO_STUDENTS.find((s) => s.student_id === e.target.value);
                if (found) onSelectStudent(found);
              }}
              className="custom-select"
            >
              {DEMO_STUDENTS.map((s) => (
                <option key={s.student_id} value={s.student_id}>
                  {s.name} ({s.student_id}) - {s.course}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="profile-grid">
        <div className="profile-card">
          <span className="card-label">Student ID</span>
          <span className="card-value highlight">{student.student_id}</span>
        </div>

        <div className="profile-card">
          <span className="card-label">Full Name</span>
          <span className="card-value">{student.name}</span>
        </div>

        <div className="profile-card">
          <span className="card-label">Course & Semester</span>
          <span className="card-value">
            {student.course} (Sem {student.semester})
          </span>
        </div>

        <div className="profile-card">
          <span className="card-label">Overall Score</span>
          <span className="card-value badge-metric">{student.overall_score.toFixed(1)}%</span>
        </div>

        <div className="profile-card">
          <span className="card-label">Preferred Modality</span>
          <span className="card-value tag-preference">{student.learning_preference}</span>
        </div>

        <div className="profile-card">
          <span className="card-label">Available Time</span>
          <span className="card-value">{student.time_available_minutes} mins</span>
        </div>

        <div className="profile-card">
          <span className="card-label">Programming Experience</span>
          <span className="card-value capitalize">{student.programming_experience}</span>
        </div>
      </div>

      <div className="scenario-selector-banner">
        <div className="scenario-info">
          <span className="scenario-icon">🧪</span>
          <div>
            <strong className="scenario-title">Evaluation Test Scenario Preset:</strong>
            <p className="scenario-subtext">Switch evaluation scenarios to test different safety gates and state combinations.</p>
          </div>
        </div>
        <div className="scenario-dropdown-wrap">
          <select
            value={selectedScenarioId}
            onChange={(e) => onSelectScenario(e.target.value)}
            className="custom-select scenario-select"
          >
            {DEMO_SCENARIOS.map((sc) => (
              <option key={sc.id} value={sc.id}>
                {sc.name}
              </option>
            ))}
          </select>
        </div>
      </div>
    </div>
  );
};
