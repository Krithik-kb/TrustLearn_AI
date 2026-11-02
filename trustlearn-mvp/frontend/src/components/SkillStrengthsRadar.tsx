import React from 'react';

interface SkillStrengthsRadarProps {
  topStrength?: string;
  problemSolving?: number;
  logicReasoning?: number;
  coding?: number;
  math?: number;
  conceptClarity?: number;
}

export const SkillStrengthsRadar: React.FC<SkillStrengthsRadarProps> = ({
  topStrength = 'Problem Solving (+4% vs cohort)',
  problemSolving = 78,
  logicReasoning = 72,
  coding = 68,
  math = 65,
  conceptClarity = 70,
}) => {
  return (
    <div
      className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between"
      data-purpose="skill-strengths-radar"
    >
      <h2 className="text-sm font-bold text-slate-800 mb-2">Skill Strengths</h2>

      <div className="relative flex items-center justify-center my-auto py-2">
        {/* SVG Radar Polygon Chart (5 dimensions - exact geometry from Stitch) */}
        <svg className="w-48 h-48 overflow-visible" viewBox="0 0 200 200">
          {/* Radial Grid Concentric Polygons */}
          <polygon fill="none" points="100,20 176,75 147,165 53,165 24,75" stroke="#e2e8f0" strokeWidth="1" />
          <polygon fill="none" points="100,45 153,83 133,145 67,145 47,83" stroke="#f1f5f9" strokeWidth="1" />
          <polygon fill="none" points="100,70 130,92 118,127 82,127 70,92" stroke="#f8fafc" strokeWidth="1" />

          {/* Axis lines from center (100, 100) */}
          <line stroke="#e2e8f0" strokeWidth="0.8" x1="100" x2="100" y1="100" y2="20" />
          <line stroke="#e2e8f0" strokeWidth="0.8" x1="100" x2="176" y1="100" y2="75" />
          <line stroke="#e2e8f0" strokeWidth="0.8" x1="100" x2="147" y1="100" y2="165" />
          <line stroke="#e2e8f0" strokeWidth="0.8" x1="100" x2="53" y1="100" y2="165" />
          <line stroke="#e2e8f0" strokeWidth="0.8" x1="100" x2="24" y1="100" y2="75" />

          {/* Student Data Area (Filled Polygon) */}
          <polygon
            fill="rgba(59, 130, 246, 0.2)"
            points="100,38 155,82 132,144 69,142 46,82"
            stroke="#3b82f6"
            strokeWidth="2"
          />

          {/* Data Points (Circles) */}
          <circle cx="100" cy="38" fill="#3b82f6" r="3.5" />
          <circle cx="155" cy="82" fill="#3b82f6" r="3.5" />
          <circle cx="132" cy="144" fill="#3b82f6" r="3.5" />
          <circle cx="69" cy="142" fill="#3b82f6" r="3.5" />
          <circle cx="46" cy="82" fill="#3b82f6" r="3.5" />

          {/* Axis Labels with Percentages */}
          <text fill="#475569" fontSize="8" fontWeight="700" textAnchor="middle" x="100" y="10">
            Problem Solving ({problemSolving}%)
          </text>
          <text fill="#475569" fontSize="8" fontWeight="700" textAnchor="start" x="186" y="78">
            Logic/Reas. ({logicReasoning}%)
          </text>
          <text fill="#475569" fontSize="8" fontWeight="700" textAnchor="middle" x="148" y="178">
            Coding ({coding}%)
          </text>
          <text fill="#475569" fontSize="8" fontWeight="700" textAnchor="middle" x="50" y="178">
            Math ({math}%)
          </text>
          <text fill="#475569" fontSize="8" fontWeight="700" textAnchor="end" x="14" y="78">
            Concept Clarity ({conceptClarity}%)
          </text>
        </svg>
      </div>

      <div className="text-[11px] text-center text-slate-400">
        Top strength: <span className="font-bold text-blue-600">{topStrength}</span>
      </div>
    </div>
  );
};
