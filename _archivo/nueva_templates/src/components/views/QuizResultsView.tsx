import React, { useState } from 'react';
import { ActiveScreen } from '../../types';
import { QUIZ_QUESTIONS } from '../../data/mockData';

interface QuizResultsViewProps {
  score?: number;
  onNavigate: (screen: ActiveScreen) => void;
  onRetry: () => void;
}

export const QuizResultsView: React.FC<QuizResultsViewProps> = ({
  score = 85,
  onNavigate,
  onRetry,
}) => {
  const [showAll, setShowAll] = useState(false);

  // Circumference calculation for 85% stroke-dashoffset: 2 * Math.PI * 45 = ~283; 283 * (1 - 0.85) = ~42.45
  const circumference = 283;
  const strokeDashoffset = circumference - (circumference * (score / 100));

  const questionsToShow = showAll ? QUIZ_QUESTIONS : QUIZ_QUESTIONS.slice(0, 4);

  return (
    <div className="max-w-[1200px] mx-auto w-full flex flex-col gap-8 pb-16">
      {/* Page Header */}
      <div>
        <div className="flex items-center gap-1.5 text-on-surface-variant text-xs font-semibold mb-2">
          <span className="material-symbols-outlined text-[16px]">arrow_back</span>
          <button
            onClick={() => onNavigate('lesson-video')}
            className="hover:underline hover:text-primary transition-colors cursor-pointer"
          >
            Volver al módulo
          </button>
        </div>
        <h1 className="font-headline font-bold text-3xl md:text-4xl text-on-surface tracking-tight">
          Resultados del Cuestionario
        </h1>
        <p className="text-base text-on-surface-variant font-normal mt-1">
          Módulo 3: Protocolos de Seguridad en Campo
        </p>
      </div>

      {/* Bento Grid Summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Main Result Card (Pass) */}
        <div className="md:col-span-2 bg-surface-container-lowest rounded-2xl border border-surface-variant p-6 md:p-8 flex flex-col md:flex-row items-center justify-between gap-6 relative overflow-hidden shadow-xs">
          <div className="flex flex-col gap-2 relative z-10 text-center md:text-left">
            <div className="inline-flex items-center gap-1.5 bg-[#e8f5e9] text-[#2e7d32] border border-[#c8e6c9] px-3 py-1 rounded-full self-center md:self-start mb-2">
              <span className="material-symbols-outlined text-[16px]">verified</span>
              <span className="text-[11px] font-bold uppercase tracking-wider">Aprobado</span>
            </div>
            <h2 className="font-headline font-bold text-2xl md:text-3xl text-on-surface">
              ¡Excelente trabajo!
            </h2>
            <p className="text-xs md:text-sm text-on-surface-variant max-w-md leading-relaxed">
              Has superado el umbral requerido del 80%. Ahora estás listo para proceder a la siguiente sección del entrenamiento de despliegue en terreno.
            </p>
          </div>

          {/* Radial Circular Progress */}
          <div className="relative w-36 h-36 flex items-center justify-center shrink-0 z-10">
            <svg className="w-full h-full transform -rotate-90" viewBox="0 0 100 100">
              <circle
                className="text-surface-variant"
                cx="50"
                cy="50"
                fill="none"
                r="45"
                stroke="currentColor"
                strokeWidth="8"
              />
              <circle
                className="text-primary-container"
                cx="50"
                cy="50"
                fill="none"
                r="45"
                stroke="currentColor"
                strokeWidth="8"
                strokeDasharray={circumference}
                strokeDashoffset={strokeDashoffset}
                strokeLinecap="round"
              />
            </svg>
            <div className="absolute flex flex-col items-center">
              <span className="font-headline font-bold text-3xl text-on-surface">
                {score}%
              </span>
              <span className="text-[10px] text-secondary font-medium uppercase">Puntaje</span>
            </div>
          </div>
        </div>

        {/* Actions Card */}
        <div className="bg-surface-container-lowest rounded-2xl border border-surface-variant p-6 md:p-8 flex flex-col justify-center gap-4 shadow-xs">
          <div>
            <h3 className="font-headline font-bold text-lg text-on-surface mb-1">
              Próximos pasos
            </h3>
            <p className="text-xs text-on-surface-variant leading-relaxed">
              Continúa con tu ruta de aprendizaje para completar la acreditación general.
            </p>
          </div>

          <button
            onClick={() => onNavigate('lesson-video')}
            className="w-full bg-primary-container hover:bg-primary text-on-primary text-xs font-bold py-2.5 px-4 rounded-xl transition-colors shadow-sm flex justify-center items-center gap-2 cursor-pointer active:scale-95 duration-150"
          >
            <span>Siguiente Video</span>
            <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
          </button>

          <button
            onClick={onRetry}
            className="w-full bg-surface-container-lowest border border-outline/40 hover:bg-surface-variant text-on-surface text-xs font-semibold py-2.5 px-4 rounded-xl transition-colors flex justify-center items-center gap-2 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">replay</span>
            <span>Reintentar (Opcional)</span>
          </button>
        </div>
      </div>

      {/* Detailed Breakdown */}
      <div className="bg-surface-container-lowest rounded-2xl border border-surface-variant overflow-hidden shadow-xs">
        <div className="p-6 border-b border-surface-variant flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-surface-container-low">
          <h3 className="font-headline font-bold text-lg text-on-surface">
            Desglose de Respuestas
          </h3>
          <div className="flex gap-4 text-xs font-semibold text-on-surface-variant">
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-primary" /> 17 Correctas
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-outline" /> 3 Incorrectas
            </span>
          </div>
        </div>

        <div className="divide-y divide-surface-variant">
          {/* Question 1: Evacuation */}
          <div className="p-6 flex gap-4 items-start hover:bg-surface-container-low/50 transition-colors">
            <div className="mt-0.5 shrink-0 text-[#2e7d32]">
              <span className="material-symbols-outlined text-[24px] fill">check_circle</span>
            </div>
            <div className="flex-1">
              <h4 className="font-headline font-bold text-sm text-on-surface mb-1">
                Pregunta 1: Procedimientos de Evacuación
              </h4>
              <p className="text-xs text-on-surface-variant mb-3">
                ¿Cuál es el primer paso al escuchar la alarma de nivel 3 en el complejo principal?
              </p>
              <div className="bg-surface-container-high rounded-lg p-3 inline-block max-w-xl">
                <span className="text-xs text-on-surface font-medium">
                  Tu respuesta: Asegurar equipos críticos y dirigirse al punto de encuentro A.
                </span>
              </div>
            </div>
          </div>

          {/* Question 2: Radio (Incorrect) */}
          <div className="p-6 flex gap-4 items-start bg-error-container/10 hover:bg-error-container/20 transition-colors">
            <div className="mt-0.5 shrink-0 text-error">
              <span className="material-symbols-outlined text-[24px] fill">cancel</span>
            </div>
            <div className="flex-1">
              <h4 className="font-headline font-bold text-sm text-on-surface mb-1">
                Pregunta 2: Comunicaciones por Radio
              </h4>
              <p className="text-xs text-on-surface-variant mb-2">
                Seleccione el canal correcto para reportar incidentes médicos no urgentes.
              </p>
              <div className="flex flex-col gap-2 mt-2">
                <div className="border border-outline/50 border-dashed rounded-lg p-2.5 inline-block self-start opacity-80">
                  <span className="text-xs text-on-surface-variant flex items-center gap-1.5">
                    <span className="material-symbols-outlined text-[14px]">close</span>
                    Tu respuesta: Canal 4 (Frecuencia civil compartida)
                  </span>
                </div>
                <div className="border-l-3 border-primary pl-3">
                  <span className="text-xs text-on-surface font-semibold flex items-center gap-1.5">
                    Respuesta correcta: Canal 2 (Comunicaciones logísticas y médicas ordinarias)
                  </span>
                  <p className="text-[11px] text-secondary mt-0.5">
                    El canal 2 está reservado para la coordinación sanitaria y de suministros; el canal 1 se destina únicamente a emergencias letales de seguridad.
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Question 3: Risk Assessment (Correct) */}
          <div className="p-6 flex gap-4 items-start hover:bg-surface-container-low/50 transition-colors">
            <div className="mt-0.5 shrink-0 text-[#2e7d32]">
              <span className="material-symbols-outlined text-[24px] fill">check_circle</span>
            </div>
            <div className="flex-1">
              <h4 className="font-headline font-bold text-sm text-on-surface mb-1">
                Pregunta 3: Evaluación de Riesgos
              </h4>
              <p className="text-xs text-on-surface-variant mb-3">
                Antes de iniciar un viaje fuera de la capital, ¿qué documento es obligatorio?
              </p>
              <div className="bg-surface-container-high rounded-lg p-3 inline-block max-w-xl">
                <span className="text-xs text-on-surface font-medium">
                  Tu respuesta: Autorización de Seguridad (SRA - Security Risk Assessment).
                </span>
              </div>
            </div>
          </div>

          {/* Question 4: Situational Awareness (Correct) */}
          {questionsToShow.slice(3).map((q) => (
            <div key={q.id} className="p-6 flex gap-4 items-start hover:bg-surface-container-low/50 transition-colors">
              <div className="mt-0.5 shrink-0 text-[#2e7d32]">
                <span className="material-symbols-outlined text-[24px] fill">check_circle</span>
              </div>
              <div className="flex-1">
                <h4 className="font-headline font-bold text-sm text-on-surface mb-1">
                  Pregunta {q.number}: {q.category}
                </h4>
                <p className="text-xs text-on-surface-variant mb-3">{q.question}</p>
                <div className="bg-surface-container-high rounded-lg p-3 inline-block max-w-xl">
                  <span className="text-xs text-on-surface font-medium">
                    Tu respuesta: {q.options[q.correctAnswer]}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="p-4 bg-surface-container-low text-center border-t border-surface-variant">
          <button
            onClick={() => setShowAll(!showAll)}
            className="text-xs font-semibold text-on-surface-variant hover:text-primary transition-colors cursor-pointer"
          >
            {showAll ? 'Ocultar preguntas secundarias' : 'Mostrar todas las preguntas (10)'}
          </button>
        </div>
      </div>
    </div>
  );
};
