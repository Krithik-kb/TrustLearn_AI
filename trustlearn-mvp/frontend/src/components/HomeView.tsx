import React from 'react';

interface HomeViewProps {
  onNavigateTab: (tab: 'home' | 'performance' | 'recommendations' | 'verify' | 'learning' | 'settings') => void;
}

export const HomeView: React.FC<HomeViewProps> = ({ onNavigateTab }) => {
  return (
    <div className="tab-page p-6 space-y-6" id="tab-home">
      <div className="bg-gradient-to-r from-blue-600 to-indigo-600 rounded-3xl p-8 text-white card-shadow">
        <h2 className="text-3xl font-black mb-2">Welcome to TrustLearn Portal</h2>
        <p className="text-blue-100 text-sm max-w-xl leading-relaxed">
          The verified intelligent learning system designed to help you conquer challenging STEM topics with
          evidence-grounded feedback and zero hallucinated curriculum.
        </p>
        <button
          onClick={() => onNavigateTab('performance')}
          className="mt-5 px-5 py-2.5 bg-white text-blue-600 rounded-xl text-xs font-extrabold shadow hover:bg-blue-50 transition-colors cursor-pointer"
        >
          Open Performance Dashboard →
        </button>
      </div>
    </div>
  );
};
