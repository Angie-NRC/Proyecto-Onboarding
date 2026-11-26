import React from 'react';
import { CertificateItem } from '../../types';

interface CertificateModalProps {
  certificate: CertificateItem | null;
  onClose: () => void;
  onDownload: () => void;
}

export const CertificateModal: React.FC<CertificateModalProps> = ({
  certificate,
  onClose,
  onDownload,
}) => {
  if (!certificate) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="bg-surface-container-lowest rounded-2xl max-w-2xl w-full border border-surface-variant shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-surface-variant bg-surface-container-low">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-[24px]">verified</span>
            <h3 className="font-headline font-bold text-lg text-on-surface">Certificado Oficial NRC</h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-secondary hover:text-on-surface hover:bg-surface-variant transition-colors"
          >
            ✕
          </button>
        </div>

        {/* Certificate Render Frame */}
        <div className="p-8 bg-surface border-8 border-surface-container-low m-6 rounded-xl relative overflow-hidden text-center flex flex-col items-center">
          {/* Subtle Watermark NRC */}
          <div className="absolute top-4 left-6 flex items-center gap-2 opacity-80">
            <div className="w-8 h-8 rounded bg-primary-container flex items-center justify-center text-on-primary font-black text-sm">
              NRC
            </div>
            <span className="text-xs font-bold text-primary tracking-wider uppercase">
              Norwegian Refugee Council
            </span>
          </div>

          <div className="my-8 flex flex-col items-center max-w-lg">
            <span className="text-xs font-semibold text-secondary uppercase tracking-widest mb-2">
              Acreditación Humanitaria Internacional
            </span>
            <h2 className="font-headline font-black text-2xl text-on-surface mb-4">
              Certificado de Aprobación
            </h2>
            <p className="text-xs text-secondary mb-3">Se certifica formalmente que</p>
            <p className="font-headline font-bold text-xl text-primary border-b-2 border-primary/30 pb-1 px-8 mb-4">
              {certificate.recipient}
            </p>
            <p className="text-xs text-on-surface-variant leading-relaxed max-w-md">
              ha completado satisfactoriamente los requisitos teórico-prácticos y evaluaciones del programa:
            </p>
            <p className="font-headline font-bold text-base text-on-surface mt-2 mb-4">
              "{certificate.title}"
            </p>

            <div className="grid grid-cols-3 gap-6 pt-4 border-t border-surface-variant w-full text-xs text-secondary mt-2">
              <div>
                <span className="block font-semibold text-on-surface">Fecha de Emisión</span>
                <span>{certificate.issueDate}</span>
              </div>
              <div>
                <span className="block font-semibold text-on-surface">Carga Horaria</span>
                <span>{certificate.hours} Horas Académicas</span>
              </div>
              <div>
                <span className="block font-semibold text-on-surface">Calificación</span>
                <span className="text-primary font-semibold">{certificate.grade || 'Aprobado'}</span>
              </div>
            </div>

            <div className="mt-6 flex items-center justify-between w-full text-[11px] text-secondary/80 pt-2 border-t border-dashed border-surface-variant">
              <span>Código Único: <strong className="font-mono text-on-surface">{certificate.verificationCode}</strong></span>
              <span className="flex items-center gap-1 text-[#2e7d32]">
                <span className="material-symbols-outlined text-[14px]">check_circle</span>
                Verificado en Base Central NRC
              </span>
            </div>
          </div>
        </div>

        {/* Modal Actions */}
        <div className="px-6 py-4 bg-surface-container-low border-t border-surface-variant flex justify-between items-center">
          <span className="text-xs text-secondary">Formato: PDF firmado digitalmente</span>
          <div className="flex gap-2">
            <button
              onClick={onClose}
              className="px-4 py-2 border border-outline/40 rounded-lg text-xs font-semibold text-on-surface hover:bg-surface-variant transition-colors"
            >
              Cerrar
            </button>
            <button
              onClick={onDownload}
              className="px-4 py-2 bg-primary-container text-on-primary rounded-lg text-xs font-semibold hover:bg-primary transition-colors flex items-center gap-1.5 shadow-sm"
            >
              <span className="material-symbols-outlined text-[16px]">download</span>
              Descargar PDF Oficial
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
