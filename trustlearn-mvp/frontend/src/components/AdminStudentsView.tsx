import React from 'react';
import type { StudentSummaryV1 } from '../types/api';

interface AdminStudentsViewProps {
  students: StudentSummaryV1[];
  total: number;
  loading: boolean;
  error: string | null;
  selectedStudentId: string | null;
  onRetry: () => void;
  onInspectStudent: (studentId: string) => void;
}

export const AdminStudentsView: React.FC<AdminStudentsViewProps> = ({
  students,
  total,
  loading,
  error,
  selectedStudentId,
  onRetry,
  onInspectStudent,
}) => {
  return (
    <div className="tab-page p-6 space-y-6" id="tab-admin-students">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-800">Student Directory (Admin)</h2>
          <p className="text-sm text-slate-500">
            Administrative view of enrolled student profiles ({total} total)
          </p>
        </div>
      </div>

      {loading ? (
        <div className="p-12 text-center bg-white rounded-2xl border border-slate-200/80 card-shadow">
          <div className="inline-block w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mb-3" />
          <p className="text-sm font-semibold text-slate-600">Loading student directory...</p>
        </div>
      ) : error ? (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700 text-sm space-y-3">
          <div>
            <h4 className="font-bold mb-1">Unable to Load Student Directory</h4>
            <p>{error}</p>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-bold cursor-pointer"
          >
            Retry
          </button>
        </div>
      ) : students.length === 0 ? (
        <div className="p-8 text-center bg-white rounded-2xl border border-slate-200/80 card-shadow">
          <p className="text-sm font-semibold text-slate-600">No student records found.</p>
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200/80 card-shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-3 font-bold">Student ID</th>
                  <th className="px-4 py-3 font-bold">Name</th>
                  <th className="px-4 py-3 font-bold">Course</th>
                  <th className="px-4 py-3 font-bold">Experience</th>
                  <th className="px-4 py-3 font-bold">Overall Score</th>
                  <th className="px-4 py-3 font-bold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students.map((st) => {
                  const isSelected = selectedStudentId === st.student_id;
                  return (
                    <tr key={st.student_id} className="hover:bg-slate-50/80">
                      <td className="px-4 py-3 font-bold text-slate-700">{st.student_id}</td>
                      <td className="px-4 py-3 font-semibold text-slate-800">{st.name}</td>
                      <td className="px-4 py-3 text-slate-600">
                        {st.course} (Sem {st.semester})
                      </td>
                      <td className="px-4 py-3 capitalize text-slate-600">{st.programming_experience}</td>
                      <td className="px-4 py-3 font-semibold text-slate-700">{Math.round(st.overall_score)}%</td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => onInspectStudent(st.student_id)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                            isSelected
                              ? 'bg-emerald-600 text-white'
                              : 'bg-blue-600 hover:bg-blue-700 text-white'
                          }`}
                        >
                          {isSelected ? 'Inspecting' : 'Inspect'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
