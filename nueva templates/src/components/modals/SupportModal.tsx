import React, { useState } from 'react';

interface SupportModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (subject: string, message: string) => void;
}

export const SupportModal: React.FC<SupportModalProps> = ({
  isOpen,
  onClose,
  onSubmit,
}) => {
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim() || !message.trim()) return;
    onSubmit(subject, message);
    setSubject('');
    setMessage('');
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="bg-surface-container-lowest rounded-2xl max-w-lg w-full border border-surface-variant shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        <div className="flex items-center justify-between px-6 py-4 border-b border-surface-variant bg-surface-container-low">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-[24px]">support_agent</span>
            <h3 className="font-headline font-bold text-lg text-on-surface">Mesa de Ayuda & Soporte NRC</h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-secondary hover:text-on-surface hover:bg-surface-variant transition-colors"
          >
            ✕
          </button>
        </div>

        <div className="p-6">
          <div className="bg-surface-container-low p-4 rounded-xl mb-4 text-xs text-secondary leading-relaxed">
            <p className="font-semibold text-on-surface mb-1">Equipo de Aprendizaje y Desarrollo (L&D)</p>
            <p>
              Para convalidación de cursos previos, fallas en certificados o solicitudes de cupo presencial en capacitaciones HEAT, también puedes escribir a <strong className="text-primary">learning@nrc.no</strong>.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <div>
              <label className="block text-xs font-semibold text-on-surface mb-1">
                Motivo de la consulta
              </label>
              <select
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                required
                className="w-full bg-surface border border-surface-variant rounded-lg px-3 py-2 text-xs font-medium text-on-surface focus:outline-none focus:ring-2 focus:ring-primary-container"
              >
                <option value="">Selecciona un motivo...</option>
                <option value="Dudas sobre emisión de certificados">Dudas sobre emisión de certificados</option>
                <option value="Problemas técnicos con el reproductor de video">Problemas técnicos con el reproductor de video</option>
                <option value="Solicitud de convalidación HEAT o externa">Solicitud de convalidación HEAT o externa</option>
                <option value="Reinicio de cuestionario o evaluación">Reinicio de cuestionario o evaluación</option>
                <option value="Consulta sobre asignación de rol">Consulta sobre asignación de rol</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-on-surface mb-1">
                Descripción del requerimiento
              </label>
              <textarea
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Por favor detalla tu situación indicando el código de módulo o curso si corresponde..."
                rows={4}
                required
                className="w-full bg-surface border border-surface-variant rounded-lg p-3 text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary-container resize-none"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-surface-variant">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 border border-outline/40 rounded-lg text-xs font-semibold text-on-surface hover:bg-surface-variant transition-colors"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="px-4 py-2 bg-primary-container text-on-primary rounded-lg text-xs font-semibold hover:bg-primary transition-colors shadow-sm flex items-center gap-1.5"
              >
                <span className="material-symbols-outlined text-[16px]">send</span>
                Enviar Solicitud
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};
