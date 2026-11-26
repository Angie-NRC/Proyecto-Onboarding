import React, { useState } from 'react';
import { ActiveScreen, CertificateItem, LearningHistoryItem } from '../../types';
import { LEARNING_HISTORY, RECENT_CERTIFICATES } from '../../data/mockData';

interface MyLearningViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onOpenCertificate: (cert: CertificateItem) => void;
  onDownloadPortfolio: () => void;
}

export const MyLearningView: React.FC<MyLearningViewProps> = ({
  onNavigate,
  onOpenCertificate,
  onDownloadPortfolio,
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<'All' | 'Completado' | 'En Progreso'>('All');

  const filteredHistory = LEARNING_HISTORY.filter((item) => {
    const matchesSearch =
      item.courseName.toLowerCase().includes(searchTerm.toLowerCase()) ||
      item.category.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesStatus = statusFilter === 'All' || item.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="max-w-[1200px] mx-auto w-full flex flex-col gap-8 pb-16">
      {/* Header */}
      <header className="flex flex-col gap-1">
        <h1 className="font-headline font-bold text-3xl md:text-4xl text-on-surface tracking-tight">
          Mi Progreso
        </h1>
        <p className="text-base text-on-surface-variant font-normal">
          Resumen de tu actividad de aprendizaje y certificaciones humanitarias.
        </p>
      </header>

      {/* Metrics Bento Grid (3 cards) */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Metric 1 */}
        <div className="bg-surface-container-lowest rounded-xl border border-surface-variant p-6 flex flex-col gap-4 hover:border-outline/40 transition-colors relative overflow-hidden shadow-xs">
          <div className="flex justify-between items-start z-10">
            <div className="p-3 bg-surface-container rounded-lg text-primary">
              <span className="material-symbols-outlined text-[24px]">schedule</span>
            </div>
          </div>
          <div className="mt-auto z-10">
            <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1">
              Horas de Capacitación
            </p>
            <p className="font-headline font-bold text-3xl text-on-surface">
              42.5<span className="text-xl font-semibold text-on-surface-variant ml-1">hrs</span>
            </p>
          </div>
          <div className="absolute -right-6 -bottom-6 w-28 h-28 bg-surface-container rounded-full opacity-40 pointer-events-none" />
        </div>

        {/* Metric 2 */}
        <div className="bg-surface-container-lowest rounded-xl border border-surface-variant p-6 flex flex-col gap-4 hover:border-outline/40 transition-colors relative overflow-hidden shadow-xs">
          <div className="flex justify-between items-start z-10">
            <div className="p-3 bg-surface-container rounded-lg text-primary">
              <span className="material-symbols-outlined text-[24px]">task_alt</span>
            </div>
          </div>
          <div className="mt-auto z-10">
            <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1">
              Cursos Completados
            </p>
            <p className="font-headline font-bold text-3xl text-on-surface">14</p>
          </div>
          <div className="absolute -right-6 -bottom-6 w-28 h-28 bg-surface-container rounded-full opacity-40 pointer-events-none" />
        </div>

        {/* Metric 3 */}
        <div className="bg-surface-container-lowest rounded-xl border border-surface-variant p-6 flex flex-col gap-4 hover:border-outline/40 transition-colors relative overflow-hidden shadow-xs">
          <div className="flex justify-between items-start z-10">
            <div className="p-3 bg-surface-container rounded-lg text-primary">
              <span className="material-symbols-outlined text-[24px]">workspace_premium</span>
            </div>
          </div>
          <div className="mt-auto z-10">
            <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1">
              Certificados Obtenidos
            </p>
            <p className="font-headline font-bold text-3xl text-on-surface">3</p>
          </div>
          <div className="absolute -right-6 -bottom-6 w-28 h-28 bg-surface-container rounded-full opacity-40 pointer-events-none" />
        </div>
      </section>

      {/* Complex Layout Section: Donut Progress + Recent Certificates */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Circular Progress Chart (Spans 2 columns) */}
        <div className="lg:col-span-2 bg-surface-container-lowest rounded-xl border border-surface-variant p-6 flex flex-col shadow-xs">
          <h3 className="font-headline font-bold text-lg md:text-xl text-on-surface mb-6">
            Progreso del Plan de Estudio Anual
          </h3>
          <div className="flex-1 flex flex-col sm:flex-row items-center justify-center gap-8 py-2">
            {/* SVG Donut Chart */}
            <div className="relative w-44 h-44 shrink-0">
              <svg className="w-full h-full -rotate-90" viewBox="0 0 36 36">
                <path
                  className="text-surface-variant"
                  d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3.8"
                />
                <path
                  className="text-primary-container"
                  d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  fill="none"
                  stroke="currentColor"
                  strokeDasharray="75, 100"
                  strokeLinecap="round"
                  strokeWidth="3.8"
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="font-headline font-bold text-3xl text-on-surface">75%</span>
                <span className="text-xs text-on-surface-variant font-medium">Completado</span>
              </div>
            </div>

            {/* Legend / Details */}
            <div className="flex flex-col gap-3.5 flex-1 max-w-sm w-full">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-primary-container" />
                  <span className="text-sm font-medium text-on-surface">Módulos Obligatorios</span>
                </div>
                <span className="text-sm font-bold text-on-surface">12/15</span>
              </div>

              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-surface-variant border border-outline/50" />
                  <span className="text-sm font-medium text-on-surface">Módulos Opcionales</span>
                </div>
                <span className="text-sm font-bold text-on-surface">2/5</span>
              </div>

              <div className="mt-2 pt-3 border-t border-surface-variant">
                <p className="text-xs text-on-surface-variant leading-relaxed">
                  Mantén este ritmo para completar tu plan antes de Diciembre y habilitar los despliegues de misión rápida 2025.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Recent Certificates List */}
        <div className="bg-surface-container-lowest rounded-xl border border-surface-variant p-6 flex flex-col shadow-xs">
          <div className="flex justify-between items-center mb-4">
            <h3 className="font-headline font-bold text-lg text-on-surface">
              Últimos Certificados
            </h3>
            <button
              onClick={() => onOpenCertificate(RECENT_CERTIFICATES[0])}
              className="text-xs font-semibold text-primary hover:underline cursor-pointer"
            >
              Ver todos
            </button>
          </div>

          <div className="flex flex-col gap-2.5">
            {RECENT_CERTIFICATES.slice(0, 2).map((cert) => (
              <div
                key={cert.id}
                onClick={() => onOpenCertificate(cert)}
                className="flex items-start gap-3 p-3 rounded-xl bg-surface-container-low border border-surface-variant/80 hover:bg-surface-container transition-colors cursor-pointer"
              >
                <div className="p-2 bg-surface-container-lowest rounded-lg shadow-2xs shrink-0 border border-surface-variant text-primary-container">
                  <span className="material-symbols-outlined text-[20px]">verified</span>
                </div>
                <div className="min-w-0">
                  <h4 className="text-xs font-bold text-on-surface truncate">
                    {cert.title}
                  </h4>
                  <p className="text-[11px] text-on-surface-variant mt-0.5">
                    Emitido: {cert.issueDate}
                  </p>
                </div>
              </div>
            ))}

            {/* Action Area */}
            <div className="mt-auto pt-4 flex justify-center">
              <button
                onClick={onDownloadPortfolio}
                className="w-full py-2 px-4 rounded-lg border border-outline/50 text-on-surface text-xs font-semibold hover:bg-surface-variant transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <span className="material-symbols-outlined text-[16px]">download</span>
                Descargar Portafolio
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Detailed History Data Table */}
      <section className="bg-surface-container-lowest rounded-xl border border-surface-variant overflow-hidden flex flex-col shadow-xs">
        <div className="p-6 border-b border-surface-variant flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-surface-container-lowest">
          <h3 className="font-headline font-bold text-lg md:text-xl text-on-surface">
            Historial de Aprendizaje
          </h3>

          {/* Search & Filter */}
          <div className="flex items-center gap-2 w-full sm:w-auto">
            <div className="relative flex-1 sm:w-56">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-[16px]">
                search
              </span>
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Buscar curso..."
                className="w-full pl-8 pr-3 py-1.5 border border-outline/40 rounded-lg text-xs bg-surface-container-lowest focus:border-primary-container focus:ring-1 focus:ring-primary-container outline-none"
              />
            </div>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as any)}
              className="border border-outline/40 rounded-lg text-xs py-1.5 px-2 bg-surface-container-lowest text-on-surface outline-none cursor-pointer"
            >
              <option value="All">Todos los estados</option>
              <option value="Completado">Completado</option>
              <option value="En Progreso">En Progreso</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low border-b border-surface-variant">
                <th className="py-3 px-6 text-xs font-semibold text-on-surface-variant uppercase tracking-wider">
                  Nombre del Curso
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-on-surface-variant uppercase tracking-wider">
                  Fecha de Finalización
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-on-surface-variant uppercase tracking-wider">
                  Duración
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-on-surface-variant uppercase tracking-wider">
                  Estado
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-on-surface-variant uppercase tracking-wider text-right">
                  Acción
                </th>
              </tr>
            </thead>
            <tbody className="text-xs divide-y divide-surface-variant">
              {filteredHistory.map((item) => (
                <tr key={item.id} className="hover:bg-surface-container-low/60 transition-colors bg-white">
                  <td className="py-3.5 px-6">
                    <div className="font-bold text-on-surface">{item.courseName}</div>
                    <div className="text-[11px] text-on-surface-variant mt-0.5">{item.category}</div>
                  </td>
                  <td className="py-3.5 px-6 text-on-surface-variant">{item.completionDate}</td>
                  <td className="py-3.5 px-6 text-on-surface-variant">{item.duration}</td>
                  <td className="py-3.5 px-6">
                    {item.status === 'Completado' ? (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-[#e8f5e9] text-[#2e7d32] border border-[#c8e6c9] font-medium text-[11px]">
                        <span className="w-1.5 h-1.5 rounded-full bg-[#2e7d32] mr-1.5" />
                        Completado {item.score ? `(${item.score}%)` : ''}
                      </span>
                    ) : (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-surface-container text-on-surface-variant border border-surface-variant font-medium text-[11px]">
                        <span className="material-symbols-outlined text-[13px] mr-1 animate-spin">sync</span>
                        En Progreso
                      </span>
                    )}
                  </td>
                  <td className="py-3.5 px-6 text-right">
                    {item.status === 'Completado' ? (
                      <button
                        onClick={() => onNavigate('lesson-video')}
                        className="text-primary font-semibold hover:underline cursor-pointer"
                      >
                        Revisar
                      </button>
                    ) : (
                      <button
                        onClick={() => onNavigate('lesson-video')}
                        className="px-3 py-1 rounded bg-primary-container text-on-primary font-semibold hover:bg-primary transition-colors cursor-pointer"
                      >
                        Continuar
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
