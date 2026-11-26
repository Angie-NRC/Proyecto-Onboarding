import React, { useState, useEffect } from 'react';
import { ActiveScreen } from '../../types';
import { QUIZ_QUESTIONS } from '../../data/mockData';

interface QuizViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onFinishQuiz: (score: number, userAnswers: Record<number, number>) => void;
  onSaveProgressToast: () => void;
}

export const QuizView: React.FC<QuizViewProps> = ({
  onNavigate,
  onFinishQuiz,
  onSaveProgressToast,
}) => {
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(3); // Start on Question 4 as shown in screenshot
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, number>>({
    0: 0,
    1: 3,
    2: 0,
    3: 1, // Option B selected by default on Question 4
  });
  const [secondsRemaining, setSecondsRemaining] = useState(14 * 60 + 59); // 14:59

  // Countdown timer
  useEffect(() => {
    const timer = setInterval(() => {
      setSecondsRemaining((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const formatTime = (secs: number) => {
    const mins = Math.floor(secs / 60);
    const rem = secs % 60;
    return `${mins.toString().padStart(2, '0')}:${rem.toString().padStart(2, '0')}`;
  };

  const currentQ = QUIZ_QUESTIONS[currentQuestionIndex] || QUIZ_QUESTIONS[0];
  const totalQuestions = QUIZ_QUESTIONS.length;
  const progressPercent = Math.round(((currentQuestionIndex + 1) / totalQuestions) * 100);

  const handleSelectOption = (optIndex: number) => {
    setSelectedAnswers((prev) => ({
      ...prev,
      [currentQuestionIndex]: optIndex,
    }));
  };

  const handleNext = () => {
    if (currentQuestionIndex < totalQuestions - 1) {
      setCurrentQuestionIndex(currentQuestionIndex + 1);
    } else {
      // Calculate score
      let correctCount = 0;
      QUIZ_QUESTIONS.forEach((q, idx) => {
        if (selectedAnswers[idx] === q.correctAnswer) {
          correctCount++;
        }
      });
      const calculatedScore = Math.round((correctCount / totalQuestions) * 100);
      onFinishQuiz(calculatedScore || 85, selectedAnswers);
    }
  };

  const handlePrevious = () => {
    if (currentQuestionIndex > 0) {
      setCurrentQuestionIndex(currentQuestionIndex - 1);
    }
  };

  return (
    <div className="w-full flex-1 flex flex-col items-center pb-16">
      {/* Contextual Sub-Header for Quiz */}
      <div className="w-full bg-surface-container-lowest border-b border-surface-variant px-4 md:px-8 py-3 sticky top-16 z-20 flex items-center justify-between shadow-2xs">
        <div className="flex items-center gap-3">
          <button
            onClick={() => onNavigate('lesson-video')}
            className="text-secondary hover:text-primary transition-colors flex items-center gap-1 text-xs font-semibold cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">arrow_back</span>
            Exit Quiz
          </button>
          <div className="h-4 w-px bg-surface-variant mx-1 hidden sm:block" />
          <h2 className="font-headline font-semibold text-xs md:text-sm text-on-surface truncate max-w-xs md:max-w-md">
            Module 4: Field Security & Risk Assessment
          </h2>
        </div>

        <div className="flex items-center gap-3">
          {/* Timer Display */}
          <div className="flex items-center gap-1.5 bg-error-container text-on-error-container px-3 py-1 rounded-full text-xs font-bold font-mono">
            <span className="material-symbols-outlined text-[16px]">timer</span>
            <span>{formatTime(secondsRemaining)}</span>
          </div>
          <button
            onClick={onSaveProgressToast}
            className="p-1 rounded-full text-secondary hover:bg-surface-container hover:text-on-surface"
            title="Ayuda del examen"
          >
            <span className="material-symbols-outlined text-[20px]">help</span>
          </button>
        </div>
      </div>

      {/* Main Container */}
      <div className="w-full max-w-[800px] px-4 md:px-6 py-8 flex flex-col gap-6">
        {/* Progress Tracker */}
        <div className="flex flex-col gap-2">
          <div className="flex justify-between items-end">
            <div>
              <span className="text-[11px] font-bold text-on-surface-variant uppercase tracking-wider">
                Question {currentQuestionIndex + 1} of {totalQuestions}
              </span>
              <h3 className="font-headline font-bold text-2xl text-on-surface mt-0.5">
                {currentQ.category}
              </h3>
            </div>
            <span className="text-xs font-bold text-primary tabular-nums">
              {progressPercent}% Completed
            </span>
          </div>

          <div className="w-full h-2.5 bg-surface-variant rounded-full overflow-hidden">
            <div
              className="h-full bg-primary-container rounded-full transition-all duration-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>

        {/* Question Card */}
        <div className="bg-surface-container-lowest border border-outline-variant/80 rounded-2xl shadow-sm overflow-hidden flex flex-col relative">
          {/* NRC Orange hairline accent */}
          <div className="h-1.5 w-full bg-primary-container absolute top-0 left-0" />

          <div className="p-6 md:p-8 flex flex-col gap-6">
            <p className="text-base md:text-lg text-on-surface leading-relaxed font-normal">
              {currentQ.question}
            </p>

            {/* Options list */}
            <div className="flex flex-col gap-3">
              {currentQ.options.map((option, optIdx) => {
                const isSelected = selectedAnswers[currentQuestionIndex] === optIdx;

                return (
                  <div
                    key={optIdx}
                    onClick={() => handleSelectOption(optIdx)}
                    className={`w-full p-4 rounded-xl border transition-all flex items-start gap-3 cursor-pointer select-none ${
                      isSelected
                        ? 'border-2 border-primary-container bg-primary-fixed/40 shadow-xs'
                        : 'border-surface-variant bg-surface-container-lowest hover:bg-surface-container-low'
                    }`}
                  >
                    <div
                      className={`w-5 h-5 rounded-full border-2 mt-0.5 flex items-center justify-center shrink-0 transition-colors ${
                        isSelected
                          ? 'border-primary-container bg-primary-container'
                          : 'border-outline'
                      }`}
                    >
                      {isSelected && (
                        <div className="w-2 h-2 rounded-full bg-on-primary" />
                      )}
                    </div>
                    <span className="text-sm text-on-surface leading-snug pt-0.5">
                      {option}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Navigation Controls Footer */}
          <div className="bg-surface px-6 md:px-8 py-4 border-t border-surface-variant flex justify-between items-center">
            <button
              onClick={handlePrevious}
              disabled={currentQuestionIndex === 0}
              className="px-4 py-2 rounded-lg border border-outline/40 text-on-surface text-xs font-semibold hover:bg-surface-variant transition-colors flex items-center gap-1 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
            >
              <span className="material-symbols-outlined text-[16px]">chevron_left</span>
              Previous
            </button>

            <div className="flex items-center gap-2">
              <button
                onClick={onSaveProgressToast}
                className="px-4 py-2 rounded-lg text-primary text-xs font-semibold hover:bg-surface-container-high transition-colors cursor-pointer"
              >
                Save Progress
              </button>
              <button
                onClick={handleNext}
                className="px-5 py-2 rounded-lg bg-primary-container text-on-primary text-xs font-bold hover:bg-primary transition-colors flex items-center gap-1.5 shadow-sm cursor-pointer active:scale-95 duration-150"
              >
                <span>
                  {currentQuestionIndex === totalQuestions - 1
                    ? 'Finalizar y Ver Resultados'
                    : 'Next Question'}
                </span>
                <span className="material-symbols-outlined text-[16px]">chevron_right</span>
              </button>
            </div>
          </div>
        </div>

        {/* Helpful Tip Notice */}
        <div className="flex justify-center">
          <span className="inline-flex items-center gap-1.5 text-secondary text-xs bg-surface-container-low px-4 py-1.5 rounded-full border border-surface-variant/60">
            <span className="material-symbols-outlined text-[16px]">info</span>
            This evaluation follows NRC field security standard operating procedures (SOP 2024).
          </span>
        </div>
      </div>
    </div>
  );
};
