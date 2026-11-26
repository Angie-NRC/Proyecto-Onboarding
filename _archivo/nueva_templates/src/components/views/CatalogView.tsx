import React, { useState } from 'react';
import { ActiveScreen, Course } from '../../types';
import { INITIAL_COURSES } from '../../data/mockData';

interface CatalogViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onEnrollCourse: (course: Course) => void;
  initialCategoryFilter?: string;
}

export const CatalogView: React.FC<CatalogViewProps> = ({
  onNavigate,
  onEnrollCourse,
  initialCategoryFilter = '',
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedDept, setSelectedDept] = useState(initialCategoryFilter || 'all');
  const [selectedLevel, setSelectedLevel] = useState('all');
  const [selectedDuration, setSelectedDuration] = useState('all');
  const [selectedStatus, setSelectedStatus] = useState('all');
  const [currentPage, setCurrentPage] = useState(1);

  const heroCourse = INITIAL_COURSES.find((c) => c.id === 'c-hero') || INITIAL_COURSES[0];
  const gridCourses = INITIAL_COURSES.filter((c) => c.id !== 'c-hero');

  // Filter logic
  const filteredCourses = gridCourses.filter((course) => {
    const matchesSearch =
      course.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      course.description.toLowerCase().includes(searchTerm.toLowerCase()) ||
      course.category.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesDept =
      selectedDept === 'all' ||
      course.category.toLowerCase().includes(selectedDept.toLowerCase()) ||
      course.department.toLowerCase().includes(selectedDept.toLowerCase());

    const matchesLevel = selectedLevel === 'all' || course.level === selectedLevel;

    const matchesDuration =
      selectedDuration === 'all' ||
      (selectedDuration === 'short' && course.durationHours < 2) ||
      (selectedDuration === 'medium' && course.durationHours >= 2 && course.durationHours <= 3.5) ||
      (selectedDuration === 'long' && course.durationHours > 3.5);

    const matchesStatus =
      selectedStatus === 'all' ||
      (selectedStatus === 'in_progress' && (course.progress || 0) > 0) ||
      (selectedStatus === 'not_enrolled' && !(course.progress || 0));

    return matchesSearch && matchesDept && matchesLevel && matchesDuration && matchesStatus;
  });

  return (
    <div className="max-w-7xl mx-auto w-full flex flex-col gap-10 pb-16">
      {/* Exploration Header & Advanced Search */}
      <section className="flex flex-col gap-5">
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center gap-2 text-on-surface-variant text-xs font-bold uppercase tracking-wider">
            <span className="w-2 h-2 rounded-full bg-primary-container animate-pulse" />
            <span>Catálogo Formativo NRC • Despliegue 2024</span>
          </div>
          <h1 className="font-headline font-bold text-3xl md:text-4xl text-on-surface tracking-tight">
            Explorar Cursos y Capacitaciones
          </h1>
          <p className="text-sm md:text-base text-secondary max-w-3xl leading-relaxed">
            Encuentra programas formativos, protocolos humanitarios y certificaciones oficiales para el personal de NRC en misiones globales y oficinas nacionales.
          </p>
        </div>

        {/* Search Bar & Filter Palette */}
        <div className="bg-surface-container-lowest p-6 rounded-2xl shadow-sm border border-surface-variant flex flex-col gap-4">
          {/* Main search and button */}
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <span className="material-symbols-outlined absolute left-4 top-1/2 -translate-y-1/2 text-on-surface-variant text-[22px]">
                search
              </span>
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Buscar por título, temática, área o palabra clave..."
                className="w-full pl-12 pr-4 py-3 bg-surface-container-low rounded-xl text-sm font-medium text-on-surface placeholder:text-secondary focus:bg-surface-container-lowest focus:ring-2 focus:ring-primary-container focus:outline-none transition-all"
              />
            </div>
            <button
              onClick={() => {}}
              className="px-6 py-3 bg-primary-container text-on-primary font-bold text-xs rounded-xl flex items-center justify-center gap-2 hover:bg-primary transition-colors shadow-sm cursor-pointer active:scale-95 duration-150"
            >
              <span className="material-symbols-outlined text-[20px]">manage_search</span>
              <span>Buscar Cursos</span>
            </button>
          </div>

          {/* Filter Selectors Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
            {/* Filter: Department */}
            <div className="flex flex-col gap-1">
              <label className="text-[11px] font-bold text-secondary uppercase tracking-wider">
                Área / Departamento
              </label>
              <select
                value={selectedDept}
                onChange={(e) => setSelectedDept(e.target.value)}
                className="w-full bg-surface-container-low text-on-surface py-2 px-3 rounded-lg text-xs font-medium focus:bg-surface-container-lowest outline-none border border-surface-variant cursor-pointer"
              >
                <option value="all">Todas las áreas</option>
                <option value="Operaciones">Operaciones en Terreno</option>
                <option value="Logística">Logística y Suministros</option>
                <option value="Seguridad">Seguridad y Protección</option>
                <option value="Ética">Ética & Protección (PSEA)</option>
                <option value="Finanzas">Finanzas Humanitarias</option>
              </select>
            </div>

            {/* Filter: Level */}
            <div className="flex flex-col gap-1">
              <label className="text-[11px] font-bold text-secondary uppercase tracking-wider">
                Nivel / Requerimiento
              </label>
              <select
                value={selectedLevel}
                onChange={(e) => setSelectedLevel(e.target.value)}
                className="w-full bg-surface-container-low text-on-surface py-2 px-3 rounded-lg text-xs font-medium focus:bg-surface-container-lowest outline-none border border-surface-variant cursor-pointer"
              >
                <option value="all">Todos los niveles</option>
                <option value="Básico">Básico / Introductorio</option>
                <option value="Intermedio">Intermedio</option>
                <option value="Avanzado">Avanzado</option>
              </select>
            </div>

            {/* Filter: Duration */}
            <div className="flex flex-col gap-1">
              <label className="text-[11px] font-bold text-secondary uppercase tracking-wider">
                Duración Estimada
              </label>
              <select
                value={selectedDuration}
                onChange={(e) => setSelectedDuration(e.target.value)}
                className="w-full bg-surface-container-low text-on-surface py-2 px-3 rounded-lg text-xs font-medium focus:bg-surface-container-lowest outline-none border border-surface-variant cursor-pointer"
              >
                <option value="all">Cualquier duración</option>
                <option value="short">&lt; 2 horas</option>
                <option value="medium">2 - 3.5 horas</option>
                <option value="long">&gt; 3.5 horas</option>
              </select>
            </div>

            {/* Filter: Status */}
            <div className="flex flex-col gap-1">
              <label className="text-[11px] font-bold text-secondary uppercase tracking-wider">
                Estado de Inscripción
              </label>
              <select
                value={selectedStatus}
                onChange={(e) => setSelectedStatus(e.target.value)}
                className="w-full bg-surface-container-low text-on-surface py-2 px-3 rounded-lg text-xs font-medium focus:bg-surface-container-lowest outline-none border border-surface-variant cursor-pointer"
              >
                <option value="all">Todos los estados</option>
                <option value="not_enrolled">No inscritos</option>
                <option value="in_progress">En progreso</option>
              </select>
            </div>
          </div>

          {/* Quick topic chips */}
          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-surface-variant">
            <span className="text-xs text-secondary font-medium mr-1">Temas frecuentes:</span>
            {[
              { label: 'Seguridad en Terreno', icon: 'shield', key: 'Seguridad' },
              { label: 'Principios Humanitarios', icon: 'gavel', key: 'Ética' },
              { label: 'Cadena de Suministros', icon: 'local_shipping', key: 'Logística' },
              { label: 'Primeros Auxilios Psicológicos', icon: 'psychology', key: 'Salud Mental' },
            ].map((tag) => (
              <button
                key={tag.label}
                onClick={() => setSelectedDept(tag.key)}
                className={`px-3 py-1 rounded-full text-xs font-medium transition-all flex items-center gap-1.5 cursor-pointer ${
                  selectedDept === tag.key
                    ? 'bg-primary-container text-on-primary font-bold shadow-xs'
                    : 'bg-surface-container-high hover:bg-surface-variant text-on-surface'
                }`}
              >
                <span className="material-symbols-outlined text-[15px]">{tag.icon}</span>
                <span>{tag.label}</span>
              </button>
            ))}
            {selectedDept !== 'all' && (
              <button
                onClick={() => setSelectedDept('all')}
                className="text-xs text-primary font-semibold hover:underline ml-2"
              >
                Limpiar filtro
              </button>
            )}
          </div>
        </div>
      </section>

      {/* Featured Hero Banner */}
      <section className="relative overflow-hidden rounded-2xl bg-surface-container-lowest border border-surface-variant shadow-md">
        <div className="grid grid-cols-1 lg:grid-cols-12 min-h-[340px]">
          {/* Left Content */}
          <div className="lg:col-span-7 p-6 lg:p-8 flex flex-col justify-between z-10">
            <div className="flex flex-col gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="px-2.5 py-1 bg-error-container text-on-error-container text-[11px] font-bold rounded uppercase tracking-wide flex items-center gap-1">
                  <span className="material-symbols-outlined text-[14px]">emergency</span>
                  Requerido para despliegue en terreno
                </span>
                <span className="px-2.5 py-1 bg-surface-container-high text-on-surface-variant text-[11px] font-semibold rounded">
                  Seguridad & Protección
                </span>
              </div>

              <h2 className="font-headline font-bold text-2xl lg:text-3xl text-on-surface leading-tight">
                {heroCourse.title}
              </h2>

              <p className="text-xs md:text-sm text-secondary line-clamp-3 max-w-xl leading-relaxed">
                {heroCourse.description}
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-on-surface-variant">
                <div className="flex items-center gap-1">
                  <span className="material-symbols-outlined text-[18px] text-primary">schedule</span>
                  <span className="font-bold text-on-surface">3.5 horas</span>
                </div>
                <div className="flex items-center gap-1">
                  <span className="material-symbols-outlined text-[18px] text-primary">auto_stories</span>
                  <span>4 módulos interactivos</span>
                </div>
                <div className="flex items-center gap-1">
                  <span className="material-symbols-outlined text-[18px] text-primary">verified</span>
                  <span>Certificación Oficial NRC</span>
                </div>
                <div className="flex items-center gap-1 text-primary font-bold">
                  <span className="material-symbols-outlined text-[18px] fill">star</span>
                  <span>4.9 (1,240 valoraciones)</span>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-6">
              <button
                onClick={() => onEnrollCourse(heroCourse)}
                className="px-6 py-2.5 bg-primary-container text-on-primary text-xs font-bold rounded-lg flex items-center justify-center gap-2 hover:bg-primary transition-colors shadow-sm cursor-pointer active:scale-95 duration-150"
              >
                <span className="material-symbols-outlined text-[18px]">how_to_reg</span>
                <span>Inscribirme ahora</span>
              </button>
              <button
                onClick={() => onNavigate('lesson-video')}
                className="px-4 py-2.5 bg-surface-container-low text-on-surface text-xs font-semibold rounded-lg flex items-center justify-center gap-2 hover:bg-surface-container-high transition-colors cursor-pointer"
              >
                <span className="material-symbols-outlined text-[18px]">info</span>
                <span>Ver detalles del temario</span>
              </button>
            </div>
          </div>

          {/* Right Visual Image */}
          <div className="lg:col-span-5 relative min-h-[220px] lg:min-h-full">
            <div
              className="absolute inset-0 bg-cover bg-center"
              style={{
                backgroundImage: `url('https://lh3.googleusercontent.com/aida-public/AB6AXuAPX12YY0Unlh3inOzeDi8Aq2n11IqXl5LrWiYqsOmR_Gn3kRhPQhkSuiq-eQqERGXN4G7bgUGvGvpGqkDRxarIL1Gy9JkQaLA7Z6HssxtbKevj4briSjZNevptU5PmbI2on-IHEyG2FpWAjMZ6laHug5pUTHwJppaTcjTHzIW4WBCz_Kj3zk-Gtuf3rRxLsdTIswyqQVjnP8r7D_ebbn0wJhwMrE5NA5-TiX0QPe0q_cN4pkIpZ4y4')`,
              }}
            />
            <div className="absolute inset-0 bg-gradient-to-t lg:bg-gradient-to-r from-surface-container-lowest via-transparent to-transparent opacity-90 lg:opacity-75" />
            <div className="absolute bottom-4 right-4 bg-surface-container-lowest/90 backdrop-blur-sm px-3 py-1.5 rounded-lg flex items-center gap-2 text-on-surface text-xs font-bold shadow-sm">
              <span className="material-symbols-outlined text-primary text-[16px]">school</span>
              <span>Actualizado 2024 • Norma Sphere</span>
            </div>
          </div>
        </div>
      </section>

      {/* Main Layout: Courses Grid + Sidebar */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start">
        {/* Left: Course Grid (xl:col-span-9) */}
        <div className="xl:col-span-9 flex flex-col gap-6">
          {/* Results count & Sort */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-surface-container-lowest px-6 py-3 rounded-xl border border-surface-variant shadow-xs">
            <div className="flex items-center gap-2">
              <span className="font-headline font-bold text-lg text-on-surface">
                {filteredCourses.length}
              </span>
              <span className="text-xs text-secondary font-medium">
                cursos disponibles para tu perfil
              </span>
            </div>

            <div className="flex items-center gap-2">
              <label className="text-xs text-secondary font-medium whitespace-nowrap">
                Ordenar por:
              </label>
              <select className="bg-surface-container-low text-on-surface py-1.5 px-3 rounded-lg text-xs font-medium outline-none border border-surface-variant/60 cursor-pointer">
                <option>Más relevantes para mi rol</option>
                <option>Recién añadidos</option>
                <option>Mayor calificación</option>
                <option>Menor duración</option>
              </select>
            </div>
          </div>

          {/* 3-Column Courses Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredCourses.map((course) => (
              <article
                key={course.id}
                className="bg-surface-container-lowest rounded-2xl border border-surface-variant overflow-hidden shadow-xs hover:shadow-md transition-shadow flex flex-col justify-between group"
              >
                <div>
                  <div className="relative h-44 w-full overflow-hidden bg-surface-container">
                    <img
                      src={course.thumbnail}
                      alt={course.title}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                      referrerPolicy="no-referrer"
                    />

                    {/* Category Chip */}
                    <div className="absolute top-3 left-3 flex flex-wrap gap-1">
                      <span className="bg-surface-container-lowest/90 backdrop-blur-sm text-on-surface text-[11px] font-bold px-2.5 py-0.5 rounded-md shadow-xs">
                        {course.category}
                      </span>
                    </div>

                    {/* Status Badge */}
                    <div className="absolute top-3 right-3">
                      {course.progress ? (
                        <span className="bg-tertiary-fixed text-on-tertiary-fixed text-[11px] font-semibold px-2 py-0.5 rounded-md shadow-xs">
                          En progreso
                        </span>
                      ) : course.isMandatory ? (
                        <span className="bg-primary-fixed text-on-primary-fixed text-[11px] font-bold px-2 py-0.5 rounded-md shadow-xs">
                          Obligatorio
                        </span>
                      ) : course.hasCertificate ? (
                        <span className="bg-surface-container-high text-on-surface text-[11px] font-medium px-2 py-0.5 rounded-md shadow-xs">
                          Certificado
                        </span>
                      ) : null}
                    </div>

                    {/* Locked overlay */}
                    {course.isLocked && (
                      <div className="absolute inset-0 bg-inverse-surface/50 backdrop-blur-2xs flex items-center justify-center p-3 text-center">
                        <span className="bg-inverse-surface/90 text-inverse-on-surface text-xs font-bold px-3 py-1.5 rounded-full flex items-center gap-1.5">
                          <span className="material-symbols-outlined text-[16px]">lock</span>
                          {course.requiredPrerequisite}
                        </span>
                      </div>
                    )}
                  </div>

                  <div className="p-5 flex flex-col gap-2">
                    <div className="flex items-center justify-between text-secondary text-xs">
                      <span>{course.level} • {course.lessonsCount} Lecciones</span>
                      <div className="flex items-center gap-0.5 text-primary font-bold">
                        <span className="material-symbols-outlined text-[15px] fill">star</span>
                        <span>{course.rating}</span>
                      </div>
                    </div>

                    <h3 className="font-headline font-bold text-base text-on-surface line-clamp-2 leading-snug">
                      {course.title}
                    </h3>

                    <p className="text-xs text-secondary line-clamp-2 leading-relaxed">
                      {course.description}
                    </p>

                    {/* Progress Bar if enrolled */}
                    {course.progress ? (
                      <div className="mt-2 flex flex-col gap-1">
                        <div className="flex justify-between text-xs">
                          <span className="text-secondary font-medium">Avance</span>
                          <span className="text-primary font-bold">{course.progress}%</span>
                        </div>
                        <div className="w-full h-1.5 bg-surface-container-high rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary-container rounded-full"
                            style={{ width: `${course.progress}%` }}
                          />
                        </div>
                      </div>
                    ) : (
                      <div className="flex items-center gap-3 mt-2 text-on-surface-variant text-xs">
                        <span className="flex items-center gap-1">
                          <span className="material-symbols-outlined text-[15px]">schedule</span>
                          {course.durationHours} hrs
                        </span>
                        <span className="flex items-center gap-1">
                          <span className="material-symbols-outlined text-[15px]">verified</span>
                          Certificado
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                <div className="p-5 pt-0">
                  {course.isLocked ? (
                    <button
                      disabled
                      className="w-full py-2 bg-surface-container text-secondary text-xs font-semibold rounded-lg flex items-center justify-center gap-1.5 cursor-not-allowed"
                    >
                      <span className="material-symbols-outlined text-[16px]">lock</span>
                      <span>Bloqueado (Completar nivel 1)</span>
                    </button>
                  ) : course.progress ? (
                    <button
                      onClick={() => onNavigate('lesson-video')}
                      className="w-full py-2.5 bg-primary-container text-on-primary text-xs font-bold rounded-lg flex items-center justify-center gap-1.5 hover:bg-primary transition-colors cursor-pointer shadow-sm"
                    >
                      <span className="material-symbols-outlined text-[18px]">play_circle</span>
                      <span>Continuar Curso</span>
                    </button>
                  ) : (
                    <button
                      onClick={() => onEnrollCourse(course)}
                      className="w-full py-2 bg-surface-container-low hover:bg-surface-container-high text-on-surface text-xs font-semibold rounded-lg flex items-center justify-center gap-1.5 transition-colors cursor-pointer border border-surface-variant"
                    >
                      <span className="material-symbols-outlined text-[18px]">add_circle_outline</span>
                      <span>Inscribirme</span>
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>

          {/* Pagination Controls */}
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-4 border-t border-surface-variant">
            <span className="text-xs text-secondary">
              Mostrando <strong className="text-on-surface font-semibold">{filteredCourses.length}</strong> de <strong className="text-on-surface font-semibold">38</strong> cursos disponibles
            </span>

            <div className="flex items-center gap-1">
              <button
                disabled={currentPage === 1}
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                className="w-8 h-8 rounded-lg bg-surface-container-lowest text-secondary flex items-center justify-center hover:bg-surface-container border border-surface-variant disabled:opacity-40"
              >
                <span className="material-symbols-outlined text-[18px]">chevron_left</span>
              </button>
              <button className="w-8 h-8 rounded-lg bg-primary text-on-primary text-xs font-bold flex items-center justify-center shadow-xs">
                1
              </button>
              <button
                onClick={() => setCurrentPage(2)}
                className="w-8 h-8 rounded-lg bg-surface-container-lowest text-on-surface text-xs font-medium flex items-center justify-center hover:bg-surface-container border border-surface-variant"
              >
                2
              </button>
              <button
                onClick={() => setCurrentPage(3)}
                className="w-8 h-8 rounded-lg bg-surface-container-lowest text-on-surface text-xs font-medium flex items-center justify-center hover:bg-surface-container border border-surface-variant"
              >
                3
              </button>
              <span className="px-1 text-secondary text-xs">...</span>
              <button
                onClick={() => setCurrentPage(7)}
                className="w-8 h-8 rounded-lg bg-surface-container-lowest text-on-surface text-xs font-medium flex items-center justify-center hover:bg-surface-container border border-surface-variant"
              >
                7
              </button>
              <button
                onClick={() => setCurrentPage((p) => p + 1)}
                className="w-8 h-8 rounded-lg bg-surface-container-lowest text-secondary flex items-center justify-center hover:bg-surface-container border border-surface-variant"
              >
                <span className="material-symbols-outlined text-[18px]">chevron_right</span>
              </button>
            </div>
          </div>
        </div>

        {/* Right Sidebar: Routes & Active Courses (xl:col-span-3) */}
        <aside className="xl:col-span-3 flex flex-col gap-6">
          {/* Widget 1: Recommended Learning Routes */}
          <div className="bg-surface-container-lowest p-6 rounded-2xl border border-surface-variant shadow-xs flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <span className="material-symbols-outlined text-primary text-[20px]">route</span>
                <h3 className="font-headline font-bold text-sm text-on-surface">
                  Rutas Recomendadas
                </h3>
              </div>
              <span className="bg-primary-fixed text-on-primary-fixed text-[10px] font-bold px-2 py-0.5 rounded uppercase">
                Field Ops
              </span>
            </div>

            <p className="text-xs text-secondary leading-relaxed">
              Itinerarios estructurados para certificar competencias operativas antes del próximo despliegue.
            </p>

            <div className="flex flex-col gap-2.5">
              <div
                onClick={() => onNavigate('lesson-video')}
                className="p-3 bg-surface-container-low hover:bg-surface-container rounded-xl transition-colors flex flex-col gap-1 cursor-pointer group"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-on-surface group-hover:text-primary transition-colors">
                    Misión de Emergencia Nivel 1
                  </span>
                  <span className="material-symbols-outlined text-secondary text-[16px] group-hover:translate-x-0.5 transition-transform">
                    arrow_forward
                  </span>
                </div>
                <div className="flex items-center gap-2 text-secondary text-[11px]">
                  <span>3 cursos</span> • <span>9.5 horas en total</span>
                </div>
                <div className="w-full h-1 bg-surface-container-high rounded-full overflow-hidden mt-1">
                  <div className="h-full bg-primary-container rounded-full" style={{ width: '33%' }} />
                </div>
              </div>

              <div className="p-3 bg-surface-container-low hover:bg-surface-container rounded-xl transition-colors flex flex-col gap-1 cursor-pointer group">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-on-surface group-hover:text-primary transition-colors">
                    Liderazgo Humanitario y Resiliencia
                  </span>
                  <span className="material-symbols-outlined text-secondary text-[16px] group-hover:translate-x-0.5 transition-transform">
                    arrow_forward
                  </span>
                </div>
                <div className="flex items-center gap-2 text-secondary text-[11px]">
                  <span>5 cursos</span> • <span>14.0 horas</span>
                </div>
                <div className="w-full h-1 bg-surface-container-high rounded-full overflow-hidden mt-1">
                  <div className="h-full bg-surface-variant rounded-full" style={{ width: '0%' }} />
                </div>
              </div>

              <div className="p-3 bg-surface-container-low hover:bg-surface-container rounded-xl transition-colors flex flex-col gap-1 cursor-pointer group">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-on-surface group-hover:text-primary transition-colors">
                    Negociación Humanitaria de Acceso
                  </span>
                  <span className="material-symbols-outlined text-secondary text-[16px] group-hover:translate-x-0.5 transition-transform">
                    arrow_forward
                  </span>
                </div>
                <div className="flex items-center gap-2 text-secondary text-[11px]">
                  <span>4 cursos</span> • <span>11.0 horas</span>
                </div>
                <div className="w-full h-1 bg-surface-container-high rounded-full overflow-hidden mt-1">
                  <div className="h-full bg-surface-variant rounded-full" style={{ width: '0%' }} />
                </div>
              </div>
            </div>
          </div>

          {/* Widget 2: Active Courses Quick Access */}
          <div className="bg-surface-container-lowest p-6 rounded-2xl border border-surface-variant shadow-xs flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <span className="material-symbols-outlined text-primary text-[20px]">school</span>
                <h3 className="font-headline font-bold text-sm text-on-surface">
                  Mis Cursos Activos
                </h3>
              </div>
              <span className="text-primary font-bold text-xs">2 en curso</span>
            </div>

            <div className="flex flex-col gap-2.5">
              <div
                onClick={() => onNavigate('lesson-video')}
                className="p-3 bg-surface-container-low rounded-xl flex flex-col gap-1 cursor-pointer hover:bg-surface-container transition-colors"
              >
                <div className="flex items-center justify-between text-on-surface text-xs font-bold">
                  <span className="truncate pr-2">Cadena de Suministros</span>
                  <span className="text-primary">65%</span>
                </div>
                <p className="text-[11px] text-secondary">
                  Siguiente: Lección 5: Gestión de Inventario Crítico
                </p>
                <span className="text-primary font-semibold text-xs inline-flex items-center gap-1 mt-1">
                  Continuar lección
                  <span className="material-symbols-outlined text-[14px]">arrow_forward</span>
                </span>
              </div>
            </div>

            <button
              onClick={() => onNavigate('my-learning')}
              className="text-center text-xs font-semibold text-secondary hover:text-primary transition-colors py-1 cursor-pointer"
            >
              Ir a Mi Panel de Formación Personal →
            </button>
          </div>

          {/* Widget 3: Pedagogical Support */}
          <div className="bg-surface-container p-6 rounded-2xl border border-surface-variant/80 flex flex-col gap-2">
            <div className="flex items-center gap-2 text-on-surface text-xs font-bold">
              <span className="material-symbols-outlined text-primary text-[20px]">help_outline</span>
              <span>¿Dudas sobre tus certificaciones?</span>
            </div>
            <p className="text-xs text-secondary leading-relaxed">
              Contacta con el equipo de L&D (Learning and Development) para convalidar cursos previos o solicitar cupo presencial en módulos HEAT.
            </p>
            <a
              href="mailto:learning@nrc.no"
              className="text-xs text-primary font-bold hover:underline mt-1"
            >
              Escribir a learning@nrc.no
            </a>
          </div>
        </aside>
      </div>
    </div>
  );
};
