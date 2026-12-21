import React, { useState } from 'react';
import type { UserRole } from '../types/api';

export type NavTab =
  | 'home'
  | 'learning'
  | 'recommendations'
  | 'assessments'
  | 'assistant'
  | 'verify'
  | 'performance'
  | 'settings'
  | 'students';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  userRole?: UserRole;
  studentName?: string;
  studentMeta?: string;
  overallScore?: number | null;
}

interface NavItemConfig {
  id: NavTab;
  domId: string;
  label: string;
  icon: string;
  badge?: string;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onSelectTab,
  userRole,
  studentName = '',
  studentMeta = '',
  overallScore = null,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const initials = studentName
    ? studentName
        .split(' ')
        .filter(Boolean)
        .map((part) => part[0])
        .slice(0, 2)
        .join('')
        .toUpperCase()
    : 'TL';

  const handleNav = (tab: NavTab) => {
    onSelectTab(tab);
    setMobileOpen(false);
  };

  const mainItems: NavItemConfig[] = [
    { id: 'home', domId: 'nav-home', label: 'Dashboard', icon: 'grid_view' },
    { id: 'learning', domId: 'nav-learning', label: 'My Learning', icon: 'menu_book' },
    { id: 'recommendations', domId: 'nav-recommendations', label: 'Learning Path', icon: 'auto_awesome' },
    { id: 'assessments', domId: 'nav-assessments', label: 'Practice & Assessments', icon: 'quiz' },
  ];

  const trustItems: NavItemConfig[] = [
    { id: 'verify', domId: 'nav-verify', label: 'Verify Content', icon: 'verified_user', badge: 'AI' },
  ];

  const insightsItems: NavItemConfig[] = [
    { id: 'performance', domId: 'nav-performance', label: 'My Progress', icon: 'bar_chart' },
    ...(userRole === 'admin'
      ? [{ id: 'students' as NavTab, domId: 'nav-students', label: 'Student Directory', icon: 'group' }]
      : []),
  ];

  const accountItems: NavItemConfig[] = [
    { id: 'settings', domId: 'nav-settings', label: 'Profile & Settings', icon: 'settings' },
  ];

