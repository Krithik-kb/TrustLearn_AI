import React from 'react';

interface TopBarProps {
  searchTerm: string;
  onSearchChange: (value: string) => void;
  isConnected: boolean | null;
  studentId: string;
  studentName: string;
  availableStudents?: Array<{ id: string; name: string }>;
  onSelectStudent?: (studentId: string) => void;
  onNotificationClick?: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  searchTerm,
  onSearchChange,
  isConnected,
  studentId,
  studentName,
  availableStudents = [
    { id: 'STU_001', name: 'Aarav Sharma' },
    { id: 'STU_002', name: 'Ananya Verma' },
    { id: 'STU_003', name: 'Rohan Gupta' },
    { id: 'STU_004', name: 'Priya Patel' },
    { id: 'STU_005', name: 'Aditya Kumar' },
  ],
  onSelectStudent,
  onNotificationClick,
}) => {
  // Generate user initials
  const initials = studentName
    ? studentName
        .split(' ')
        .map((n) => n[0])
        .slice(0, 2)
        .join('')
        .toUpperCase()
    : 'JS';

  return (
    <header className="bg-white/80 backdrop-blur-md sticky top-0 z-20 border-b border-[#e8edf5] px-6 py-3.5 flex items-center justify-between gap-4">
      {/* Search Input (Exact placeholder from screenshot) */}
      <div className="relative w-full max-w-md">
        <span className="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none text-slate-400">
          <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
            <path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </span>
        <input
          type="text"
          value={searchTerm}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search topics, concepts or questions..."
          className="w-full pl-10 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-sm placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
        />
      </div>

      {/* Right Actions: Student Switcher, Status Pill, Notifications, Profile */}
      <div className="flex items-center gap-3 sm:gap-4 shrink-0">
        {/* Quick Student Switcher Dropdown */}
        {onSelectStudent && (
          <div className="relative hidden xl:flex items-center">
            <select
              value={studentId}
              onChange={(e) => onSelectStudent(e.target.value)}
              className="text-xs font-semibold bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500/20 cursor-pointer"
              title="Select active student context"
            >
              {availableStudents.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.id}: {st.name}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* API Connection Pill Status */}
        <div
          className={`hidden lg:flex items-center gap-2 px-3 py-1 border rounded-full text-xs font-medium ${
            isConnected
              ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
              : 'bg-rose-50 border-rose-200 text-rose-700'
          }`}
        >
          <span
            className={`w-2 h-2 rounded-full ${isConnected ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}`}
          />
          <span>{isConnected ? 'TrustEngine API v1: Online' : 'TrustEngine API: Offline'}</span>
        </div>

        {/* Notification Bell with Red/Pink dot */}
        <button
          onClick={onNotificationClick}
          className="relative p-2 rounded-xl text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
          title="Notifications"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
            <path
              d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-rose-500 rounded-full ring-2 ring-white" />
        </button>

        {/* User Profile Pill */}
        <div className="flex items-center gap-2.5 pl-2 border-l border-slate-200">
          <div className="w-9 h-9 rounded-full bg-[#5d5fe0] text-white flex items-center justify-center font-bold text-xs ring-2 ring-purple-100 shadow-sm">
            {initials}
          </div>
          <div className="hidden sm:block text-left leading-tight">
            <h4 className="text-xs font-bold text-slate-800">{studentName || 'Student'}</h4>
            <span className="text-[11px] text-slate-400 font-medium">Student</span>
          </div>
          <svg className="w-4 h-4 text-slate-400 hidden sm:block" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
            <path d="M19 9l-7 7-7-7" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
      </div>
    </header>
  );
};
