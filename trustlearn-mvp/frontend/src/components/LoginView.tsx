import React, { useRef, useState } from 'react';

interface LoginViewProps {
  onLogin: (username: string, password: string) => Promise<void>;
  sessionNotice?: string | null;
}

export const LoginView: React.FC<LoginViewProps> = ({ onLogin, sessionNotice = null }) => {
  const [username, setUsername] = useState<string>('');
  const [password, setPassword] = useState<string>('');
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [tilt, setTilt] = useState<{ rx: number; ry: number; px: number; py: number }>({
    rx: 0,
    ry: 0,
    px: 0,
    py: 0,
  });
  const stageRef = useRef<HTMLDivElement | null>(null);

  const handleStageMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = stageRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / rect.width - 0.5;
    const ny = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({
      rx: Number((-ny * 9).toFixed(2)),
      ry: Number((nx * 11).toFixed(2)),
      px: Number((nx * 16).toFixed(1)),
      py: Number((ny * 14).toFixed(1)),
    });
  };

  const handleStageMouseLeave = () => {
    setTilt({ rx: 0, ry: 0, px: 0, py: 0 });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;

    const trimmedUser = username.trim();
    if (!trimmedUser || !password) {
      setErrorMessage('Please enter both your username (or email) and password.');
      return;
    }

    setSubmitting(true);
    setErrorMessage(null);
    try {
      await onLogin(trimmedUser, password);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Unable to sign in. Please check your credentials.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen w-full overflow-x-hidden bg-[#F5F7FB] tl-login-grid-bg flex flex-col lg:flex-row">
      {/* LEFT SIDE — 3D Animated Educational Technology Composition */}
      <section
        ref={stageRef}
        onMouseMove={handleStageMouseMove}
        onMouseLeave={handleStageMouseLeave}
        aria-label="TrustLearn visual showcase"
        className="hidden md:flex lg:w-[58%] xl:w-[60%] relative flex-col justify-between p-8 lg:p-12 xl:p-16 overflow-hidden select-none"
      >
        {/* Ambient blurred depth orbs */}
        <div
          aria-hidden="true"
          className="tl-3d-pulse pointer-events-none absolute -top-20 -left-16 w-80 h-80 rounded-full bg-[#5948D6]/18 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="tl-3d-pulse pointer-events-none absolute bottom-6 right-8 w-72 h-72 rounded-full bg-[#07545B]/16 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-1/3 w-52 h-52 rounded-full bg-[#F5D94E]/20 blur-3xl"
        />

        {/* Top Brand Identity */}
        <div className="relative z-10 flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-[#5948D6] to-[#07545B] flex items-center justify-center text-white shadow-lg shadow-[#5948D6]/25">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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
          <div>
            <p className="font-extrabold text-xl tracking-tight text-[#18212B] leading-tight">
              TrustLearn <span className="text-[#5948D6]">AI</span>
            </p>
            <p className="text-xs font-medium text-[#7B8492]">
              Learn smarter. Trust what you learn.
            </p>
          </div>
        </div>

        {/* Center 3D Parallax Composition */}
        <div className="tl-login-stage relative z-10 flex-1 flex items-center justify-center py-8 lg:py-4">
          <div
            className="tl-login-scene relative w-full max-w-[490px] h-[340px] lg:h-[400px]"
            style={{
              transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
            }}
          >
            {/* Subtle Neural Network SVG Connecting Nodes */}
            <svg
              aria-hidden="true"
              viewBox="0 0 490 400"
              className="absolute inset-0 w-full h-full pointer-events-none"
            >
              <defs>
                <linearGradient id="tl-edge-grad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#5948D6" stopOpacity="0.35" />
                  <stop offset="100%" stopColor="#07545B" stopOpacity="0.3" />
                </linearGradient>
              </defs>
              <path
                d="M110 105 Q245 55 375 115"
                stroke="url(#tl-edge-grad)"
                strokeWidth="2"
                strokeDasharray="6 6"
                fill="none"
              />
              <path
                d="M110 105 L245 205 L375 115"
                stroke="url(#tl-edge-grad)"
                strokeWidth="1.6"
                fill="none"
              />
              <path
                d="M105 285 L245 205 L385 278"
                stroke="url(#tl-edge-grad)"
                strokeWidth="1.6"
                fill="none"
              />
              <path
                d="M105 285 Q245 345 385 278"
                stroke="url(#tl-edge-grad)"
                strokeWidth="2"
                strokeDasharray="6 6"
                fill="none"
              />
              <circle cx="110" cy="105" r="5" fill="#5948D6" fillOpacity="0.5" />
              <circle cx="375" cy="115" r="5" fill="#07545B" fillOpacity="0.5" />
              <circle cx="105" cy="285" r="5" fill="#F5D94E" />
              <circle cx="385" cy="278" r="5" fill="#5948D6" fillOpacity="0.55" />
            </svg>

            {/* Rotating 3D Orbital Ring */}
            <div
              aria-hidden="true"
              className="tl-3d-orbit pointer-events-none absolute top-1/2 left-1/2 -mt-[145px] -ml-[145px] w-[290px] h-[290px] rounded-full border border-dashed border-[#5948D6]/25"
            >
              <span className="absolute -top-2 left-1/2 -ml-2 w-4 h-4 rounded-full bg-[#F5D94E] shadow-md shadow-[#F5D94E]/50" />
              <span className="absolute bottom-6 -left-1.5 w-3 h-3 rounded-full bg-[#07545B]/75 shadow-sm" />
              <span className="absolute top-1/2 -right-2 w-3.5 h-3.5 rounded-full bg-[#5948D6]/80 shadow-sm" />
            </div>

            {/* Central Elevated 3D Knowledge Deck Card */}
            <div
              className="tl-3d-float-mid absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[250px] lg:w-[276px] rounded-3xl bg-white/95 border border-white p-5 shadow-[0_26px_55px_rgba(24,33,43,0.14),0_6px_18px_rgba(89,72,214,0.12)]"
              style={{
                marginLeft: `${tilt.px * 0.4}px`,
                marginTop: `${tilt.py * 0.4}px`,
              }}
            >
              <div className="flex items-center justify-between mb-4">
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EFEDFC] text-[#5948D6] text-[10.5px] font-bold">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#5948D6]" />
                  Verified Knowledge
                </span>
                <span className="material-symbols-outlined text-[20px] text-[#07545B]" aria-hidden="true">
                  auto_stories
                </span>
              </div>

              {/* Layered isometric book stack mini-illustration */}
              <div className="flex justify-center mb-4">
                <svg width="132" height="82" viewBox="0 0 132 82" fill="none" aria-hidden="true">
                  <rect x="16" y="54" width="100" height="16" rx="5" fill="#EFEDFC" stroke="#5948D6" strokeOpacity="0.2" />
                  <rect x="24" y="38" width="84" height="16" rx="5" fill="#F5D94E" />
                  <rect x="34" y="44" width="40" height="4" rx="2" fill="#18212B" fillOpacity="0.18" />
                  <polygon points="66,4 106,20 66,36 26,20" fill="#5948D6" />
                  <polygon points="66,9 95,20 66,31 37,20" fill="#7667E4" />
                  <path d="M46,27 V36 C46,41 86,41 86,36 V27" fill="#07545B" />
                  <line x1="106" y1="20" x2="106" y2="42" stroke="#F5D94E" strokeWidth="2.8" strokeLinecap="round" />
                  <circle cx="106" cy="44" r="3.5" fill="#F5D94E" />
                </svg>
              </div>

              <p className="text-sm font-extrabold text-[#18212B] leading-snug">
                Adaptive CS Curriculum
              </p>
              <p className="text-[11.5px] text-[#7B8492] mt-1">
                Evidence-checked claims &amp; mastery-aligned recommendations
              </p>

              <div className="mt-3.5 pt-3 border-t border-[#E3E8F0] flex items-center justify-between">
                <span className="text-[11px] font-semibold text-[#7B8492]">Verification Engine</span>
                <span className="font-mono text-[11px] font-bold text-[#07545B] bg-[#E6F3F4] px-2 py-0.5 rounded-full">
                  Active
                </span>
              </div>
            </div>

            {/* Floating Satellite Card — Top Left: AI Claim Guard */}
            <div
              className="tl-3d-float-slow absolute top-5 left-2 lg:left-0 w-[178px] rounded-2xl bg-white/92 backdrop-blur-md border border-[#E3E8F0] p-3.5 shadow-[0_16px_34px_rgba(24,33,43,0.1)]"
              style={{
                marginLeft: `${tilt.px * -0.55}px`,
                marginTop: `${tilt.py * -0.45}px`,
              }}
            >
              <div className="flex items-center gap-2.5">
                <span className="w-8 h-8 rounded-xl bg-[#E6F3F4] text-[#07545B] flex items-center justify-center material-symbols-outlined text-[18px] shrink-0">
                  verified_user
                </span>
                <div>
                  <p className="text-[11.5px] font-bold text-[#18212B]">Fact-Checked AI</p>
                  <p className="text-[10px] text-[#7B8492]">Evidence-backed spans</p>
                </div>
              </div>
            </div>

            {/* Floating Satellite Card — Top Right: Neural Nodes */}
            <div
              className="tl-3d-float-reverse absolute top-10 right-0 lg:-right-2 w-[166px] rounded-2xl bg-gradient-to-br from-[#5948D6] to-[#3B2EA3] text-white p-3.5 shadow-[0_16px_36px_rgba(89,72,214,0.3)]"
              style={{
                marginLeft: `${tilt.px * 0.65}px`,
                marginTop: `${tilt.py * -0.35}px`,
              }}
            >
              <div className="flex items-center gap-2.5">
                <span className="w-8 h-8 rounded-xl bg-white/15 flex items-center justify-center material-symbols-outlined text-[18px] text-[#F5D94E] shrink-0">
                  hub
                </span>
                <div>
                  <p className="text-[11.5px] font-bold">Adaptive DAG</p>
                  <p className="text-[10px] text-white/75">Prerequisite-aware</p>
                </div>
              </div>
            </div>

            {/* Floating Satellite Card — Bottom Left: Trust Badge */}
            <div
              className="tl-3d-float-reverse absolute bottom-6 left-4 lg:left-2 w-[184px] rounded-2xl bg-white/92 backdrop-blur-md border border-[#E3E8F0] p-3.5 shadow-[0_16px_34px_rgba(24,33,43,0.1)]"
              style={{
                marginLeft: `${tilt.px * -0.4}px`,
                marginTop: `${tilt.py * 0.55}px`,
              }}
            >
              <div className="flex items-center gap-2.5">
                <span className="w-8 h-8 rounded-xl bg-[#FEF9DB] text-[#6B5600] flex items-center justify-center material-symbols-outlined text-[18px] shrink-0">
                  school
                </span>
                <div>
                  <p className="text-[11.5px] font-bold text-[#18212B]">Mastery Tracking</p>
                  <p className="text-[10px] text-[#7B8492]">Server-graded quizzes</p>
                </div>
              </div>
            </div>

            {/* Floating Satellite Card — Bottom Right: Real-time Safety */}
            <div
              className="tl-3d-float-slow absolute bottom-8 right-2 lg:right-0 w-[168px] rounded-2xl bg-white/92 backdrop-blur-md border border-[#E3E8F0] p-3 shadow-[0_16px_34px_rgba(24,33,43,0.1)]"
              style={{
                marginLeft: `${tilt.px * 0.5}px`,
                marginTop: `${tilt.py * 0.6}px`,
              }}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-[10.5px] font-bold text-[#18212B]">Safety Ranking</span>
                <span className="material-symbols-outlined text-[16px] text-[#5948D6]" aria-hidden="true">
                  shield
                </span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-[#EFEDFC] overflow-hidden">
                <div className="h-full w-4/5 rounded-full bg-gradient-to-r from-[#5948D6] to-[#07545B]" />
              </div>
            </div>
          </div>
        </div>

        {/* Bottom Copy */}
        <div className="relative z-10 max-w-lg">
          <h2 className="text-2xl lg:text-[28px] font-extrabold tracking-tight text-[#18212B] leading-snug">
            Personalized learning, verified for accuracy.
          </h2>
          <p className="text-sm text-[#7B8492] mt-2 leading-relaxed">
            Combine adaptive mastery paths with real-time factual claim verification in one calm,
            trust-first workspace.
          </p>
        </div>
      </section>

      {/* RIGHT SIDE — Vertically Centered Elevated Glass Login Card */}
      <main className="flex-1 flex flex-col items-center justify-center p-5 sm:p-8 lg:p-12 xl:p-16">
        <div className="w-full max-w-[430px] space-y-5">
          {/* Compact Brand Header (visible on mobile where 3D panel hides) */}
          <div className="flex md:hidden items-center justify-center gap-3 pb-1">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#5948D6] to-[#07545B] flex items-center justify-center text-white shadow-md shadow-[#5948D6]/25">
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
            <div>
              <p className="font-extrabold text-xl tracking-tight text-[#18212B] leading-tight">
                TrustLearn <span className="text-[#5948D6]">AI</span>
              </p>
              <p className="text-xs text-[#7B8492] font-medium">
                Learn smarter. Trust what you learn.
              </p>
            </div>
          </div>

          <div className="tl-login-glass rounded-3xl border border-white/90 p-7 sm:p-9 space-y-6">
            {/* Card Header */}
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EFEDFC] border border-[#DDD8FA] text-[#5948D6] text-[11px] font-bold mb-1">
                <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                  lock
                </span>
                <span>Secure Sign In</span>
              </div>
              <h1 className="text-2xl font-extrabold tracking-tight text-[#18212B]">
                Welcome to Trust<span className="text-[#5948D6]">Learn</span>
              </h1>
              <p className="text-sm text-[#7B8492]">
                Learn smarter. Trust what you learn.
              </p>
            </div>

            {sessionNotice && (
              <div className="p-3.5 bg-[#FEF9DB] border border-[#F5D94E] rounded-2xl text-xs text-[#6B5600] font-medium flex items-start gap-2">
                <span className="material-symbols-outlined text-[16px] shrink-0 mt-0.5" aria-hidden="true">
                  info
                </span>
                <span>{sessionNotice}</span>
              </div>
            )}

            {errorMessage && (
              <div
                role="alert"
                className="p-3.5 bg-[#FEE4E2] border border-[#FECDCA] rounded-2xl text-xs text-[#B42318] font-medium flex items-start gap-2"
              >
                <span className="material-symbols-outlined text-[16px] shrink-0 mt-0.5" aria-hidden="true">
                  error
                </span>
                <span>{errorMessage}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label
                  htmlFor="login-username"
                  className="block text-xs font-bold text-[#18212B] mb-1.5"
                >
                  Username or Email
                </label>
                <div className="relative">
                  <span
                    aria-hidden="true"
                    className="material-symbols-outlined text-[19px] text-[#7B8492] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  >
                    person
                  </span>
                  <input
                    id="login-username"
                    type="text"
                    autoComplete="username"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="e.g. stu001 or admin01"
                    className="w-full text-sm pl-11 pr-4 py-3 bg-[#F5F7FB] border border-[#E3E8F0] rounded-xl text-[#18212B] placeholder:text-[#7B8492]/80 focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#5948D6]/12 focus:border-[#5948D6] transition-all"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="login-password"
                  className="block text-xs font-bold text-[#18212B] mb-1.5"
                >
                  Password
                </label>
                <div className="relative">
                  <span
                    aria-hidden="true"
                    className="material-symbols-outlined text-[19px] text-[#7B8492] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  >
                    key
                  </span>
                  <input
                    id="login-password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="w-full text-sm pl-11 pr-11 py-3 bg-[#F5F7FB] border border-[#E3E8F0] rounded-xl text-[#18212B] placeholder:text-[#7B8492]/80 focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#5948D6]/12 focus:border-[#5948D6] transition-all"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#7B8492] hover:text-[#5948D6] transition-colors p-1 rounded-lg cursor-pointer"
                  >
                    <span className="material-symbols-outlined text-[19px]" aria-hidden="true">
                      {showPassword ? 'visibility_off' : 'visibility'}
                    </span>
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="group w-full py-3.5 mt-1 bg-gradient-to-r from-[#5948D6] to-[#07545B] hover:from-[#4938C0] hover:to-[#06464C] disabled:opacity-60 text-white rounded-xl text-sm font-bold shadow-lg shadow-[#5948D6]/25 hover:shadow-xl hover:shadow-[#5948D6]/30 hover:-translate-y-0.5 active:translate-y-0 transition-all duration-200 cursor-pointer flex items-center justify-center gap-2"
              >
                {submitting ? (
                  <>
                    <span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
                    <span>Signing in...</span>
                  </>
                ) : (
                  <>
                    <span>Sign In</span>
                    <span
                      className="material-symbols-outlined text-[18px] transition-transform duration-200 group-hover:translate-x-0.5"
                      aria-hidden="true"
                    >
                      arrow_forward
                    </span>
                  </>
                )}
              </button>
            </form>

            {/* Footer security reassurance */}
            <div className="pt-4 border-t border-[#E3E8F0] flex items-center justify-center gap-2 text-[11.5px] text-[#7B8492]">
              <span className="material-symbols-outlined text-[15px] text-[#07545B]" aria-hidden="true">
                verified_user
              </span>
              <span>Protected with HttpOnly sessions &amp; CSRF security</span>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
