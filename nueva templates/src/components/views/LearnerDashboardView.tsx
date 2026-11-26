import React from 'react';
import { ActiveScreen, CertificateItem } from '../../types';

interface LearnerDashboardViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onSelectCategory: (category: string) => void;
  onOpenCertificate: (cert: CertificateItem) => void;
}

export const LearnerDashboardView: React.FC<LearnerDashboardViewProps> = ({
  onNavigate,
  onSelectCategory,
  onOpenCertificate,
}) => {
  const dummyCertificate: CertificateItem = {
    id: 'cert-log-1',
    title: 'Fundamentos de Logística Humanitaria',
    issueDate: '02 Oct 2024',
    verificationCode: 'NRC-LOG-2024-819',
    recipient: 'Alex Santos',
    grade: 'Aprobado con Excelencia (96%)',
    hours: 10,
  };

  const categories = [
    { name: 'Logística', count: '12 cursos', icon: 'local_shipping', filterKey: 'Logística & Flotas' },
    { name: 'RRHH', count: '8 cursos', icon: 'groups', filterKey: 'Ética & Protección' },
    { name: 'Seguridad', count: '5 cursos requeridos', icon: 'security', filterKey: 'Seguridad & Protección' },
    { name: 'Finanzas', count: '10 cursos', icon: 'payments', filterKey: 'Finanzas & Subvenciones' },
    { name: 'Compliance', count: '3 módulos anuales', icon: 'policy', filterKey: 'Ética & Protección' },
  ];

  return (
    <div className="max-w-[1200px] mx-auto w-full flex flex-col gap-10 pb-16">
      {/* Greeting Header */}
      <header className="flex flex-col gap-1">
        <h1 className="font-headline font-bold text-3xl md:text-4xl text-on-surface tracking-tight">
          Bienvenido de nuevo, Alex
        </h1>
        <p className="text-base md:text-lg text-on-surface-variant font-normal">
          Aquí tienes un resumen de tu progreso y las próximas tareas de formación.
        </p>
      </header>

      {/* Continue Learning Bento Grid */}
      <section className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <h2 className="font-headline font-bold text-xl md:text-2xl text-on-surface">
            Continuar aprendiendo
          </h2>
          <button
            onClick={() => onNavigate('my-learning')}
            className="text-sm font-semibold text-primary hover:underline cursor-pointer"
          >
            Ver todo mi aprendizaje
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Primary Video Card (Spans 8 cols) */}
          <div
            onClick={() => onNavigate('lesson-video')}
            className="lg:col-span-8 bg-surface-container-lowest rounded-xl border border-surface-variant overflow-hidden group cursor-pointer shadow-[0_4px_20px_rgba(0,0,0,0.03)] hover:shadow-[0_4px_20px_rgba(0,0,0,0.08)] transition-all duration-300 flex flex-col"
          >
            <div className="relative aspect-video bg-surface-container w-full overflow-hidden">
              <div
                className="absolute inset-0 bg-cover bg-center transition-transform duration-700 group-hover:scale-105"
                style={{
                  backgroundImage: `url('https://lh3.googleusercontent.com/aida-public/AB6AXuDFbkZD_BsvSbeyw7h5-5BZuaXYZyp2jnPDt91gWjos_oiFdsX1NI2BHQfsHuSv8kOdRU-MUDTEs3FozHRjqJ8i26RsNW53MGVFA56lOJBxy_ekWLvqCE3sAtXIZA0JpfgWRE13stOwiNkzfCpqlcsoaed1RZxDcncxQEkFtLQ9iVa3IJTgr8xqTVC-TX9hJNkfBjx0c82X15H8H52j2MRIA7nGSev08mi4sgaFPOjchuo0-O5bYgjX')`,
                }}
              />
              <div className="absolute inset-0 bg-black/35 group-hover:bg-black/20 transition-colors" />

              {/* Play Button Overlay */}
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="w-16 h-16 bg-surface-container-lowest/90 backdrop-blur-sm rounded-full flex items-center justify-center text-primary-container shadow-lg transform group-hover:scale-110 transition-transform">
                  <span className="material-symbols-outlined fill text-[32px]">play_arrow</span>
                </div>
              </div>

              {/* Time Remaining Chip */}
              <div className="absolute top-4 left-4 bg-surface-container-lowest/90 backdrop-blur-md px-2.5 py-1 rounded-md text-on-surface text-xs font-semibold flex items-center gap-1.5 shadow-sm">
                <span className="material-symbols-outlined text-[14px]">timer</span>
                12 min restantes
              </div>
            </div>

            <div className="p-6 flex flex-col flex-1">
              <div className="flex items-center gap-2 mb-2">
                <span className="px-2 py-0.5 bg-surface-container rounded text-on-surface-variant text-[11px] font-bold uppercase tracking-wider">
                  Módulo 3
                </span>
                <span className="text-on-surface-variant text-xs font-medium">
                  • Protocolos de Seguridad
                </span>
              </div>
              <h3 className="font-headline font-bold text-xl text-on-surface mb-6">
                Gestión de Riesgos en Entornos Hostiles
              </h3>

              {/* Progress Bar */}
              <div className="mt-auto">
                <div className="flex justify-between items-end mb-2">
                  <span className="text-xs text-on-surface-variant font-medium">Progreso del curso</span>
                  <span className="text-sm font-bold text-primary-container">68%</span>
                </div>
                <div className="w-full h-2.5 bg-surface-variant rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary-container rounded-full transition-all duration-500"
                    style={{ width: '68%' }}
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Secondary Bento Cards (Spans 4 cols, stacked vertically) */}
          <div className="lg:col-span-4 flex flex-col gap-6">
            {/* Pending Assignment */}
            <div className="bg-surface-container-lowest rounded-xl border border-surface-variant p-6 shadow-[0_4px_20px_rgba(0,0,0,0.03)] flex-1 flex flex-col">
              <div className="w-10 h-10 rounded-full bg-error-container text-on-error-container flex items-center justify-center mb-3">
                <span className="material-symbols-outlined text-[20px]">assignment_late</span>
              </div>
              <h4 className="font-headline font-bold text-base text-on-surface mb-1">
                Evaluación Pendiente
              </h4>
              <p className="text-xs text-on-surface-variant mb-6 leading-relaxed flex-1">
                Código de Conducta Anual: Debe completarse antes del 15 de Noviembre para revalidar credenciales de despliegue.
              </p>
              <button
                onClick={() => onNavigate('quiz')}
                className="w-full bg-primary-container text-on-primary text-xs font-bold py-2.5 px-4 rounded-lg hover:bg-primary transition-colors cursor-pointer shadow-sm active:scale-95 duration-150"
              >
                Comenzar Evaluación
              </button>
            </div>

            {/* Certificate Ready */}
            <div className="bg-tertiary-fixed rounded-xl border border-tertiary-fixed-dim/70 p-6 shadow-[0_4px_20px_rgba(0,0,0,0.03)] flex-1 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <span className="material-symbols-outlined text-tertiary text-[28px]">
                    workspace_premium
                  </span>
                  <span className="px-2 py-0.5 bg-surface-container-lowest/60 rounded-md text-tertiary text-[11px] font-bold uppercase tracking-wider">
                    Nuevo
                  </span>
                </div>
                <h4 className="font-headline font-bold text-base text-on-tertiary-container mb-1">
                  Certificado Disponible
                </h4>
                <p className="text-xs text-on-tertiary-container opacity-85 leading-relaxed">
                  Has completado exitosamente "Fundamentos de Logística Humanitaria".
                </p>
              </div>

              <button
                onClick={() => onOpenCertificate(dummyCertificate)}
                className="mt-4 text-tertiary font-bold text-xs flex items-center gap-1.5 hover:underline w-fit cursor-pointer"
              >
                <span>Descargar PDF</span>
                <span className="material-symbols-outlined text-[16px]">download</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Explore Categories */}
      <section className="flex flex-col gap-4">
        <h2 className="font-headline font-bold text-xl md:text-2xl text-on-surface">
          Explorar Categorías
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {categories.map((cat) => (
            <div
              key={cat.name}
              onClick={() => {
                onSelectCategory(cat.filterKey);
                onNavigate('catalog');
              }}
              className="bg-surface-container-lowest p-5 rounded-xl border border-surface-variant shadow-[0_4px_20px_rgba(0,0,0,0.02)] hover:shadow-[0_4px_20px_rgba(0,0,0,0.08)] hover:-translate-y-1 transition-all duration-200 group flex flex-col items-start gap-3 cursor-pointer"
            >
              <div className="w-12 h-12 rounded-lg bg-surface-container-high flex items-center justify-center text-on-surface group-hover:bg-primary group-hover:text-on-primary transition-colors">
                <span className="material-symbols-outlined text-[24px]">{cat.icon}</span>
              </div>
              <div>
                <h3 className="font-headline font-bold text-sm text-on-surface group-hover:text-primary transition-colors">
                  {cat.name}
                </h3>
                <p className="text-xs text-on-surface-variant mt-0.5">{cat.count}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
