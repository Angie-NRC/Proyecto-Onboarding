export type Role = 'employee' | 'admin' | 'manager';
export type UserStatus = 'Active' | 'Offline';
export type Department = 'Field Ops' | 'Logistics' | 'HQ' | 'Medical' | 'Human Resources' | 'Finance';

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
  area: Department;
  status: UserStatus;
  avatar?: string;
  initials: string;
  joinedDate?: string;
}

export interface Course {
  id: string;
  title: string;
  category: string;
  department: Department | 'Operaciones en Terreno' | 'Logística & Flotas' | 'Ética & Protección' | 'Salud Mental & Apoyo' | 'Finanzas & Subvenciones' | 'Comunicaciones Críticas';
  level: 'Básico' | 'Intermedio' | 'Avanzado';
  lessonsCount: number;
  durationHours: number;
  rating: number;
  reviewsCount?: number;
  isMandatory?: boolean;
  isRequiredForDeployment?: boolean;
  hasCertificate?: boolean;
  hasAssessments?: boolean;
  isLocked?: boolean;
  requiredPrerequisite?: string;
  progress?: number;
  description: string;
  thumbnail: string;
}

export interface QuizQuestion {
  id: number;
  number: number;
  category: string;
  question: string;
  options: string[];
  correctAnswer: number; // 0-indexed
  userAnswer?: number;
  explanation?: string;
}

export interface LearningHistoryItem {
  id: string;
  courseName: string;
  category: string;
  completionDate: string;
  duration: string;
  status: 'Completado' | 'En Progreso';
  score?: number;
}

export interface CertificateItem {
  id: string;
  title: string;
  issueDate: string;
  verificationCode: string;
  recipient: string;
  grade?: string;
  hours: number;
}

export type ActiveScreen =
  | 'learner-dashboard'
  | 'my-learning'
  | 'catalog'
  | 'lesson-video'
  | 'quiz'
  | 'quiz-results'
  | 'admin-analytics'
  | 'user-management'
  | 'upload-resource'
  | 'settings'
  | 'login';
