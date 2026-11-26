import React from 'react';

export interface ToastMessage {
  id: string;
  title: string;
  type?: 'success' | 'info' | 'error';
}

interface ToastProps {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}

export const ToastContainer: React.FC<ToastProps> = ({ toasts, onDismiss }) => {
  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`pointer-events-auto p-3.5 rounded-xl shadow-lg border flex items-center justify-between gap-3 text-xs font-medium animate-in slide-in-from-bottom-5 duration-200 ${
            toast.type === 'error'
              ? 'bg-error-container text-on-error-container border-error/20'
              : toast.type === 'info'
              ? 'bg-tertiary-fixed text-on-tertiary-fixed border-tertiary-fixed-dim'
              : 'bg-surface-container-lowest text-on-surface border-surface-variant shadow-md'
          }`}
        >
          <div className="flex items-center gap-2">
            <span
              className={`material-symbols-outlined text-[18px] ${
                toast.type === 'error'
                  ? 'text-error'
                  : toast.type === 'info'
                  ? 'text-tertiary'
                  : 'text-[#2e7d32]'
              }`}
            >
              {toast.type === 'error'
                ? 'error'
                : toast.type === 'info'
                ? 'info'
                : 'check_circle'}
            </span>
            <span>{toast.title}</span>
          </div>
          <button
            onClick={() => onDismiss(toast.id)}
            className="text-secondary hover:text-on-surface p-1"
          >
            ✕
          </button>
        </div>
      ))}
    </div>
  );
};
