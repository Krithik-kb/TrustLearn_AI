import React from 'react';

export const MyLearningView: React.FC = () => {
  return (
    <div className="tab-page p-6 space-y-6" id="tab-learning">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-800">Enrolled Learning Modules</h2>
          <p className="text-sm text-slate-500">Track module completion, syllabus progress, and test readiness</p>
        </div>
        <span className="text-xs font-bold text-blue-600 bg-blue-50 border border-blue-200 px-3 py-1.5 rounded-xl">
          4 Courses in Progress
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Module 1 */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 card-shadow space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-blue-600 bg-blue-50 px-2.5 py-1 rounded-lg">Computer Science</span>
            <span className="text-xs font-bold text-slate-700">85% Complete</span>
          </div>
          <h3 className="font-bold text-slate-800 text-base">Data Structures &amp; Algorithm Mastery</h3>
          <p className="text-xs text-slate-500">12 of 16 lessons completed • Current topic: Graph shortest paths</p>
          <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-blue-600 rounded-full" style={{ width: '85%' }} />
          </div>
        </div>

        {/* Module 2 */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 card-shadow space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-emerald-600 bg-emerald-50 px-2.5 py-1 rounded-lg">Mathematics</span>
            <span className="text-xs font-bold text-slate-700">72% Complete</span>
          </div>
          <h3 className="font-bold text-slate-800 text-base">Discrete Mathematics &amp; Proof Techniques</h3>
          <p className="text-xs text-slate-500">9 of 14 lessons completed • Current topic: Set theory and induction</p>
          <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-emerald-500 rounded-full" style={{ width: '72%' }} />
          </div>
        </div>

        {/* Module 3 */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 card-shadow space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-purple-600 bg-purple-50 px-2.5 py-1 rounded-lg">Physics</span>
            <span className="text-xs font-bold text-slate-700">60% Complete</span>
          </div>
          <h3 className="font-bold text-slate-800 text-base">Classical Mechanics &amp; Thermodynamics</h3>
          <p className="text-xs text-slate-500">6 of 10 lessons completed • Current topic: Work energy theorem</p>
          <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-purple-600 rounded-full" style={{ width: '60%' }} />
          </div>
        </div>

        {/* Module 4 */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 card-shadow space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-amber-600 bg-amber-50 px-2.5 py-1 rounded-lg">English</span>
            <span className="text-xs font-bold text-slate-700">45% Complete</span>
          </div>
          <h3 className="font-bold text-slate-800 text-base">Academic Argumentation &amp; Analytical Writing</h3>
          <p className="text-xs text-slate-500">4 of 10 lessons completed • Current topic: Rhetorical strategies</p>
          <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-amber-500 rounded-full" style={{ width: '45%' }} />
          </div>
        </div>
      </div>
    </div>
  );
};
