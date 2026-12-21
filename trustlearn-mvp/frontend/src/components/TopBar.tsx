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

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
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
  onNotificationClick,
  onLogout,
}) => {
  const firstName = studentName ? studentName.split(' ')[0] : 'Learner';
  const initials = studentName
    ? studentName
        .split(' ')
        .filter(Boolean)
        .map((n) => n[0])
        .slice(0, 2)
        .join('')
        .toUpperCase()
    : 'TL';

  const formattedDate = new Date().toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  });

  return (
    <header className="sticky top-0 z-20 min-h-[68px] bg-white/95 backdrop-blur-sm border-b border-[#E3E8F0] px-4 lg:px-7 py-2.5 flex items-center justify-between gap-4">
      {/* Greeting + Search */}
      <div className="flex items-center gap-5 flex-1 min-w-0">
        <div className="hidden xl:block shrink-0">
          <p className="text-[15px] font-bold text-[#18212B] leading-tight">
            {getGreeting()}, {firstName}!
          </p>
          <p className="text-[11.5px] font-medium text-[#7B8492]">{formattedDate}</p>
        </div>

        <div className="relative flex-1 max-w-md min-w-0">
          <span
            aria-hidden="true"
            className="material-symbols-outlined text-[#7B8492] text-[19px] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
          >
            search
          </span>
          <input
            type="search"
            value={searchTerm}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search courses, topics, or verified claims..."
            className="w-full pl-10 pr-4 py-2 rounded-full bg-[#F5F7FB] border border-[#E3E8F0] text-[#18212B] text-sm placeholder:text-[#7B8492] focus:bg-white focus:border-[#5948D6] focus:ring-2 focus:ring-[#5948D6]/15 focus:outline-none transition-all"
          />
        </div>
      </div>

      {/* Right Actions */}
      <div className="flex items-center gap-2.5 shrink-0">
        {/* Admin-only Student Switcher Dropdown */}
        {userRole === 'admin' && onSelectStudent && availableStudents.length > 0 && (
          <div className="hidden xl:flex items-center">
            <select
              value={studentId}
              onChange={(e) => onSelectStudent(e.target.value)}
              className="text-xs font-semibold bg-[#F5F7FB] border border-[#E3E8F0] text-[#18212B] rounded-lg px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-[#5948D6]/20 cursor-pointer"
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

        {/* Admin-only API Connection Pill (never shown to student role) */}
        {userRole === 'admin' && (
          <div
            className={`hidden md:flex items-center gap-2 px-3 py-1.5 border rounded-full text-xs font-semibold ${
              isConnected
                ? 'bg-[#E6F4F0] border-[#BCE0D6] text-[#07545B]'
                : 'bg-[#FEE4E2] border-[#FECDCA] text-[#B42318]'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${isConnected ? 'bg-[#0E7C66] animate-pulse' : 'bg-[#B42318]'}`}
            />
            <span>{isConnected ? 'TrustEngine API v1: Online' : 'TrustEngine API: Offline'}</span>
          </div>
        )}

        {/* Date pill (tablet) */}
        <span className="hidden md:inline-flex xl:hidden items-center px-2.5 py-1 rounded-full bg-[#F5F7FB] border border-[#E3E8F0] text-[11px] font-medium text-[#7B8492]">
          {formattedDate}
        </span>

        {/* Notification Icon */}
        <button
          type="button"
          onClick={onNotificationClick}
          aria-label="Notifications"
          title="Notifications"
          className="hidden sm:inline-flex relative items-center justify-center w-9 h-9 rounded-full bg-[#F5F7FB] border border-[#E3E8F0] text-[#7B8492] hover:text-[#5948D6] hover:bg-[#EFEDFC] transition-colors cursor-pointer"
        >
          <span className="material-symbols-outlined text-[19px]" aria-hidden="true">
            notifications
          </span>
        </button>

        {/* User Profile Pill */}
        <div className="inline-flex items-center gap-2.5 pl-1.5 pr-2.5 py-1 rounded-full bg-[#F5F7FB] border border-[#E3E8F0]">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-[#5948D6] to-[#07545B] text-white flex items-center justify-center text-xs font-bold">
            {initials}
          </div>
          <div className="hidden sm:block text-left leading-tight">
            <p className="text-xs font-bold text-[#18212B]">{studentName || 'User'}</p>
            <p className="text-[11px] font-medium text-[#7B8492] capitalize">
              {userRole || 'Student'}
            </p>
          </div>
          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              className="ml-1 px-2.5 py-1 rounded-lg border border-[#E3E8F0] bg-white text-xs font-semibold text-[#18212B] hover:bg-[#EFEDFC] hover:text-[#5948D6] hover:border-[#DDD8FA] transition-colors cursor-pointer"
            >
              Sign Out
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
