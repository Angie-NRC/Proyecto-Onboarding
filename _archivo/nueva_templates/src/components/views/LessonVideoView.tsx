import React, { useState } from 'react';
import { ActiveScreen } from '../../types';

interface LessonVideoViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onSaveBookmark: () => void;
  onDownloadTranscript: () => void;
}

export const LessonVideoView: React.FC<LessonVideoViewProps> = ({
  onNavigate,
  onSaveBookmark,
  onDownloadTranscript,
}) => {
  const [isPlaying, setIsPlaying] = useState(false);
  const [progressPercent, setProgressPercent] = useState(40);
  const [isSaved, setIsSaved] = useState(false);
  const [activeLessonId, setActiveLessonId] = useState(2);

  const lessons = [
    {
      id: 1,
      title: '1. Introduction to Risk',
      duration: '5 mins • Video',
      completed: true,
      locked: false,
    },
    {
      id: 2,
      title: '2. Identifying Environmental Hazards',
      duration: '10 mins • Video',
      completed: false,
      locked: false,
      current: true,
    },
    {
      id: 3,
      title: '3. Communication Protocols',
      duration: '15 mins • Interactive',
      completed: false,
      locked: true,
    },
    {
      id: 4,
      title: '4. Emergency Evacuation',
      duration: '12 mins • Video',
      completed: false,
      locked: true,
    },
  ];

  const handleTogglePlay = () => {
    setIsPlaying(!isPlaying);
  };

  const handleSave = () => {
    setIsSaved(!isSaved);
    onSaveBookmark();
  };

  return (
    <div className="max-w-[1200px] mx-auto w-full flex flex-col gap-6 pb-16">
      {/* Breadcrumbs */}
      <nav className="flex items-center gap-1.5 text-xs text-on-surface-variant font-medium">
        <button
          onClick={() => onNavigate('my-learning')}
          className="hover:text-primary transition-colors cursor-pointer"
        >
          My Learning
        </button>
        <span className="material-symbols-outlined text-[16px]">chevron_right</span>
        <button
          onClick={() => onNavigate('catalog')}
          className="hover:text-primary transition-colors cursor-pointer"
        >
          Field Safety protocols
        </button>
        <span className="material-symbols-outlined text-[16px]">chevron_right</span>
        <span className="text-on-surface font-semibold">Module 2: Risk Assessment</span>
      </nav>

      {/* 2-Column Grid Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Video Player & Lesson Description */}
        <div className="lg:col-span-8 flex flex-col gap-6">
          {/* Video Container */}
          <div className="bg-surface-container-lowest rounded-xl overflow-hidden shadow-[0px_4px_20px_rgba(0,0,0,0.06)] border border-surface-variant">
            <div className="relative aspect-video w-full bg-black group select-none">
              {/* Video Thumbnail */}
              <img
                src="https://lh3.googleusercontent.com/aida-public/AB6AXuC9DeptL81DJ2BUk_EOAeUKMSFzWevjRlipBmTlcYwEENbD2ppfcd1gkHFSLjnuDmUneVVBhzRfQX0KJXrgd8waNPVKBzR5_IZXkwg_JgEr_C-Z6OpldTdR7Cj__TiTrng5_PzSW69eLhhe6E-u0M_z0GhdEWpLBYDrLbhQsuHxonQ6blFsOpI0FjpTiBfMjhXYP7KyUaRPZwGf4wCBzLu5525OL2FiPMjXW6g3Uppy5HWlvzuS-ljZ"
                alt="Field Safety Protocols Video"
                className={`w-full h-full object-cover transition-opacity duration-300 ${
                  isPlaying ? 'opacity-90' : 'opacity-80'
                }`}
                referrerPolicy="no-referrer"
              />

              {/* Simulated Live indicator if playing */}
              {isPlaying && (
                <div className="absolute top-4 left-4 bg-primary-container text-on-primary text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-1.5 shadow-md animate-pulse">
                  <span className="w-1.5 h-1.5 rounded-full bg-white" />
                  REPRODUCIENDO LECCIÓN
                </div>
              )}

              {/* Large Centered Play/Pause Button */}
              <div
                className="absolute inset-0 flex items-center justify-center cursor-pointer"
                onClick={handleTogglePlay}
              >
                <button
                  className="w-16 h-16 bg-primary-container text-on-primary rounded-full flex items-center justify-center hover:scale-105 transition-all shadow-xl hover:bg-primary"
                  aria-label={isPlaying ? 'Pausar video' : 'Reproducir video'}
                >
                  <span className="material-symbols-outlined text-[34px] fill">
                    {isPlaying ? 'pause' : 'play_arrow'}
                  </span>
                </button>
              </div>

              {/* Custom Scrim Video Controls Bar */}
              <div className="absolute bottom-0 left-0 right-0 h-14 bg-gradient-to-t from-black/85 via-black/40 to-transparent flex items-center px-4 gap-3">
                <button
                  onClick={handleTogglePlay}
                  className="text-white hover:text-primary-container transition-colors"
                >
                  <span className="material-symbols-outlined text-[22px]">
                    {isPlaying ? 'pause' : 'play_arrow'}
                  </span>
                </button>

                {/* Scrubber Track */}
                <div
                  className="flex-1 h-1.5 bg-white/30 hover:h-2 rounded-full overflow-hidden cursor-pointer transition-all"
                  onClick={(e) => {
                    const rect = e.currentTarget.getBoundingClientRect();
                    const clickX = e.clientX - rect.left;
                    const newPct = Math.round((clickX / rect.width) * 100);
                    setProgressPercent(Math.min(100, Math.max(0, newPct)));
                  }}
                >
                  <div
                    className="h-full bg-primary-container rounded-full"
                    style={{ width: `${progressPercent}%` }}
                  />
                </div>

                <span className="text-white text-xs font-mono tabular-nums whitespace-nowrap">
                  04:12 / 10:30
                </span>

                <button className="text-white hover:text-primary-container transition-colors">
                  <span className="material-symbols-outlined text-[20px]">volume_up</span>
                </button>
                <button className="text-white hover:text-primary-container transition-colors">
                  <span className="material-symbols-outlined text-[20px]">fullscreen</span>
                </button>
              </div>
            </div>
          </div>

          {/* Lesson Details Info */}
          <div className="flex flex-col gap-3">
            <div className="flex items-center gap-2">
              <span className="bg-surface-container px-2.5 py-0.5 rounded text-xs font-medium text-on-surface-variant border border-surface-variant flex items-center gap-1">
                <span className="material-symbols-outlined text-[14px]">schedule</span> 10 mins
              </span>
              <span className="bg-surface-container px-2.5 py-0.5 rounded text-xs font-medium text-on-surface-variant border border-surface-variant flex items-center gap-1">
                <span className="material-symbols-outlined text-[14px]">videocam</span> Video Oficial
              </span>
              <span className="bg-surface-container px-2.5 py-0.5 rounded text-xs font-medium text-[#2e7d32] border border-[#c8e6c9] bg-[#e8f5e9]">
                Módulo 2
              </span>
            </div>

            <h1 className="font-headline font-bold text-2xl md:text-3xl text-on-surface">
              Identifying Environmental Hazards
            </h1>

            <p className="text-sm md:text-base text-on-surface-variant leading-relaxed max-w-prose">
              In this lesson, we will cover the core principles of identifying potential hazards in unfamiliar field environments. You will learn to recognize signs of instability, assess weather-related risks, and understand the basic reporting structure for identified threats.
            </p>

            {/* Action Buttons */}
            <div className="flex flex-wrap gap-3 mt-4 pt-2 border-t border-surface-variant">
              <button
                onClick={onDownloadTranscript}
                className="bg-surface-container-lowest border border-outline/50 text-on-surface px-4 py-2 rounded-lg text-xs font-semibold hover:bg-surface-variant transition-colors flex items-center gap-2 cursor-pointer shadow-xs"
              >
                <span className="material-symbols-outlined text-[18px]">download</span>
                Download Transcript
              </button>
              <button
                onClick={handleSave}
                className={`border px-4 py-2 rounded-lg text-xs font-semibold transition-colors flex items-center gap-2 cursor-pointer shadow-xs ${
                  isSaved
                    ? 'bg-primary-fixed border-primary text-primary font-bold'
                    : 'bg-surface-container-lowest border-outline/50 text-on-surface hover:bg-surface-variant'
                }`}
              >
                <span className="material-symbols-outlined text-[18px]">
                  {isSaved ? 'bookmark_added' : 'bookmark_add'}
                </span>
                {isSaved ? 'Guardado en Mis Favoritos' : 'Save for Later'}
              </button>
            </div>
          </div>
        </div>

        {/* Right Column: Course Content List & Knowledge Check CTA */}
        <div className="lg:col-span-4 flex flex-col gap-6">
          {/* Course Content Progress Card */}
          <div className="bg-surface-container-lowest p-6 rounded-xl shadow-[0px_4px_20px_rgba(0,0,0,0.04)] border border-surface-variant">
            <h2 className="font-headline font-bold text-lg text-on-surface mb-3">
              Course Content
            </h2>

            {/* Progress Bar */}
            <div className="mb-5">
              <div className="flex justify-between items-center mb-1.5">
                <span className="text-xs text-on-surface-variant font-medium">Module Progress</span>
                <span className="text-xs font-bold text-primary-container">40%</span>
              </div>
              <div className="w-full h-2 bg-surface-variant rounded-full overflow-hidden">
                <div className="h-full bg-primary-container rounded-full" style={{ width: '40%' }} />
              </div>
            </div>

            {/* Lesson List */}
            <div className="flex flex-col gap-2">
              {lessons.map((lesson) => {
                const isActive = lesson.id === activeLessonId;

                return (
                  <div
                    key={lesson.id}
                    onClick={() => {
                      if (!lesson.locked) setActiveLessonId(lesson.id);
                    }}
                    className={`flex items-start gap-3 p-3 rounded-xl transition-all ${
                      isActive
                        ? 'bg-[#FFF0E6] border border-[#FFD0B3] shadow-xs'
                        : lesson.locked
                        ? 'opacity-60 cursor-not-allowed'
                        : 'hover:bg-surface-container-low cursor-pointer border border-transparent'
                    }`}
                  >
                    <div className="mt-0.5">
                      {lesson.completed ? (
                        <span className="material-symbols-outlined text-[20px] text-[#2E7D32] fill">
                          check_circle
                        </span>
                      ) : isActive ? (
                        <span className="material-symbols-outlined text-[20px] text-primary-container fill animate-pulse">
                          play_circle
                        </span>
                      ) : (
                        <span className="material-symbols-outlined text-[20px] text-on-surface-variant">
                          lock
                        </span>
                      )}
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3
                        className={`text-xs font-bold leading-snug truncate ${
                          isActive ? 'text-primary-container' : 'text-on-surface'
                        }`}
                      >
                        {lesson.title}
                      </h3>
                      <p className="text-[11px] text-on-surface-variant mt-0.5">
                        {lesson.duration}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Prominent Knowledge Check Card */}
          <div className="bg-surface-container-lowest p-6 rounded-xl shadow-[0px_4px_20px_rgba(0,0,0,0.05)] border-2 border-primary-container flex flex-col items-center text-center gap-3">
            <div className="w-12 h-12 rounded-full bg-[#FFF0E6] text-primary-container flex items-center justify-center">
              <span className="material-symbols-outlined text-[24px]">assignment</span>
            </div>
            <h3 className="font-headline font-bold text-lg text-on-surface">
              Knowledge Check
            </h3>
            <p className="text-xs text-on-surface-variant leading-relaxed mb-2">
              Complete the short quiz to verify your understanding of environmental hazards and unlock the next lesson.
            </p>
            <button
              onClick={() => onNavigate('quiz')}
              className="w-full bg-primary-container text-on-primary py-2.5 px-4 rounded-lg font-bold text-xs hover:bg-[#E65C00] transition-colors shadow-sm cursor-pointer active:scale-95 duration-150 flex items-center justify-center gap-1.5"
            >
              <span>Hacer Cuestionario</span>
              <span className="material-symbols-outlined text-[16px]">arrow_forward</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
