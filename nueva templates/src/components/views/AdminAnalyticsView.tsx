import React, { useState } from 'react';
import { ActiveScreen } from '../../types';
import { MODULE_PERFORMANCE, MONTHLY_COMPLETION_DATA, DEPARTMENT_DISTRIBUTION } from '../../data/mockData';

interface AdminAnalyticsViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onExport: () => void;
}

export const AdminAnalyticsView: React.FC<AdminAnalyticsViewProps> = ({
  onNavigate,
  onExport,
}) => {
  const [timeRange, setTimeRange] = useState('Últimos 30 días');
  const [moduleSearch, setModuleSearch] = useState('');
  const [activeBarHover, setActiveBarHover] = useState<number | null>(4); // Default to Mar

  const filteredModules = MODULE_PERFORMANCE.filter((mod) =>
    mod.name.toLowerCase().includes(moduleSearch.toLowerCase())
  );

  return (
    <div className="max-w-[1200px] mx-auto w-full flex flex-col gap-8 pb-16">
      {/* Header Section */}
      <div className="flex flex-col md:flex-row justify-between md:items-end gap-4 border-b border-surface-variant pb-6">
        <div>
          <h2 className="font-headline font-bold text-2xl md:text-3xl text-on-surface tracking-tight mb-1">
            Reportes y Analíticas
          </h2>
          <p className="text-sm text-on-surface-variant">
            Visión general del rendimiento y progreso del personal de onboarding humanitario.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={timeRange}
            onChange={(e) => setTimeRange(e.target.value)}
            className="flex items-center border border-outline-variant rounded-lg bg-surface px-3 py-2 text-on-surface-variant text-xs font-semibold hover:bg-surface-container cursor-pointer transition-colors outline-none"
          >
            <option value="Últimos 30 días">Últimos 30 días</option>
            <option value="Último trimestre">Último trimestre</option>
            <option value="Año en curso 2024">Año en curso 2024</option>
          </select>

          <button
            onClick={onExport}
            className="bg-primary-container text-on-primary font-semibold text-xs px-4 py-2 rounded-lg flex items-center gap-1.5 hover:bg-primary transition-colors shadow-sm cursor-pointer active:scale-95 duration-150"
          >
            <span className="material-symbols-outlined text-[16px]">download</span>
            <span>Exportar Reporte</span>
          </button>
        </div>
      </div>

      {/* Bento Grid KPIs (4 cards) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* KPI 1 */}
        <div className="bg-surface-container-lowest p-6 rounded-2xl border border-surface-variant shadow-xs hover:shadow-md transition-shadow flex flex-col relative overflow-hidden group">
          <div className="absolute top-2 right-2 p-2 opacity-10 group-hover:opacity-20 transition-opacity">
            <span className="material-symbols-outlined text-6xl text-primary">groups</span>
          </div>
          <span className="text-on-surface-variant text-xs font-bold uppercase tracking-wider mb-4 relative z-10">
            Total Empleados Activos
          </span>
          <span className="font-headline font-bold text-4xl text-primary mt-auto relative z-10 tabular-nums">
            124
          </span>
        </div>

        {/* KPI 2 */}
        <div className="bg-surface-container-lowest p-6 rounded-2xl border border-surface-variant shadow-xs hover:shadow-md transition-shadow flex flex-col relative overflow-hidden group">
          <div className="absolute top-2 right-2 p-2 opacity-10 group-hover:opacity-20 transition-opacity">
            <span className="material-symbols-outlined text-6xl text-primary">check_circle</span>
          </div>
          <span className="text-on-surface-variant text-xs font-bold uppercase tracking-wider mb-4 relative z-10">
            Tasa de Finalización
          </span>
          <div className="flex items-baseline gap-2 mt-auto relative z-10">
            <span className="font-headline font-bold text-4xl text-on-surface tabular-nums">
              68%
            </span>
            <span className="flex items-center text-[#2e7d32] text-xs font-bold bg-[#e8f5e9] px-2 py-0.5 rounded-full border border-[#c8e6c9]">
              <span className="material-symbols-outlined text-[14px] mr-0.5">trending_up</span>
              +5.2%
            </span>
          </div>
        </div>

        {/* KPI 3 */}
        <div className="bg-surface-container-lowest p-6 rounded-2xl border border-surface-variant shadow-xs hover:shadow-md transition-shadow flex flex-col relative overflow-hidden group">
          <div className="absolute top-2 right-2 p-2 opacity-10 group-hover:opacity-20 transition-opacity">
            <span className="material-symbols-outlined text-6xl text-primary">quiz</span>
          </div>
          <span className="text-on-surface-variant text-xs font-bold uppercase tracking-wider mb-4 relative z-10">
            Promedio General
          </span>
          <div className="mt-auto relative z-10 flex items-baseline">
            <span className="font-headline font-bold text-4xl text-on-surface tabular-nums">
              82
            </span>
            <span className="text-secondary text-lg font-semibold ml-1">/100</span>
          </div>
          <div className="w-full bg-surface-variant h-1.5 rounded-full mt-3 overflow-hidden">
            <div className="bg-primary-container h-full rounded-full" style={{ width: '82%' }} />
          </div>
        </div>

        {/* KPI 4 */}
        <div className="bg-surface-container-lowest p-6 rounded-2xl border border-surface-variant shadow-xs hover:shadow-md transition-shadow flex flex-col relative overflow-hidden group">
          <div className="absolute top-2 right-2 p-2 opacity-10 group-hover:opacity-20 transition-opacity">
            <span className="material-symbols-outlined text-6xl text-primary">schedule</span>
          </div>
          <span className="text-on-surface-variant text-xs font-bold uppercase tracking-wider mb-4 relative z-10">
            Horas de Capacitación
          </span>
          <div className="mt-auto relative z-10 flex items-baseline">
            <span className="font-headline font-bold text-4xl text-on-surface tabular-nums">
              1,450
            </span>
            <span className="text-secondary text-lg font-semibold ml-1">hrs</span>
          </div>
        </div>
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Bar Chart (Col-span 2) */}
        <div className="lg:col-span-2 bg-surface-container-lowest p-6 md:p-8 rounded-2xl border border-surface-variant shadow-xs flex flex-col min-h-[380px]">
          <div className="flex justify-between items-center mb-8">
            <div>
              <h3 className="font-headline font-bold text-lg md:text-xl text-on-surface">
                Progreso Mensual de Finalización
              </h3>
              <p className="text-xs text-secondary mt-0.5">Tasa de cumplimiento de módulos obligatorios por cohorte</p>
            </div>
            <button className="text-secondary hover:text-primary p-1 rounded-lg">
              <span className="material-symbols-outlined text-[20px]">more_vert</span>
            </button>
          </div>

          <div className="flex-1 flex items-end justify-between gap-4 md:gap-8 relative px-4 pb-6 pt-8">
            {/* Grid background lines */}
            <div className="absolute inset-0 flex flex-col justify-between pointer-events-none pb-6">
              <div className="w-full border-t border-outline-variant/60 border-dashed" />
              <div className="w-full border-t border-outline-variant/60 border-dashed" />
              <div className="w-full border-t border-outline-variant/60 border-dashed" />
              <div className="w-full border-t border-outline/40" />
            </div>

            {/* Y Axis Labels */}
            <div className="absolute left-0 top-0 h-full flex flex-col justify-between text-secondary text-[11px] font-mono pb-6 -translate-x-full pr-2">
              <span>100%</span>
              <span>66%</span>
              <span>33%</span>
              <span>0%</span>
            </div>

            {/* Bars */}
            {MONTHLY_COMPLETION_DATA.map((bar, idx) => {
              const isHovered = activeBarHover === idx;

              return (
                <div
                  key={bar.month}
                  onMouseEnter={() => setActiveBarHover(idx)}
                  className="flex flex-col items-center gap-2 flex-1 z-10 h-full justify-end relative group cursor-pointer"
                >
                  <div
                    className={`w-full max-w-[56px] rounded-t-lg transition-all relative ${
                      bar.isCurrent
                        ? 'bg-primary-container shadow-md'
                        : 'bg-primary-fixed hover:bg-primary-fixed-dim'
                    }`}
                    style={{ height: `${bar.rate}%` }}
                  >
                    {/* Tooltip */}
                    <div
                      className={`absolute -top-10 left-1/2 -translate-x-1/2 bg-inverse-surface text-inverse-on-surface text-xs font-bold py-1 px-2.5 rounded shadow-lg whitespace-nowrap transition-opacity ${
                        isHovered ? 'opacity-100 scale-100' : 'opacity-0 scale-95 pointer-events-none'
                      }`}
                    >
                      {bar.rate}%
                    </div>
                  </div>

                  <span
                    className={`text-xs ${
                      bar.isCurrent ? 'text-primary font-bold' : 'text-secondary font-medium'
                    }`}
                  >
                    {bar.month}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Donut Chart (Col-span 1) */}
        <div className="lg:col-span-1 bg-surface-container-lowest p-6 md:p-8 rounded-2xl border border-surface-variant shadow-xs flex flex-col items-center min-h-[380px]">
          <div className="w-full flex justify-between items-center mb-6">
            <h3 className="font-headline font-bold text-lg md:text-xl text-on-surface">
              Distribución por Departamento
            </h3>
            <button className="text-secondary hover:text-primary p-1 rounded-lg">
              <span className="material-symbols-outlined text-[20px]">more_vert</span>
            </button>
          </div>

          {/* Conic Gradient Donut representation matching screenshot */}
          <div
            className="relative w-48 h-48 rounded-full flex items-center justify-center my-auto shadow-inner transition-transform hover:scale-102"
            style={{
              background:
                'conic-gradient(from 0deg, #ff6600 0% 45%, #a33e00 45% 75%, #ffb596 75% 90%, #e2dfde 90% 100%)',
            }}
          >
            <div className="w-32 h-32 bg-surface-container-lowest rounded-full flex flex-col items-center justify-center shadow-xs">
              <span className="font-headline font-bold text-3xl text-on-surface tabular-nums">
                124
              </span>
              <span className="text-[11px] font-bold text-secondary uppercase tracking-widest mt-0.5">
                Total
              </span>
            </div>
          </div>

          <div className="flex flex-col gap-2 mt-6 w-full pt-4 border-t border-surface-variant">
            {DEPARTMENT_DISTRIBUTION.map((item) => (
              <div key={item.name} className="flex items-center justify-between text-xs py-0.5">
                <div className="flex items-center gap-2">
                  <span
                    className="w-3.5 h-3.5 rounded"
                    style={{ backgroundColor: item.color }}
                  />
                  <span className="font-medium text-on-surface">{item.name}</span>
                </div>
                <span className="font-bold text-on-surface-variant tabular-nums">
                  {item.percentage}%
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Module Performance Table */}
      <div className="bg-surface-container-lowest rounded-2xl border border-surface-variant shadow-xs overflow-hidden flex flex-col">
        <div className="p-6 border-b border-surface-variant flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-surface-bright">
          <h3 className="font-headline font-bold text-lg md:text-xl text-on-surface">
            Rendimiento por Módulo
          </h3>
          <div className="flex items-center gap-3 w-full sm:w-auto">
            <div className="relative flex-1 sm:w-64">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-secondary text-[16px]">
                search
              </span>
              <input
                type="text"
                value={moduleSearch}
                onChange={(e) => setModuleSearch(e.target.value)}
                placeholder="Buscar módulo..."
                className="pl-9 pr-3 py-1.5 border border-outline-variant rounded-lg bg-surface text-xs focus:border-primary focus:ring-1 focus:ring-primary w-full outline-none"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-surface-variant bg-surface-container-low/50">
                <th className="py-3 px-6 text-xs font-semibold text-secondary uppercase tracking-wider">
                  Nombre del Módulo
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-secondary uppercase tracking-wider">
                  Promedio
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-secondary uppercase tracking-wider">
                  Completados
                </th>
                <th className="py-3 px-6 text-xs font-semibold text-secondary uppercase tracking-wider text-right">
                  Acción
                </th>
              </tr>
            </thead>
            <tbody className="text-xs divide-y divide-surface-variant">
              {filteredModules.map((module) => (
                <tr
                  key={module.name}
                  className="hover:bg-surface-container-low transition-colors group bg-white"
                >
                  <td className="py-4 px-6 font-bold flex items-center gap-3">
                    <span
                      className="p-2 rounded-lg text-primary shrink-0"
                      style={{ backgroundColor: module.bgColor }}
                    >
                      <span className="material-symbols-outlined text-[20px]">{module.icon}</span>
                    </span>
                    <span className="text-on-surface">{module.name}</span>
                  </td>
                  <td className="py-4 px-6">
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-sm tabular-nums">
                        {module.score}
                        <span className="text-secondary text-xs font-normal">/100</span>
                      </span>
                      <div className="w-24 bg-surface-variant h-1.5 rounded-full overflow-hidden hidden sm:block">
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${module.score}%`,
                            backgroundColor: module.color,
                          }}
                        />
                      </div>
                    </div>
                  </td>
                  <td className="py-4 px-6">
                    <span className="bg-surface-container px-2.5 py-1 rounded-full font-bold text-[11px] tabular-nums">
                      {module.completed}
                    </span>
                  </td>
                  <td className="py-4 px-6 text-right">
                    <button
                      onClick={() => onNavigate('lesson-video')}
                      className="text-tertiary hover:underline font-semibold text-xs inline-flex items-center gap-1 cursor-pointer"
                    >
                      <span>Ver Detalles</span>
                      <span className="material-symbols-outlined text-[14px]">arrow_forward</span>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
