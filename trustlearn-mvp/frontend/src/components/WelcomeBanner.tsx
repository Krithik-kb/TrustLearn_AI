import React from 'react';

interface WelcomeBannerProps {
  studentName: string;
  programmingExperience?: string;
  learningPreference?: string;
  joinedDate?: string;
}

export const WelcomeBanner: React.FC<WelcomeBannerProps> = ({
  studentName,
  programmingExperience = 'Intermediate',
  learningPreference = 'Master Core Concepts',
  joinedDate = 'Apr 2025',
}) => {
  // Format experience string nicely (e.g. "intermediate" -> "Intermediate")
  const formattedExp =
    programmingExperience.charAt(0).toUpperCase() + programmingExperience.slice(1);

  // Format preference
  const formattedPref =
    learningPreference === 'visual'
      ? 'Visual Learning'
      : learningPreference === 'textual'
      ? 'Textual Deep Dives'
      : learningPreference === 'practice-oriented' || learningPreference === 'interactive'
      ? 'Interactive Practice'
      : learningPreference;

  return (
    <section
      className="bg-white rounded-2xl p-6 border border-[#e8edf5] card-shadow flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6"
      data-purpose="welcome-banner"
    >
      <div className="flex items-center gap-5">
        {/* Student Avatar Illustration (Exact Blue hoodie character SVG representation from Stitch) */}
        <div className="relative w-16 h-16 rounded-full bg-gradient-to-tr from-blue-100 to-indigo-100 border-2 border-blue-200 flex items-center justify-center shrink-0 overflow-hidden shadow-inner">
          <svg className="w-12 h-12 text-blue-600 translate-y-1.5" fill="currentColor" viewBox="0 0 24 24">
            <path
              clipRule="evenodd"
              d="M18.685 19.097A9.723 9.723 0 0021.75 12c0-5.385-4.365-9.75-9.75-9.75S2.25 6.615 2.25 12a9.723 9.723 0 003.065 7.097A9.716 9.716 0 0012 21.75a9.716 9.716 0 006.685-2.653zm-12.54-1.285A7.486 7.486 0 0112 15a7.486 7.486 0 015.855 2.812A8.224 8.224 0 0112 20.25a8.224 8.224 0 01-5.855-2.438zM15.75 9a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0z"
              fillRule="evenodd"
            />
          </svg>
        </div>

        <div className="space-y-1.5">
          <h1 className="text-xl sm:text-2xl font-bold text-slate-800 tracking-tight">
            Welcome back, {studentName}!
          </h1>
          <p className="text-xs sm:text-sm text-slate-500">
            Here's a quick look at your learning progress and performance.
          </p>

          {/* Metadata tags: Class, Learning Goal, Joined */}
          <div className="flex flex-wrap items-center gap-3 pt-2 text-xs">
            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-lg text-slate-600">
              <span className="w-5 h-5 rounded-full bg-blue-100 text-blue-600 flex items-center justify-center shrink-0">
                <svg className="w-3 h-3" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M12 14l9-5-9-5-9 5 9 5z" />
                  <path d="M12 14l6.16-3.422a12.083 12.083 0 01.665 6.479A11.952 11.952 0 0012 20.055a11.952 11.952 0 00-6.824-2.998 12.078 12.078 0 01.665-6.479L12 14z" />
                </svg>
              </span>
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-semibold leading-none">Class</div>
                <div className="font-bold text-slate-700">{formattedExp}</div>
              </div>
            </div>

            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-lg text-slate-600">
              <span className="w-5 h-5 rounded-full bg-blue-100 text-blue-600 flex items-center justify-center shrink-0">
                <svg className="w-3 h-3" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M13 10V3L4 14h7v7l9-11h-7z" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-semibold leading-none">Learning Goal</div>
                <div className="font-bold text-slate-700">{formattedPref}</div>
              </div>
            </div>

            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-lg text-slate-600">
              <span className="w-5 h-5 rounded-full bg-blue-100 text-blue-600 flex items-center justify-center shrink-0">
                <svg className="w-3 h-3" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-semibold leading-none">Joined</div>
                <div className="font-bold text-slate-700">{joinedDate}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Right: Motivational Quote Box with Leaf Icon */}
      <div className="w-full lg:w-80 bg-gradient-to-br from-slate-50 to-blue-50/40 border border-slate-200/80 rounded-2xl p-4 flex items-center gap-3.5 shadow-sm">
        <div className="w-10 h-10 rounded-xl bg-emerald-100 text-emerald-600 flex items-center justify-center shrink-0 shadow-sm">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
            <path d="M20.24 12.24a6 6 0 0 0-8.49-8.49L5 10.5V19h8.5z" strokeLinecap="round" strokeLinejoin="round" />
            <line x1="16" x2="2" y1="8" y2="22" />
          </svg>
        </div>
        <p className="text-xs italic text-slate-600 font-medium leading-relaxed">
          &quot;Progress isn&apos;t about being perfect, it&apos;s about being better than yesterday.&quot;
        </p>
      </div>
    </section>
  );
};
