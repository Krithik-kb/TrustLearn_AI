import React from 'react';

interface LearningStyleCardProps {
  totalStudyTime?: string;
  videoLectures?: number;
  practiceQuestions?: number;
  readingMaterial?: number;
  others?: number;
}

export const LearningStyleCard: React.FC<LearningStyleCardProps> = ({
  totalStudyTime = '7h 24m',
  videoLectures = 42,
  practiceQuestions = 28,
  readingMaterial = 18,
  others = 12,
}) => {
  return (
    <div
      className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between"
      data-purpose="learning-style-card"
    >
      <h2 className="text-sm font-bold text-slate-800 mb-3">Learning Style</h2>

      <div className="relative flex items-center justify-center my-2">
        {/* SVG Donut Chart (Exact geometry from Stitch) */}
        <svg className="w-36 h-36 transform -rotate-90" viewBox="0 0 120 120">
          {/* Background Circle */}
          <circle cx="60" cy="60" fill="none" r="46" stroke="#f1f5f9" strokeWidth="14" />
          {/* Video Lectures 42% (blue) */}
          <circle
            cx="60"
            cy="60"
            fill="none"
            r="46"
            stroke="#3b82f6"
            strokeDasharray="289"
            strokeDashoffset="167"
            strokeLinecap="round"
            strokeWidth="14"
          />
          {/* Practice Questions 28% (teal/green) */}
          <circle
            cx="60"
            cy="60"
            fill="none"
            r="46"
            stroke="#10b981"
            strokeDasharray="289"
            strokeDashoffset="208"
            strokeLinecap="round"
            strokeWidth="14"
            transform="rotate(151 60 60)"
          />
          {/* Reading Material 18% (purple) */}
          <circle
            cx="60"
            cy="60"
            fill="none"
            r="46"
            stroke="#8b5cf6"
            strokeDasharray="289"
            strokeDashoffset="237"
            strokeLinecap="round"
            strokeWidth="14"
            transform="rotate(252 60 60)"
          />
          {/* Others 12% (amber) */}
          <circle
            cx="60"
            cy="60"
            fill="none"
            r="46"
            stroke="#f59e0b"
            strokeDasharray="289"
            strokeDashoffset="254"
            strokeLinecap="round"
            strokeWidth="14"
            transform="rotate(316 60 60)"
          />
        </svg>

        <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
          <span className="text-sm font-extrabold text-slate-800 leading-none">{totalStudyTime}</span>
          <span className="text-[9px] text-slate-400 font-semibold mt-1">Total Study Time</span>
        </div>
      </div>

      {/* Donut Chart Legend */}
      <div className="space-y-1.5 text-[11px] pt-2">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-blue-500" />
            Video Lectures
          </span>
          <span className="font-bold text-slate-700">{videoLectures}%</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            Practice Questions
          </span>
          <span className="font-bold text-slate-700">{practiceQuestions}%</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-purple-500" />
            Reading Material
          </span>
          <span className="font-bold text-slate-700">{readingMaterial}%</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-amber-500" />
            Others
          </span>
          <span className="font-bold text-slate-700">{others}%</span>
        </div>
      </div>
    </div>
  );
};
