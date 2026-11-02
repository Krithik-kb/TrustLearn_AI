import React, { useState } from 'react';
import { pingBackendHealth } from '../services/api';

interface SettingsViewProps {
  studentId: string;
  studentName: string;
  onSelectStudent: (studentId: string) => void;
  availableStudents?: Array<{ id: string; name: string }>;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  studentId,
  studentName,
  onSelectStudent,
  availableStudents = [
    { id: 'STU_001', name: 'Aarav Sharma' },
    { id: 'STU_002', name: 'Ananya Verma' },
    { id: 'STU_003', name: 'Rohan Gupta' },
    { id: 'STU_004', name: 'Priya Patel' },
    { id: 'STU_005', name: 'Aditya Kumar' },
  ],
}) => {
  const [apiBaseUrl, setApiBaseUrl] = useState<string>(
    import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
  );
  const [pingStatus, setPingStatus] = useState<string | null>(null);
  const [pinging, setPinging] = useState<boolean>(false);

  const handlePing = async () => {
    setPinging(true);
    setPingStatus('Pinging /api/v1/health...');
    try {
      const res = await pingBackendHealth();
      setPingStatus(`✓ 200 OK (GET /health latency: ${res.latencyMs}ms) • Status: ${res.status}`);
    } catch {
      setPingStatus('✕ 503 Service Unavailable (Backend unreachable)');
    } finally {
      setPinging(false);
    }
  };

  return (
    <div className="tab-page p-6 space-y-6" id="tab-settings">
      <div>
        <h2 className="text-2xl font-extrabold text-slate-800">System Settings &amp; API Configuration</h2>
        <p className="text-sm text-slate-500">
          Manage student environment variables, backend diagnostic endpoints, and telemetry preferences.
        </p>
      </div>

      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 card-shadow max-w-2xl space-y-5">
        <div>
          <label className="block text-xs font-bold uppercase text-slate-500 mb-1.5">
            Backend API Base URL (VITE_API_BASE_URL)
          </label>
          <input
            type="text"
            value={apiBaseUrl}
            onChange={(e) => setApiBaseUrl(e.target.value)}
            className="w-full text-sm p-3 border border-slate-200 rounded-xl font-mono focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div>
          <label className="block text-xs font-bold uppercase text-slate-500 mb-1.5">
            Selected Student Context ID: <span className="text-slate-800 font-bold">{studentName}</span>
          </label>
          <div className="flex gap-2">
            <select
              value={studentId}
              onChange={(e) => onSelectStudent(e.target.value)}
              className="w-full text-sm p-3 border border-slate-200 rounded-xl bg-slate-50 text-slate-700 font-mono focus:ring-2 focus:ring-blue-500 cursor-pointer"
            >
              {availableStudents.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.id} ({st.name})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="pt-2 flex flex-wrap items-center gap-3">
          <button
            onClick={handlePing}
            disabled={pinging}
            className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold transition-all shadow-sm cursor-pointer disabled:opacity-50"
          >
            {pinging ? 'Pinging...' : 'Ping Backend Health (GET /api/v1/health)'}
          </button>
          {pingStatus && (
            <span
              className={`text-xs font-semibold ${
                pingStatus.startsWith('✓')
                  ? 'text-emerald-600'
                  : pingStatus.startsWith('✕')
                  ? 'text-rose-600'
                  : 'text-slate-500'
              }`}
            >
              {pingStatus}
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