  const renderSection = (title: string, items: NavItemConfig[]) => (
    <div className="flex flex-col gap-1">
      {!collapsed ? (
        <p className="px-3 pt-2.5 pb-1 text-[10.5px] font-bold uppercase tracking-wider text-[#7B8492]">
          {title}
        </p>
      ) : (
        <div className="my-1.5 border-t border-[#E3E8F0]" aria-hidden="true" />
      )}
      {items.map((item) => {
        const isActive = activeTab === item.id;
        return (
          <button
            key={item.id}
            id={item.domId}
            type="button"
            title={collapsed ? item.label : undefined}
            aria-label={item.label}
            onClick={() => handleNav(item.id)}
            className={`nav-btn w-full flex items-center ${
              collapsed ? 'justify-center px-2' : 'justify-between px-3.5'
            } py-2.5 rounded-xl text-[13.5px] font-semibold text-left transition-all duration-150 cursor-pointer ${
              isActive
                ? 'bg-[#5948D6] text-white shadow-sm shadow-[#5948D6]/25'
                : 'text-[#18212B] hover:bg-[#EFEDFC] hover:text-[#5948D6]'
            }`}
          >
            <span className="flex items-center gap-3 min-w-0">
              <span
                className={`material-symbols-outlined text-[20px] shrink-0 transition-colors ${
                  isActive ? 'text-[#F5D94E]' : 'text-[#7B8492]'
                }`}
                aria-hidden="true"
              >
                {item.icon}
              </span>
              {!collapsed && <span className="truncate">{item.label}</span>}
            </span>
            {!collapsed && item.badge && (
              <span
                className={`px-2 py-0.5 rounded-full text-[10.5px] font-bold shrink-0 ${
                  isActive
                    ? 'bg-white/20 text-white'
                    : 'bg-[#EFEDFC] text-[#5948D6] border border-[#DDD8FA]'
                }`}
              >
                {item.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );

  return (
    <>
      {/* Mobile Sidebar Trigger */}
      <div className="lg:hidden fixed bottom-4 left-4 z-40">
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Open navigation menu"
          className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-[#5948D6] text-white shadow-lg shadow-[#5948D6]/30 hover:bg-[#4938C0] transition-colors cursor-pointer"
        >
          <span className="material-symbols-outlined text-[22px]">menu</span>
        </button>
      </div>

      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-[#18212B]/35 backdrop-blur-[1px] z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        id="app-sidebar"
        className={`fixed lg:sticky top-0 left-0 z-40 ${
          collapsed ? 'w-[78px]' : 'w-[264px]'
        } min-h-screen bg-white border-r border-[#E3E8F0] flex flex-col justify-between p-4 transform ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        } lg:translate-x-0 transition-all duration-200 shrink-0`}
      >
        <div className="flex flex-col gap-3">
          {/* Brand Header + Collapse Toggle */}
          <div className="flex items-center justify-between gap-2 px-1 py-1.5">
            <div
              onClick={() => handleNav(userRole === 'admin' ? 'students' : 'home')}
              className="flex items-center gap-3 min-w-0 cursor-pointer"
            >
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#5948D6] to-[#07545B] text-white flex items-center justify-center shrink-0 shadow-sm shadow-[#5948D6]/25">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path
                    d="M4 6.5C4 5.67157 4.67157 5 5.5 5H11V19H5.5C4.67157 19 4 18.3284 4 17.5V6.5Z"
                    fill="#FFFFFF"
                    fillOpacity="0.92"
                  />
                  <path
                    d="M20 6.5C20 5.67157 19.3284 5 18.5 5H13V19H18.5C19.3284 19 20 18.3284 20 17.5V6.5Z"
                    fill="#EFEDFC"
                    fillOpacity="0.88"
                  />
                  <path
                    d="M9.5 11.5L11.5 13.5L15.2 9.3"
                    stroke="#F5D94E"
                    strokeWidth="2.3"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </div>
              {!collapsed && (
                <div className="flex flex-col min-w-0">
                  <span className="font-extrabold text-[17px] tracking-tight text-[#18212B] leading-tight">
                    TrustLearn <span className="text-[#5948D6]">AI</span>
                  </span>
                  <span className="text-[11px] font-medium text-[#7B8492] truncate">
                    Verified Adaptive Learning
                  </span>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => setCollapsed((prev) => !prev)}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              className="hidden lg:inline-flex items-center justify-center w-8 h-8 rounded-lg text-[#7B8492] hover:bg-[#EFEDFC] hover:text-[#5948D6] transition-colors cursor-pointer shrink-0"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {collapsed ? 'chevron_right' : 'chevron_left'}
              </span>
            </button>
          </div>

          {/* Grouped Navigation */}
          <nav aria-label="Primary Navigation" className="flex flex-col gap-1.5" data-purpose="sidebar-menu">
            {renderSection('Main', mainItems)}
            {renderSection('Trust & Verification', trustItems)}
            {renderSection('Insights', insightsItems)}
            {renderSection('Account', accountItems)}
          </nav>
        </div>

        {/* Bottom Student Profile Summary Card */}
        <div
          className={`mt-6 bg-[#F5F7FB] rounded-2xl border border-[#E3E8F0] ${
            collapsed ? 'p-2.5 items-center' : 'p-3.5'
          } flex flex-col gap-2.5`}
        >
          <div className={`flex items-center ${collapsed ? 'justify-center' : 'gap-3'}`}>
            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-[#5948D6] to-[#07545B] text-white flex items-center justify-center text-xs font-bold shrink-0 ring-2 ring-[#F5D94E]/60">
              {initials}
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <p className="text-[13px] font-bold text-[#18212B] truncate">
                  {studentName || 'TrustLearn User'}
                </p>
                <p className="text-[11px] font-medium text-[#7B8492] truncate capitalize">
                  {studentMeta || (userRole === 'admin' ? 'Administrator' : 'Student')}
                </p>
              </div>
            )}
          </div>
          {!collapsed && (
            <div className="flex items-center justify-between pt-2 border-t border-[#E3E8F0]">
              <span className="text-[11px] font-semibold text-[#7B8492]">Mastery Score</span>
              <span className="font-mono text-xs font-bold text-[#07545B] bg-[#E6F3F4] border border-[#CBE4E6] px-2 py-0.5 rounded-full tabular-nums">
                {overallScore !== null && overallScore > 0 ? `${overallScore}%` : '—'}
              </span>
            </div>
          )}
        </div>
      </aside>
    </>
  );
};
