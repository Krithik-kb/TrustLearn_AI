import React from 'react';

export type NavTab = 'home' | 'performance' | 'recommendations' | 'verify' | 'learning' | 'settings';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, onSelectTab }) => {
  return (
    <aside className="w-full md:w-64 bg-white border-r border-[#e8edf5] flex flex-col justify-between shrink-0 min-h-screen p-5 z-30">
      <div className="space-y-7">
        {/* Brand Logo Header */}
        <div className="flex items-center gap-3 px-1 pt-1 cursor-pointer" onClick={() => onSelectTab('home')}>
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-md shadow-blue-500/20 font-bold text-lg">
            <svg
              className="w-5 h-5 text-white"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="2.2"
              viewBox="0 0 24 24"
            >
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
            </svg>
          </div>
          <div>
            <span className="font-extrabold text-xl tracking-tight text-slate-800 flex items-center gap-1">
              Trust<span className="text-blue-600">Learn</span>
            </span>
            <p className="text-[10px] text-slate-400 font-medium leading-none">Learn with confidence</p>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="space-y-1.5" data-purpose="sidebar-menu">
          {/* Home Link */}
          <button
            id="nav-home"
            onClick={() => onSelectTab('home')}
            className={`nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl text-sm text-left transition-all ${
              activeTab === 'home'
                ? 'bg-blue-50 text-blue-600 font-semibold shadow-sm shadow-blue-500/5'
                : 'text-slate-500 font-medium hover:text-slate-800 hover:bg-slate-50'
            }`}
          >
            <svg
              className={`w-5 h-5 shrink-0 ${activeTab === 'home' ? 'text-blue-600' : 'text-slate-400'}`}
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>Home</span>
          </button>

          {/* Performance Dashboard */}
          <button
            id="nav-performance"
            onClick={() => onSelectTab('performance')}
            className={`nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl text-sm text-left transition-all ${
              activeTab === 'performance'
                ? 'bg-blue-50 text-blue-600 font-semibold shadow-sm shadow-blue-500/5'
                : 'text-slate-500 font-medium hover:text-slate-800 hover:bg-slate-50'
            }`}
          >
            <svg
              className={`w-5 h-5 shrink-0 ${activeTab === 'performance' ? 'text-blue-600' : 'text-slate-400'}`}
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>Performance</span>
          </button>

          {/* Recommendations Link */}
          <button
            id="nav-recommendations"
            onClick={() => onSelectTab('recommendations')}
            className={`nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl text-sm text-left transition-all ${
              activeTab === 'recommendations'
                ? 'bg-blue-50 text-blue-600 font-semibold shadow-sm shadow-blue-500/5'
                : 'text-slate-500 font-medium hover:text-slate-800 hover:bg-slate-50'
            }`}
          >
            <svg
              className={`w-5 h-5 shrink-0 ${activeTab === 'recommendations' ? 'text-blue-600' : 'text-slate-400'}`}
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>Recommendations</span>
          </button>

          {/* Verify a Claim Link */}
          <button
            id="nav-verify"
            onClick={() => onSelectTab('verify')}
            className={`nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl text-sm text-left transition-all ${
              activeTab === 'verify'
                ? 'bg-blue-50 text-blue-600 font-semibold shadow-sm shadow-blue-500/5'
                : 'text-slate-500 font-medium hover:text-slate-800 hover:bg-slate-50'
            }`}
          >
            <svg
              className={`w-5 h-5 shrink-0 ${activeTab === 'verify' ? 'text-blue-600' : 'text-slate-400'}`}
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>Verify a Claim</span>
          </button>

          {/* My Learning Link */}
          <button
            id="nav-learning"
            onClick={() => onSelectTab('learning')}
            className={`nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl text-sm text-left transition-all ${
              activeTab === 'learning'
                ? 'bg-blue-50 text-blue-600 font-semibold shadow-sm shadow-blue-500/5'
                : 'text-slate-500 font-medium hover:text-slate-800 hover:bg-slate-50'
            }`}
          >
            <svg
              className={`w-5 h-5 shrink-0 ${activeTab === 'learning' ? 'text-blue-600' : 'text-slate-400'}`}
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>My Learning</span>
          </button>

          {/* Settings Link */}
          <button
            id="nav-settings"
            onClick={() => onSelectTab('settings')}
            className={`nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl text-sm text-left transition-all ${
              activeTab === 'settings'
                ? 'bg-blue-50 text-blue-600 font-semibold shadow-sm shadow-blue-500/5'
                : 'text-slate-500 font-medium hover:text-slate-800 hover:bg-slate-50'
            }`}
          >
            <svg
              className={`w-5 h-5 shrink-0 ${activeTab === 'settings' ? 'text-blue-600' : 'text-slate-400'}`}
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>Settings</span>
          </button>
        </nav>
      </div>

      {/* Motivational Box in Sidebar (Exact match to Stitch screenshot bottom card) */}
      <div
        className="mt-8 bg-gradient-to-b from-[#eef4ff] to-[#e4edfd] border border-blue-100 rounded-2xl p-4 relative overflow-hidden text-left"
        data-purpose="sidebar-motivational-banner"
      >
        <div className="w-10 h-10 rounded-full bg-white flex items-center justify-center text-blue-600 shadow-sm mb-3">
          <svg className="w-5 h-5 text-blue-500" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
            <path d="M4 20h16M4 20l6.5-11 4.5 7.5L18 12l2 8" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M10.5 9V4l3 1.5-3 1.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <h4 className="font-bold text-slate-800 text-sm tracking-tight">Small Steps</h4>
        <h5 className="font-bold text-slate-800 text-sm tracking-tight mb-1.5">Big Progress</h5>
        <p className="text-xs text-slate-500 leading-relaxed">
          Keep going! Your effort today builds your success tomorrow.
        </p>
        <div className="mt-3 flex items-center text-emerald-600 text-xs font-semibold gap-1">
          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
            <path d="M12 19V6M5 12l7-7 7 7" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <span>Consistency +92%</span>
        </div>
      </div>
    </aside>
  );
};
