import React, { useState } from 'react';
import { ActiveScreen, User } from '../../types';

interface TopHeaderProps {
  currentScreen: ActiveScreen;
  currentUser: User;
  onToggleRole: () => void;
  onOpenMobileMenu: () => void;
  onOpenSupport: () => void;
  onExportReport?: () => void;
  searchQuery: string;
  onSearchChange: (query: string) => void;
  onNavigate: (screen: ActiveScreen) => void;
}

export const TopHeader: React.FC<TopHeaderProps> = ({
  currentScreen,
  currentUser,
  onToggleRole,
  onOpenMobileMenu,
  onOpenSupport,
  onExportReport,
  searchQuery,
  onSearchChange,
  onNavigate,
}) => {
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);

  // Compute title depending on screen and role
  const getHeaderTitle = () => {
    switch (currentScreen) {
      case 'admin-analytics':
        return 'Onboarding Admin';
      case 'user-management':
        return 'User Management';
      case 'upload-resource':
        return 'Content Management';
      case 'catalog':
        return 'NRC Training Portal';
      case 'my-learning':
        return currentUser.role === 'admin' ? 'Staff Progress' : 'NRC Training Portal';
      case 'lesson-video':
        return 'NRC Training Portal';
      case 'quiz':
        return 'Module 4: Field Security & Risk Assessment';
      case 'quiz-results':
        return 'NRC Training Portal';
      default:
        return 'NRC Training Portal';
    }
  };

  const notifications = [
    {
      id: 1,
      title: 'Nuevo protocolo de evacuación publicado',
      time: 'Hace 2 horas',
      read: false,
    },
    {
      id: 2,
      title: 'Tu certificado de "Logística" ya está disponible',
      time: 'Ayer',
      read: false,
    },
    {
      id: 3,
      title: 'Evaluación pendiente: Código de Conducta',
      time: 'Hace 3 días',
      read: true,
    },
  ];

  return (
    <header className="bg-surface-container-lowest border-b border-surface-variant flex justify-between items-center w-full px-4 md:px-8 h-16 shrink-0 sticky top-0 z-30 shadow-[0_1px_4px_rgba(0,0,0,0.03)]">
      {/* Left: Mobile Menu & Brand Title */}
      <div className="flex items-center gap-3">
        <button
          onClick={onOpenMobileMenu}
          className="md:hidden p-1.5 text-on-surface-variant hover:bg-surface-container rounded-lg transition-colors"
          aria-label="Abrir menú"
        >
          <span className="material-symbols-outlined text-[24px]">menu</span>
        </button>

        <h1 className="font-headline font-bold text-lg md:text-xl text-primary truncate max-w-[200px] sm:max-w-xs md:max-w-none">
          {getHeaderTitle()}
        </h1>
      </div>

      {/* Center Search (Desktop) */}
      <div className="hidden lg:flex items-center flex-1 max-w-xs mx-6">
        <div className="relative w-full">
          <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-[18px]">
            search
          </span>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Buscar cursos, usuarios o recursos..."
            className="w-full pl-9 pr-3 py-1.5 bg-surface-container-low border border-surface-variant/80 rounded-full text-xs font-medium text-on-surface placeholder:text-secondary focus:bg-surface-container-lowest focus:ring-2 focus:ring-primary-container focus:outline-none transition-all"
          />
          {searchQuery && (
            <button
              onClick={() => onSearchChange('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-secondary hover:text-on-surface text-xs"
            >
              ✕
            </button>
          )}
        </div>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-2 md:gap-3">
        {/* Quick Role / View Switcher (Super handy for the user evaluating both student & admin screens) */}
        <button
          onClick={onToggleRole}
          className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-primary-fixed text-on-primary-fixed-variant hover:bg-primary-fixed-dim border border-outline-variant/60 transition-all cursor-pointer"
          title="Cambiar perspectiva entre Alumno y Administrador"
        >
          <span className="material-symbols-outlined text-[15px]">swap_horiz</span>
          <span>{currentUser.role === 'admin' ? 'Ver como Alumno (Alex)' : 'Ver como Admin (Global)'}</span>
        </button>

        {/* Export Button (If on admin screens) */}
        {currentUser.role === 'admin' && onExportReport && (
          <button
            onClick={onExportReport}
            className="text-primary font-semibold text-xs border border-primary/60 px-3 py-1.5 rounded-lg hover:bg-primary/5 transition-colors cursor-pointer"
          >
            Exportar
          </button>
        )}

        {/* Notifications Icon & Popover */}
        <div className="relative">
          <button
            onClick={() => setShowNotifications(!showNotifications)}
            className="p-1.5 rounded-full text-on-surface-variant hover:bg-surface-container transition-colors relative"
            aria-label="Notificaciones"
          >
            <span className="material-symbols-outlined text-[22px]">notifications</span>
            <span className="absolute top-1 right-1 w-2 h-2 bg-primary-container rounded-full animate-pulse" />
          </button>

          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 bg-surface-container-lowest border border-surface-variant rounded-xl shadow-xl z-50 p-3 animate-in fade-in zoom-in-95 duration-150">
              <div className="flex items-center justify-between pb-2 border-b border-surface-variant">
                <span className="font-headline font-bold text-sm text-on-surface">Notificaciones</span>
                <span className="text-[11px] text-primary font-medium cursor-pointer hover:underline">
                  Marcar leídas
                </span>
              </div>
              <div className="divide-y divide-surface-variant/60 mt-2">
                {notifications.map((n) => (
                  <div key={n.id} className="py-2 hover:bg-surface-container-low px-1.5 rounded-md transition-colors">
                    <p className={`text-xs ${n.read ? 'text-secondary' : 'text-on-surface font-semibold'}`}>
                      {n.title}
                    </p>
                    <span className="text-[10px] text-secondary">{n.time}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Help Icon */}
        <button
          onClick={onOpenSupport}
          className="p-1.5 rounded-full text-on-surface-variant hover:bg-surface-container transition-colors"
          aria-label="Ayuda"
        >
          <span className="material-symbols-outlined text-[22px]">help</span>
        </button>

        {/* User Profile Avatar with dropdown */}
        <div className="relative ml-1">
          <button
            onClick={() => setShowProfileMenu(!showProfileMenu)}
            className="w-9 h-9 rounded-full bg-primary-fixed border border-outline-variant overflow-hidden hover:ring-2 hover:ring-primary transition-all flex items-center justify-center cursor-pointer"
            aria-label="Perfil de usuario"
          >
            {currentUser.avatar ? (
              <img
                src={currentUser.avatar}
                alt={currentUser.name}
                className="w-full h-full object-cover"
                referrerPolicy="no-referrer"
              />
            ) : (
              <span className="font-bold text-xs text-on-primary-fixed">{currentUser.initials}</span>
            )}
          </button>

          {showProfileMenu && (
            <div className="absolute right-0 mt-2 w-56 bg-surface-container-lowest border border-surface-variant rounded-xl shadow-xl z-50 p-2 animate-in fade-in zoom-in-95 duration-150">
              <div className="px-3 py-2 border-b border-surface-variant">
                <p className="font-headline font-bold text-sm text-on-surface">{currentUser.name}</p>
                <p className="text-xs text-secondary truncate">{currentUser.email}</p>
                <span className="inline-block mt-1 text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-surface-container text-on-surface-variant">
                  {currentUser.role} • {currentUser.area}
                </span>
              </div>
              <div className="py-1">
                <button
                  onClick={() => {
                    onNavigate('my-learning');
                    setShowProfileMenu(false);
                  }}
                  className="w-full text-left px-3 py-1.5 text-xs text-on-surface hover:bg-surface-container rounded-md flex items-center gap-2"
                >
                  <span className="material-symbols-outlined text-[16px]">school</span>
                  Mi Progreso de Aprendizaje
                </button>
                <button
                  onClick={() => {
                    onToggleRole();
                    setShowProfileMenu(false);
                  }}
                  className="w-full text-left px-3 py-1.5 text-xs text-on-surface hover:bg-surface-container rounded-md flex items-center gap-2"
                >
                  <span className="material-symbols-outlined text-[16px]">swap_horiz</span>
                  Cambiar Rol de Usuario
                </button>
                <button
                  onClick={() => {
                    onNavigate('login');
                    setShowProfileMenu(false);
                  }}
                  className="w-full text-left px-3 py-1.5 text-xs text-error hover:bg-error-container/20 rounded-md flex items-center gap-2 mt-1"
                >
                  <span className="material-symbols-outlined text-[16px]">logout</span>
                  Cerrar Sesión
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
