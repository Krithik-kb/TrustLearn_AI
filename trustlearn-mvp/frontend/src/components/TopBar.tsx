import React from 'react';
import type { UserRole } from '../types/api';

interface TopBarProps {
  searchTerm: string;
  onSearchChange: (value: string) => void;
  isConnected: boolean | null;
  studentId: string;
  studentName: string;
  userRole?: UserRole;
  availableStudents?: Array<{ id: string; name: string }>;
  onSelectStudent?: (studentId: string) => void;
  onNotificationClick?: () => void;
  onLogout?: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  searchTerm,
  onSearchChange,
  isConnected,
  studentId,
  studentName,
  userRole,
  availableStudents = [],
  onSelectStudent,
  onLogout,
}) => {
  const initials = studentName
    ? studentName
        .split(' ')
        .filter(Boolean)
        .map((n) => n[0])
        .slice(0, 2)
        .join('')
        .toUpperCase()
    : 'TL';

  return (
    <header className="sticky top-0 z-20 h-16 bg-white/90 backdrop-blur-sm border-b border-[#E2D9CE] px-4 lg:px-7 flex items-center justify-between gap-4">
      {/* Search Input */}
      <div className="relative flex-1 max-w-xl">
        <span
          aria-hidden="true"
          className="material-symbols-outlined text-[#7A8984] text-[20px] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
        >
          search
        </span>
        <input
          type="search"
          value={searchTerm}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search topics, recommendations, or verified claims..."
          className="w-full pl-10 pr-4 py-2 rounded-full bg-[#FFF5ED] border border-[#E2D9CE] text-[#25332F] text-sm placeholder:text-[#7A8984] focus:bg-white focus:border-[#153F34] focus:ring-2 focus:ring-[#153F34]/15 focus:outline-none"
        />
      </div>

      {/* Right Actions */}
      <div className="flex items-center gap-gutter-sm shrink-0">
        {/* Admin-only Student Switcher Dropdown (never rendered for student accounts) */}
        {userRole === 'admin' && onSelectStudent && availableStudents.length > 0 && (
          <div className="hidden xl:flex items-center">
            <select
              value={studentId}
              onChange={(e) => onSelectStudent(e.target.value)}
              className="text-xs font-semibold bg-light-surface-container border border-light-outline-variant text-light-on-surface rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-light-primary/20 cursor-pointer"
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

        {/* Admin-only API Connection Pill (hidden from student top bar) */}
        {userRole === 'admin' && (
          <div
            className={`hidden md:flex items-center gap-2 px-3 py-1 border rounded-full text-xs font-medium ${
              isConnected
                ? 'bg-status-green-container border-light-outline-variant text-on-status-green-container'
                : 'bg-light-error-container border-light-outline-variant text-light-on-error-container'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${isConnected ? 'bg-status-green animate-pulse' : 'bg-light-error'}`}
            />
            <span>{isConnected ? 'TrustEngine API v1: Online' : 'TrustEngine API: Offline'}</span>
          </div>
        )}

        {/* User Profile Pill */}
        <div className="inline-flex items-center gap-2.5 pl-1.5 pr-3 py-1 rounded-full bg-[#EDF7FF] border border-[#D6E8F8]">
          <div className="w-8 h-8 rounded-full bg-[#153F34] text-white flex items-center justify-center text-xs font-bold">
            {initials}
          </div>
          <div className="hidden sm:block text-left leading-tight">
            <p className="text-xs font-bold text-[#25332F]">{studentName || 'User'}</p>
            <p className="text-[11px] font-medium text-[#7A8984] capitalize">
              {userRole || 'Student'}
            </p>
          </div>
          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              className="ml-1 px-2.5 py-1 rounded-md border border-light-outline-variant text-xs font-semibold text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-primary transition-colors cursor-pointer"
            >
              Sign Out
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
