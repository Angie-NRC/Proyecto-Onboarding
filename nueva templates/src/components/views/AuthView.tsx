import React, { useState } from 'react';
import { ActiveScreen, Role } from '../../types';

interface AuthViewProps {
  onLoginSuccess: (role: Role) => void;
  onNavigate: (screen: ActiveScreen) => void;
  onOpenSupport: () => void;
}

export const AuthView: React.FC<AuthViewProps> = ({
  onLoginSuccess,
  onNavigate,
  onOpenSupport,
}) => {
  const [activeTab, setActiveTab] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('alex.santos@nrc.org');
  const [password, setPassword] = useState('humanitarian2024');
  const [showPassword, setShowPassword] = useState(false);
  const [profileType, setProfileType] = useState<'field' | 'hq' | 'consultant'>('field');

  // Register state
  const [regName, setRegName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regDept, setRegDept] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [regPasswordStrength, setRegPasswordStrength] = useState<'Débil' | 'Media' | 'Buena' | 'Robusta'>('Débil');
  const [conductAccepted, setConductAccepted] = useState(false);

  const calculateStrength = (val: string) => {
    setRegPassword(val);
    let score = 0;
    if (val.length >= 8) score++;
    if (/[A-Z]/.test(val)) score++;
    if (/[0-9]/.test(val)) score++;
    if (/[^A-Za-z0-9]/.test(val)) score++;

    if (score <= 1) setRegPasswordStrength('Débil');
    else if (score === 2) setRegPasswordStrength('Media');
    else if (score === 3) setRegPasswordStrength('Buena');
    else setRegPasswordStrength('Robusta');
  };

  const handleLoginSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (email.includes('admin')) {
      onLoginSuccess('admin');
    } else {
      onLoginSuccess('employee');
    }
  };

  const handleRegisterSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!conductAccepted) return;
    onLoginSuccess('employee');
  };

  return (
    <div className="min-h-screen bg-surface flex flex-col justify-between">
      {/* Top Banner */}
      <header className="sticky top-0 z-30 bg-surface/90 backdrop-blur-xl border-b border-surface-variant/80">
        <div className="h-16 max-w-7xl mx-auto px-4 md:px-8 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="font-headline font-bold text-xl uppercase text-primary-container tracking-tight">
              NRC
            </span>
            <span className="hidden sm:inline-block text-xs uppercase tracking-wider text-secondary font-semibold border-l border-surface-variant pl-2">
              Norwegian Refugee Council
            </span>
          </div>

          <nav className="flex items-center gap-4 text-xs font-semibold text-on-surface-variant">
            <button
              onClick={() => onNavigate('catalog')}
              className="hover:text-primary transition-colors cursor-pointer"
            >
              Volver al Catálogo
            </button>
            <button
              onClick={onOpenSupport}
              className="hover:text-primary transition-colors cursor-pointer"
            >
              Soporte Técnico
            </button>
          </nav>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="max-w-7xl mx-auto w-full px-4 md:px-8 py-8 flex-1 flex items-center">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-stretch w-full">
          {/* Left Column: Mission & Ecosistema Context (5 cols) */}
          <div className="lg:col-span-5 flex flex-col justify-between bg-surface-container-lowest rounded-2xl p-6 md:p-8 border border-surface-variant shadow-sm relative overflow-hidden">
            <div className="relative z-10 flex flex-col gap-6">
              {/* Logo & Badges */}
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-primary-container flex items-center justify-center text-on-primary font-headline font-black text-lg tracking-tight shadow-sm">
                    NRC
                  </div>
                  <div className="flex flex-col">
                    <span className="font-headline font-bold text-base text-on-surface leading-tight">
                      NRC Learn
                    </span>
                    <span className="text-[10px] text-secondary uppercase tracking-widest font-semibold">
                      Global Academy
                    </span>
                  </div>
                </div>

                <span className="inline-flex items-center gap-1.5 px-3 py-1 bg-surface-container text-on-surface-variant text-[11px] font-bold rounded-full">
                  <span className="w-2 h-2 rounded-full bg-primary-container animate-pulse" />
                  En Despliegue Activo
                </span>
              </div>

              {/* Title & Purpose */}
              <div className="flex flex-col gap-1">
                <span className="text-[11px] font-bold uppercase tracking-wider text-primary">
                  Formación Humanitaria Global
                </span>
                <h1 className="font-headline font-bold text-2xl md:text-3xl text-on-surface tracking-tight leading-tight">
                  Portal de Aprendizaje e Incorporación NRC
                </h1>
                <p className="text-xs md:text-sm text-secondary leading-relaxed mt-1">
                  Capacitación integral para personal de terreno, protocolos de seguridad operativa, normativas internacionales y respuesta humanitaria inmediata.
                </p>
              </div>

              {/* Editorial Mission Image */}
              <div className="relative rounded-xl overflow-hidden shadow-xs group">
                <img
                  src="https://lh3.googleusercontent.com/aida-public/AB6AXuAmXcFntiLYNZyIalKEGU7C6o5vOV-pbmB9QvtQxa1QaJBAbnDRaMfge1N8Hu0cc3ylk3OvAJ9vqBBeYBYuJ2mv5wQPPaHVRIH8533Jga8wzNstjNrLjr7SN-t2vj7EN9TgyHlsYz--R8pJbovqGmxl-C9QeavBNiqda0gTdGygnd1JE6b2WLJmAiouUgquEJ1izMJgec4swRGzhVHV77owkE3-b0xQNX5k2LslNgucJQJAOBUO5Edi"
                  alt="NRC Field Workers"
                  className="w-full h-44 object-cover group-hover:scale-105 transition-transform duration-500"
                  referrerPolicy="no-referrer"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent flex flex-col justify-end p-4 text-white">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-white">
                    <span className="material-symbols-outlined text-primary-container text-[18px]">
                      verified_user
                    </span>
                    <span>Despliegue Seguro 2024</span>
                  </div>
                  <p className="text-[11px] text-white/80 line-clamp-1">
                    Módulos obligatorios de supervivencia y salvaguarda comunitaria.
                  </p>
                </div>
              </div>

              {/* Bullet Features */}
              <div className="flex flex-col gap-2.5">
                <div className="flex items-start gap-3 p-3 rounded-xl bg-surface-container-low">
                  <div className="w-8 h-8 rounded-lg bg-primary-fixed flex items-center justify-center text-primary shrink-0 mt-0.5">
                    <span className="material-symbols-outlined text-[18px]">workspace_premium</span>
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs font-bold text-on-surface">
                      Certificaciones Humanitarias Oficiales
                    </span>
                    <span className="text-[11px] text-secondary">
                      Acreditaciones reconocidas por organismos de ayuda de la ONU y ONG.
                    </span>
                  </div>
                </div>

                <div className="flex items-start gap-3 p-3 rounded-xl bg-surface-container-low">
                  <div className="w-8 h-8 rounded-lg bg-primary-fixed flex items-center justify-center text-primary shrink-0 mt-0.5">
                    <span className="material-symbols-outlined text-[18px]">signal_cellular_connected_no_internet_4_bar</span>
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs font-bold text-on-surface">
                      Capacitación Offline en Terreno
                    </span>
                    <span className="text-[11px] text-secondary">
                      Descarga guías de respuesta crítica y normativas para zonas con baja conectividad.
                    </span>
                  </div>
                </div>

                <div className="flex items-start gap-3 p-3 rounded-xl bg-surface-container-low">
                  <div className="w-8 h-8 rounded-lg bg-primary-fixed flex items-center justify-center text-primary shrink-0 mt-0.5">
                    <span className="material-symbols-outlined text-[18px]">security</span>
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs font-bold text-on-surface">
                      Protocolo de Seguridad HEAT & HEAT Light
                    </span>
                    <span className="text-[11px] text-secondary">
                      Evaluaciones de riesgo y simulaciones de emergencia antes de despliegues.
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Column Footer */}
            <div className="pt-6 border-t border-surface-variant flex items-center justify-between text-xs text-secondary">
              <div className="flex items-center gap-1.5">
                <span className="material-symbols-outlined text-[16px]">lock</span>
                <span>Conexión Segura TLS 1.3 / ISO 27001</span>
              </div>
              <span className="font-mono text-[11px]">v4.8.2-PROD</span>
            </div>
          </div>

          {/* Right Column: Unified Auth Card (7 cols) */}
          <div className="lg:col-span-7 flex flex-col justify-center bg-surface-container-lowest rounded-2xl p-6 md:p-10 border border-surface-variant shadow-sm">
            {/* Tab Switcher */}
            <div className="flex items-center bg-surface-container p-1 rounded-xl mb-6">
              <button
                type="button"
                onClick={() => setActiveTab('login')}
                className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                  activeTab === 'login'
                    ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                    : 'text-on-surface-variant hover:text-on-surface font-medium'
                }`}
              >
                <span className="material-symbols-outlined text-[16px]">login</span>
                Iniciar Sesión
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('register')}
                className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                  activeTab === 'register'
                    ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                    : 'text-on-surface-variant hover:text-on-surface font-medium'
                }`}
              >
                <span className="material-symbols-outlined text-[16px]">person_add</span>
                Crear Cuenta / Registro
              </button>
            </div>

            {/* TAB 1: LOGIN */}
            {activeTab === 'login' && (
              <div className="flex flex-col gap-5 animate-in fade-in duration-200">
                <div>
                  <h2 className="font-headline font-bold text-2xl text-on-surface">
                    Bienvenido de nuevo
                  </h2>
                  <p className="text-xs text-secondary mt-1">
                    Accede a tus trayectos formativos y credenciales de despliegue.
                  </p>
                </div>

                {/* SSO Azure Button */}
                <button
                  type="button"
                  onClick={() => onLoginSuccess('employee')}
                  className="w-full flex items-center justify-center gap-3 py-2.5 px-4 rounded-xl bg-surface-container-high hover:bg-surface-variant text-on-surface text-xs font-bold transition-colors cursor-pointer shadow-2xs"
                >
                  <svg className="w-4 h-4 shrink-0" viewBox="0 0 23 23">
                    <path fill="#f25022" d="M1 1h10v10H1z" />
                    <path fill="#00a4ef" d="M1 12h10v10H1z" />
                    <path fill="#7fba00" d="M12 1h10v10H12z" />
                    <path fill="#ffb900" d="M12 12h10v10H12z" />
                  </svg>
                  <span>Iniciar sesión con cuenta corporativa NRC (SSO Azure AD)</span>
                </button>

                {/* Quick Demo Credentials shortcuts for convenient testing */}
                <div className="flex items-center gap-2 p-2 bg-primary-fixed/30 rounded-xl border border-primary-fixed">
                  <span className="text-[11px] font-bold text-on-primary-fixed uppercase pl-1">
                    Demo Rápido:
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setEmail('alex.santos@nrc.org');
                      onLoginSuccess('employee');
                    }}
                    className="px-2.5 py-1 rounded bg-white text-xs font-bold text-primary hover:bg-primary hover:text-white shadow-2xs transition-colors cursor-pointer"
                  >
                    Alex (Alumno)
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEmail('c.morales@nrc.org');
                      onLoginSuccess('admin');
                    }}
                    className="px-2.5 py-1 rounded bg-white text-xs font-bold text-primary hover:bg-primary hover:text-white shadow-2xs transition-colors cursor-pointer"
                  >
                    Camila (Admin Global)
                  </button>
                </div>

                <div className="relative flex items-center justify-center my-1">
                  <div className="w-full h-px bg-surface-container-highest" />
                  <span className="absolute bg-surface-container-lowest px-3 text-[10px] uppercase font-bold tracking-wider text-secondary">
                    O ingresa con tus credenciales
                  </span>
                </div>

                <form onSubmit={handleLoginSubmit} className="flex flex-col gap-4">
                  <div>
                    <label className="text-xs font-bold text-on-surface block mb-1">
                      Correo Institucional o Registrado
                    </label>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined absolute left-3 text-secondary text-[18px]">
                        mail
                      </span>
                      <input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        required
                        placeholder="ej. alex.santos@nrc.org"
                        className="w-full pl-10 pr-3 py-2.5 bg-surface-container-low rounded-xl text-xs font-medium text-on-surface focus:bg-surface-container-lowest focus:ring-2 focus:ring-primary-container outline-none transition-all border border-surface-variant/60"
                      />
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between items-center mb-1">
                      <label className="text-xs font-bold text-on-surface">Contraseña</label>
                      <button
                        type="button"
                        onClick={onOpenSupport}
                        className="text-[11px] text-primary font-semibold hover:underline"
                      >
                        ¿Olvidaste tu contraseña?
                      </button>
                    </div>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined absolute left-3 text-secondary text-[18px]">
                        lock
                      </span>
                      <input
                        type={showPassword ? 'text' : 'password'}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        required
                        placeholder="••••••••••••"
                        className="w-full pl-10 pr-10 py-2.5 bg-surface-container-low rounded-xl text-xs font-medium text-on-surface focus:bg-surface-container-lowest focus:ring-2 focus:ring-primary-container outline-none transition-all border border-surface-variant/60"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        className="absolute right-3 text-secondary hover:text-on-surface"
                      >
                        <span className="material-symbols-outlined text-[18px]">
                          {showPassword ? 'visibility_off' : 'visibility'}
                        </span>
                      </button>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        defaultChecked
                        className="w-4 h-4 rounded text-primary-container accent-primary-container"
                      />
                      <span className="text-xs text-on-surface">Recordar este equipo por 30 días</span>
                    </label>
                    <span className="text-[11px] text-secondary font-medium">2FA Habilitado</span>
                  </div>

                  <button
                    type="submit"
                    className="w-full py-3 bg-primary-container hover:bg-primary text-on-primary font-bold text-xs rounded-xl flex items-center justify-center gap-2 shadow-sm transition-colors cursor-pointer active:scale-95 duration-150"
                  >
                    <span>Ingresar al Portal</span>
                    <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
                  </button>
                </form>

                <div className="flex items-start gap-2.5 p-3 rounded-xl bg-surface-container-low text-secondary">
                  <span className="material-symbols-outlined text-[18px] text-primary shrink-0">
                    gshield
                  </span>
                  <p className="text-[11px] leading-relaxed">
                    Acceso protegido y auditado exclusivamente para personal autorizado, contratistas y colaboradores de Norwegian Refugee Council.
                  </p>
                </div>
              </div>
            )}

            {/* TAB 2: REGISTER */}
            {activeTab === 'register' && (
              <div className="flex flex-col gap-4 animate-in fade-in duration-200">
                <div>
                  <h2 className="font-headline font-bold text-2xl text-on-surface">
                    Alta de Nuevo Colaborador
                  </h2>
                  <p className="text-xs text-secondary mt-1">
                    Crea tu perfil formativo para habilitar inducción y certificados antes del despliegue.
                  </p>
                </div>

                {/* Profile Type Selector */}
                <div className="flex flex-col gap-1.5">
                  <label className="text-xs font-bold text-on-surface">
                    Tipo de Asignación / Relación
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { key: 'field', label: 'Misión en Terreno', icon: 'pin_drop' },
                      { key: 'hq', label: 'Sede / Oficina País', icon: 'domain' },
                      { key: 'consultant', label: 'Consultor / Externo', icon: 'support_agent' },
                    ].map((type) => (
                      <button
                        key={type.key}
                        type="button"
                        onClick={() => setProfileType(type.key as any)}
                        className={`p-2 rounded-xl text-center flex flex-col items-center justify-center gap-1 transition-all cursor-pointer ${
                          profileType === type.key
                            ? 'bg-primary-fixed text-on-primary-fixed font-bold border border-primary/30'
                            : 'bg-surface-container-low text-secondary hover:bg-surface-container'
                        }`}
                      >
                        <span className="material-symbols-outlined text-[18px]">{type.icon}</span>
                        <span className="text-[10px] font-semibold">{type.label}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <form onSubmit={handleRegisterSubmit} className="flex flex-col gap-3">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs font-bold text-on-surface block mb-1">
                        Nombre Completo
                      </label>
                      <input
                        type="text"
                        value={regName}
                        onChange={(e) => setRegName(e.target.value)}
                        placeholder="ej. Elena Rossi Gómez"
                        required
                        className="w-full px-3 py-2 bg-surface-container-low rounded-xl text-xs text-on-surface focus:bg-surface-container-lowest focus:ring-1 focus:ring-primary-container outline-none border border-surface-variant/60"
                      />
                    </div>

                    <div>
                      <label className="text-xs font-bold text-on-surface block mb-1">
                        Correo Institucional
                      </label>
                      <input
                        type="email"
                        value={regEmail}
                        onChange={(e) => setRegEmail(e.target.value)}
                        placeholder="elena.rossi@nrc.org"
                        required
                        className="w-full px-3 py-2 bg-surface-container-low rounded-xl text-xs text-on-surface focus:bg-surface-container-lowest focus:ring-1 focus:ring-primary-container outline-none border border-surface-variant/60"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="text-xs font-bold text-on-surface block mb-1">
                      Área Operacional / Depto.
                    </label>
                    <select
                      value={regDept}
                      onChange={(e) => setRegDept(e.target.value)}
                      required
                      className="w-full px-3 py-2 bg-surface-container-low rounded-xl text-xs text-on-surface focus:bg-surface-container-lowest focus:ring-1 focus:ring-primary-container outline-none border border-surface-variant/60 cursor-pointer"
                    >
                      <option value="">Selecciona tu departamento...</option>
                      <option value="seguridad">Seguridad & HEAT (Gestión del Riesgo)</option>
                      <option value="programas">Programas Humanitarios (Educación, Refugio, ICLA)</option>
                      <option value="logistica">Logística, Cadena de Suministro y Flotas</option>
                      <option value="finanzas">Finanzas y Cumplimiento Normativo</option>
                      <option value="rrhh">Talento Humano & Bienestar del Personal</option>
                    </select>
                  </div>

                  <div>
                    <label className="text-xs font-bold text-on-surface block mb-1">
                      Crear Contraseña Maestra
                    </label>
                    <input
                      type="password"
                      value={regPassword}
                      onChange={(e) => calculateStrength(e.target.value)}
                      placeholder="Mínimo 8 caracteres alfanuméricos"
                      required
                      className="w-full px-3 py-2 bg-surface-container-low rounded-xl text-xs text-on-surface focus:bg-surface-container-lowest focus:ring-1 focus:ring-primary-container outline-none border border-surface-variant/60"
                    />

                    {/* Password Strength Meter */}
                    <div className="flex flex-col gap-1 mt-2">
                      <div className="flex justify-between text-[11px]">
                        <span className="text-secondary">Seguridad de la clave:</span>
                        <span className="font-bold text-primary">{regPasswordStrength}</span>
                      </div>
                      <div className="grid grid-cols-4 gap-1.5 h-1.5 w-full bg-surface-container rounded-full overflow-hidden">
                        <div className="h-full bg-primary-container rounded-full" />
                        <div
                          className={`h-full rounded-full ${
                            regPasswordStrength !== 'Débil' ? 'bg-primary-container' : 'bg-surface-variant'
                          }`}
                        />
                        <div
                          className={`h-full rounded-full ${
                            regPasswordStrength === 'Buena' || regPasswordStrength === 'Robusta'
                              ? 'bg-primary-container'
                              : 'bg-surface-variant'
                          }`}
                        />
                        <div
                          className={`h-full rounded-full ${
                            regPasswordStrength === 'Robusta' ? 'bg-[#2e7d32]' : 'bg-surface-variant'
                          }`}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-start gap-2 pt-2">
                    <input
                      type="checkbox"
                      id="conduct-checkbox"
                      checked={conductAccepted}
                      onChange={(e) => setConductAccepted(e.target.checked)}
                      required
                      className="w-4 h-4 mt-0.5 rounded text-primary-container accent-primary-container cursor-pointer"
                    />
                    <label
                      htmlFor="conduct-checkbox"
                      className="text-[11px] text-secondary leading-snug cursor-pointer"
                    >
                      He leído y acepto el compromiso vinculante con el <strong className="text-on-surface">Código de Conducta</strong>, la <strong className="text-on-surface">Política de Salvaguarda y Protección contra el Acoso</strong> de NRC.
                    </label>
                  </div>

                  <button
                    type="submit"
                    disabled={!conductAccepted}
                    className="w-full mt-2 py-3 bg-primary-container hover:bg-primary text-on-primary font-bold text-xs rounded-xl flex items-center justify-center gap-2 shadow-sm transition-colors cursor-pointer disabled:opacity-50"
                  >
                    <span>Completar Registro de Formación</span>
                    <span className="material-symbols-outlined text-[18px]">
                      assignment_turned_in
                    </span>
                  </button>
                </form>
              </div>
            )}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="w-full bg-surface-container-low border-t border-surface-variant/80 py-4 mt-8">
        <div className="max-w-7xl mx-auto px-4 md:px-8 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-on-surface-variant">
          <p>© 2024 Norwegian Refugee Council. Todos los derechos reservados.</p>
          <div className="flex items-center gap-4">
            <button onClick={onOpenSupport} className="hover:text-primary transition-colors">
              Privacidad Institucional
            </button>
            <button onClick={onOpenSupport} className="hover:text-primary transition-colors">
              Términos de Servicio Humanitario
            </button>
            <button onClick={onOpenSupport} className="hover:text-primary transition-colors">
              Mesa de Ayuda TI
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
