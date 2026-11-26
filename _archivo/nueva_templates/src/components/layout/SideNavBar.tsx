import React from 'react';
import { ActiveScreen, User } from '../../types';

interface SideNavBarProps {
  currentScreen: ActiveScreen;
  onNavigate: (screen: ActiveScreen) => void;
  currentUser: User;
  onSignOut: () => void;
  onOpenSupport: () => void;
  onInviteStaff?: () => void;
  isMobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const SideNavBar: React.FC<SideNavBarProps> = ({
  currentScreen,
  onNavigate,
  currentUser,
  onSignOut,
  onOpenSupport,
  onInviteStaff,
  isMobileOpen = false,
  onCloseMobile,
}) => {
  const isAdmin = currentUser.role === 'admin';

  const navItems = [
    {
      id: 'learner-dashboard' as ActiveScreen,
      label: 'Dashboard',
      icon: 'dashboard',
      visible: true,
    },
    {
      id: 'admin-analytics' as ActiveScreen,
      label: 'Analytics',
      icon: 'analytics',
      visible: isAdmin,
    },
    {
      id: 'my-learning' as ActiveScreen,
      label: isAdmin ? 'Staff Progress' : 'My Learning',
      icon: isAdmin ? 'group' : 'school',
      visible: true,
    },
    {
      id: 'catalog' as ActiveScreen,
      label: 'Courses',
      icon: 'school',
      visible: true,
    },
    {
      id: 'upload-resource' as ActiveScreen,
      label: 'Resources',
      icon: 'folder_open',
      visible: true,
    },
    {
      id: 'user-management' as ActiveScreen,
      label: isAdmin ? 'Manage Users' : 'Staff Directory',
      icon: 'groups',
      visible: true,
    },
    {
      id: 'settings' as ActiveScreen,
      label: 'Settings',
      icon: 'settings',
      visible: true,
    },
  ];

  const handleNavClick = (screen: ActiveScreen) => {
    onNavigate(screen);
    if (onCloseMobile) onCloseMobile();
  };

  const navContent = (
    <div className="flex flex-col h-full py-6 px-4 bg-surface-container border-r border-surface-variant w-64 select-none">
      {/* Header */}
      <div className="flex items-center gap-3 px-2 mb-8">
        <div className="w-10 h-10 bg-primary-container rounded-lg flex items-center justify-center text-on-primary font-bold text-lg tracking-tight shrink-0 shadow-sm">
          NRC
        </div>
        <div className="flex flex-col">
          <span className="font-headline font-bold text-lg leading-tight text-primary">
            {isAdmin ? 'NRC Training' : 'NRC Portal'}
          </span>
          <span className="text-xs text-on-surface-variant font-medium">
            {isAdmin ? 'Global Admin' : 'Onboarding'}
          </span>
        </div>
      </div>

      {/* Navigation Items */}
      <nav className="flex-1 flex flex-col gap-1 overflow-y-auto">
        {navItems
          .filter((item) => item.visible)
          .map((item) => {
            const isActive =
              currentScreen === item.id ||
              (item.id === 'my-learning' && (currentScreen === 'lesson-video' || currentScreen === 'quiz' || currentScreen === 'quiz-results'));

            return (
              <button
                key={item.id}
                onClick={() => handleNavClick(item.id)}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all text-left w-full ${
                  isActive
                    ? 'text-primary font-bold border-r-4 border-primary bg-surface-container-high scale-[0.98]'
                    : 'text-on-surface-variant hover:bg-surface-variant hover:text-on-surface'
                }`}
              >
                <span
                  className={`material-symbols-outlined text-[22px] ${
                    isActive ? 'fill text-primary' : 'text-secondary'
                  }`}
                >
                  {item.icon}
                </span>
                <span>{item.label}</span>
              </button>
            );
          })}
      </nav>

      {/* Footer Actions */}
      <div className="mt-auto pt-4 flex flex-col gap-3 border-t border-surface-variant">
        {isAdmin ? (
          <button
            onClick={onInviteStaff || (() => handleNavClick('user-management'))}
            className="w-full bg-primary-container text-on-primary text-sm font-semibold py-2.5 px-4 rounded-lg hover:bg-primary transition-colors cursor-pointer shadow-sm active:scale-95 duration-150 flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[18px]">person_add</span>
            Invite Staff
          </button>
        ) : (
          <button
            onClick={onOpenSupport}
            className="w-full py-2.5 px-4 border border-outline/40 rounded-lg text-on-surface text-sm font-medium hover:bg-surface-variant transition-colors flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[18px]">support_agent</span>
            Contact Support
          </button>
        )}

        <div className="flex flex-col gap-1 pt-1">
          {!isAdmin && (
            <button
              onClick={onOpenSupport}
              className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-on-surface-variant hover:bg-surface-variant transition-colors text-left"
            >
              <span className="material-symbols-outlined text-[20px] text-secondary">
                contact_support
              </span>
              <span>Support</span>
            </button>
          )}

          <button
            onClick={onSignOut}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-on-surface-variant hover:bg-surface-variant hover:text-error transition-colors text-left"
          >
            <span className="material-symbols-outlined text-[20px] text-secondary">logout</span>
            <span>Sign Out</span>
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop permanent drawer */}
      <aside className="hidden md:flex flex-col h-screen shrink-0 sticky top-0 z-20">
        {navContent}
      </aside>

      {/* Mobile drawer overlay */}
      {isMobileOpen && (
        <div className="md:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/40 backdrop-blur-xs transition-opacity"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 w-64 max-w-[85vw] h-full shadow-2xl animate-in slide-in-from-left duration-200">
            {navContent}
          </div>
        </div>
      )}
    </>
  );
};
