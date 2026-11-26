import { useState } from 'react';
import { ActiveScreen, CertificateItem, Course, Role, User } from './types';
import { ADMIN_USER, CURRENT_USER, INITIAL_COURSES, INITIAL_USERS } from './data/mockData';
import { SideNavBar } from './components/layout/SideNavBar';
import { TopHeader } from './components/layout/TopHeader';
import { LearnerDashboardView } from './components/views/LearnerDashboardView';
import { MyLearningView } from './components/views/MyLearningView';
import { CatalogView } from './components/views/CatalogView';
import { LessonVideoView } from './components/views/LessonVideoView';
import { QuizView } from './components/views/QuizView';
import { QuizResultsView } from './components/views/QuizResultsView';
import { AdminAnalyticsView } from './components/views/AdminAnalyticsView';
import { UserManagementView } from './components/views/UserManagementView';
import { UploadResourceView } from './components/views/UploadResourceView';
import { AuthView } from './components/views/AuthView';
import { CertificateModal } from './components/modals/CertificateModal';
import { SupportModal } from './components/modals/SupportModal';
import { ToastContainer, ToastMessage } from './components/modals/Toast';

export default function App() {
  const [currentScreen, setCurrentScreen] = useState<ActiveScreen>('learner-dashboard');
  const [currentUser, setCurrentUser] = useState<User>(CURRENT_USER);
  const [courses, setCourses] = useState<Course[]>(INITIAL_COURSES);
  const [users, setUsers] = useState<User[]>(INITIAL_USERS);
  const [selectedCatalogCategory, setSelectedCatalogCategory] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState('');
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [quizScore, setQuizScore] = useState(85);

  // Modals state
  const [activeCertificate, setActiveCertificate] = useState<CertificateItem | null>(null);
  const [isSupportOpen, setIsSupportOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const addToast = (title: string, type: 'success' | 'info' | 'error' = 'success') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, title, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  };

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Toggle role between Student Alex & Admin Camila
  const handleToggleRole = () => {
    if (currentUser.role === 'admin') {
      setCurrentUser(CURRENT_USER);
      setCurrentScreen('learner-dashboard');
      addToast('Cambiado a modo Alumno: Alex Santos (Field Ops)', 'info');
    } else {
      setCurrentUser(ADMIN_USER);
      setCurrentScreen('admin-analytics');
      addToast('Cambiado a modo Administrador: Camila Morales (Global Admin)', 'info');
    }
  };

  const handleEnrollCourse = (course: Course) => {
    setCourses((prev) =>
      prev.map((c) => (c.id === course.id ? { ...c, progress: 10 } : c))
    );
    addToast(`Inscrito con éxito en: ${course.title}`, 'success');
  };

  const handleAddUser = (newUser: User) => {
    setUsers((prev) => [newUser, ...prev]);
    addToast(`Usuario ${newUser.name} registrado en ${newUser.area}`, 'success');
  };

  const handleToggleStatus = (userId: string) => {
    setUsers((prev) =>
      prev.map((u) =>
        u.id === userId
          ? { ...u, status: u.status === 'Active' ? 'Offline' : 'Active' }
          : u
      )
    );
  };

  const handleDeleteUser = (userId: string) => {
    setUsers((prev) => prev.filter((u) => u.id !== userId));
    addToast('Usuario eliminado del directorio activo', 'info');
  };

  const handlePublishResource = (title: string) => {
    const newCourse: Course = {
      id: `c-${Date.now()}`,
      title,
      category: 'Seguridad & Protección',
      department: 'Operaciones en Terreno',
      level: 'Intermedio',
      lessonsCount: 4,
      durationHours: 2.0,
      rating: 5.0,
      reviewsCount: 1,
      description: 'Contenido técnico y protocolos formativos subidos por la administración de NRC.',
      thumbnail:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuAmXcFntiLYNZyIalKEGU7C6o5vOV-pbmB9QvtQxa1QaJBAbnDRaMfge1N8Hu0cc3ylk3OvAJ9vqBBeYBYuJ2mv5wQPPaHVRIH8533Jga8wzNstjNrLjr7SN-t2vj7EN9TgyHlsYz--R8pJbovqGmxl-C9QeavBNiqda0gTdGygnd1JE6b2WLJmAiouUgquEJ1izMJgec4swRGzhVHV77owkE3-b0xQNX5k2LslNgucJQJAOBUO5Edi',
    };
    setCourses((prev) => [newCourse, ...prev]);
    addToast(`Recurso "${title}" publicado en el catálogo oficial`, 'success');
  };

  // If in dedicated auth screen
  if (currentScreen === 'login') {
    return (
      <>
        <AuthView
          onLoginSuccess={(role: Role) => {
            if (role === 'admin') {
              setCurrentUser(ADMIN_USER);
              setCurrentScreen('admin-analytics');
            } else {
              setCurrentUser(CURRENT_USER);
              setCurrentScreen('learner-dashboard');
            }
            addToast('Sesión iniciada con éxito en NRC Portal', 'success');
          }}
          onNavigate={(screen) => setCurrentScreen(screen)}
          onOpenSupport={() => setIsSupportOpen(true)}
        />
        <SupportModal
          isOpen={isSupportOpen}
          onClose={() => setIsSupportOpen(false)}
          onSubmit={(sub) => addToast(`Consulta recibida: "${sub}". Te responderemos en 24h.`, 'success')}
        />
        <ToastContainer toasts={toasts} onDismiss={removeToast} />
      </>
    );
  }

  return (
    <div className="flex h-screen overflow-hidden bg-background text-on-surface antialiased font-sans">
      {/* Side Navigation Bar */}
      <SideNavBar
        currentScreen={currentScreen}
        onNavigate={(screen) => setCurrentScreen(screen)}
        currentUser={currentUser}
        onSignOut={() => {
          setCurrentScreen('login');
          addToast('Has cerrado sesión correctamente', 'info');
        }}
        onOpenSupport={() => setIsSupportOpen(true)}
        onInviteStaff={() => setCurrentScreen('user-management')}
        isMobileOpen={isMobileMenuOpen}
        onCloseMobile={() => setIsMobileMenuOpen(false)}
      />

      {/* Main App Container */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden relative">
        {/* Top Header */}
        <TopHeader
          currentScreen={currentScreen}
          currentUser={currentUser}
          onToggleRole={handleToggleRole}
          onOpenMobileMenu={() => setIsMobileMenuOpen(true)}
          onOpenSupport={() => setIsSupportOpen(true)}
          onExportReport={() => addToast('Reporte consolidado descargado en Excel/CSV', 'success')}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onNavigate={(screen) => setCurrentScreen(screen)}
        />

        {/* Viewport Canvas (Scrollable) */}
        <main className="flex-1 overflow-y-auto p-4 md:p-8 bg-surface">
          {currentScreen === 'learner-dashboard' && (
            <LearnerDashboardView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onSelectCategory={(cat) => setSelectedCatalogCategory(cat)}
              onOpenCertificate={(cert) => setActiveCertificate(cert)}
            />
          )}

          {currentScreen === 'my-learning' && (
            <MyLearningView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onOpenCertificate={(cert) => setActiveCertificate(cert)}
              onDownloadPortfolio={() => addToast('Portafolio completo descargado en PDF comprimido', 'success')}
            />
          )}

          {currentScreen === 'catalog' && (
            <CatalogView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onEnrollCourse={handleEnrollCourse}
              initialCategoryFilter={selectedCatalogCategory}
            />
          )}

          {currentScreen === 'lesson-video' && (
            <LessonVideoView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onSaveBookmark={() => addToast('Módulo añadido a favoritos', 'info')}
              onDownloadTranscript={() => addToast('Transcripción de la lección descargada en PDF', 'success')}
            />
          )}

          {currentScreen === 'quiz' && (
            <QuizView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onFinishQuiz={(score) => {
                setQuizScore(score);
                setCurrentScreen('quiz-results');
                addToast('Evaluación enviada y calificada', 'success');
              }}
              onSaveProgressToast={() => addToast('Progreso de respuestas guardado localmente', 'info')}
            />
          )}

          {currentScreen === 'quiz-results' && (
            <QuizResultsView
              score={quizScore}
              onNavigate={(screen) => setCurrentScreen(screen)}
              onRetry={() => {
                setCurrentScreen('quiz');
                addToast('Reiniciando cuestionario...', 'info');
              }}
            />
          )}

          {currentScreen === 'admin-analytics' && (
            <AdminAnalyticsView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onExport={() => addToast('Exportando reporte analítico de personal...', 'success')}
            />
          )}

          {currentScreen === 'user-management' && (
            <UserManagementView
              users={users}
              onAddUser={handleAddUser}
              onToggleStatus={handleToggleStatus}
              onDeleteUser={handleDeleteUser}
            />
          )}

          {currentScreen === 'upload-resource' && (
            <UploadResourceView
              onNavigate={(screen) => setCurrentScreen(screen)}
              onPublishResource={handlePublishResource}
              onSaveDraft={() => addToast('Borrador de módulo guardado con éxito', 'info')}
            />
          )}

          {currentScreen === 'settings' && (
            <div className="max-w-2xl mx-auto bg-surface-container-lowest p-8 rounded-2xl border border-surface-variant shadow-xs">
              <h2 className="font-headline font-bold text-2xl text-on-surface mb-2">Configuración del Portal</h2>
              <p className="text-xs text-secondary mb-6">Administra tus preferencias de cuenta, notificaciones y despliegue.</p>
              
              <div className="space-y-4 text-xs">
                <div className="flex items-center justify-between p-3 rounded-xl bg-surface-container-low">
                  <div>
                    <span className="font-bold text-on-surface block">Notificaciones de Despliegue</span>
                    <span className="text-secondary">Recibir alertas de seguridad y cambios de protocolos por SMS</span>
                  </div>
                  <input type="checkbox" defaultChecked className="w-4 h-4 text-primary-container accent-primary-container" />
                </div>

                <div className="flex items-center justify-between p-3 rounded-xl bg-surface-container-low">
                  <div>
                    <span className="font-bold text-on-surface block">Modo sin conexión (Offline Cache)</span>
                    <span className="text-secondary">Descargar automáticamente fichas de emergencia y lecciones marcadas</span>
                  </div>
                  <input type="checkbox" defaultChecked className="w-4 h-4 text-primary-container accent-primary-container" />
                </div>

                <div className="flex items-center justify-between p-3 rounded-xl bg-surface-container-low">
                  <div>
                    <span className="font-bold text-on-surface block">Idioma de Instrucción</span>
                    <span className="text-secondary">Español (América Latina / Misiones Globales)</span>
                  </div>
                  <span className="font-semibold text-primary">ES / EN</span>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Certificate Modal */}
      <CertificateModal
        certificate={activeCertificate}
        onClose={() => setActiveCertificate(null)}
        onDownload={() => {
          addToast('Descarga iniciada: Certificado_NRC_Oficial.pdf', 'success');
          setActiveCertificate(null);
        }}
      />

      {/* Support / Helpdesk Modal */}
      <SupportModal
        isOpen={isSupportOpen}
        onClose={() => setIsSupportOpen(false)}
        onSubmit={(sub) => addToast(`Solicitud enviada: "${sub}". Mesa de ayuda notificada.`, 'success')}
      />

      {/* Global Toast Notifications */}
      <ToastContainer toasts={toasts} onDismiss={removeToast} />
    </div>
  );
}
