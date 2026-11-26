import React, { useState } from 'react';
import { Department, Role, User } from '../../types';

interface UserManagementViewProps {
  users: User[];
  onAddUser: (user: User) => void;
  onToggleStatus: (userId: string) => void;
  onDeleteUser: (userId: string) => void;
}

export const UserManagementView: React.FC<UserManagementViewProps> = ({
  users,
  onAddUser,
  onToggleStatus,
  onDeleteUser,
}) => {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<Role>('employee');
  const [area, setArea] = useState<Department>('Field Ops');
  const [searchQuery, setSearchQuery] = useState('');
  const [filterRole, setFilterRole] = useState<string>('all');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim() || !email.trim()) return;

    const initials = fullName
      .split(' ')
      .map((n) => n[0])
      .slice(0, 2)
      .join('')
      .toUpperCase();

    const newUser: User = {
      id: `usr-${Date.now()}`,
      name: fullName.trim(),
      email: email.trim(),
      role,
      area,
      status: 'Active',
      initials: initials || 'NU',
      joinedDate: new Date().toISOString().split('T')[0],
    };

    onAddUser(newUser);
    setFullName('');
    setEmail('');
    setPassword('');
  };

  const filteredUsers = users.filter((u) => {
    const matchesSearch =
      u.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      u.email.toLowerCase().includes(searchQuery.toLowerCase()) ||
      u.area.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesRole = filterRole === 'all' || u.role === filterRole;
    return matchesSearch && matchesRole;
  });

  return (
    <div className="max-w-[1200px] mx-auto w-full flex flex-col gap-8 pb-16">
      <div className="flex justify-between items-end border-b border-surface-variant pb-6">
        <div>
          <h2 className="font-headline font-bold text-2xl md:text-3xl text-on-surface tracking-tight mb-1">
            Manage Users
          </h2>
          <p className="text-sm text-on-surface-variant">
            Register new personnel or manage existing access rights and operational deployments.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start">
        {/* Registration Form (xl:col-span-4) */}
        <div className="xl:col-span-4 bg-surface-container-lowest rounded-2xl p-6 border border-surface-variant shadow-xs relative overflow-hidden">
          {/* Subtle gradient decoration */}
          <div className="absolute top-0 right-0 w-32 h-32 bg-primary-fixed-dim rounded-full blur-3xl opacity-20 pointer-events-none" />

          <div className="flex items-center gap-2.5 mb-6 relative z-10">
            <div className="w-8 h-8 rounded-lg bg-primary-container/10 flex items-center justify-center text-primary">
              <span className="material-symbols-outlined text-[20px]">person_add</span>
            </div>
            <h3 className="font-headline font-bold text-base text-on-surface">New User</h3>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4 relative z-10">
            <div className="space-y-1">
              <label className="text-xs font-bold text-on-surface-variant block" htmlFor="fullName">
                Full Name
              </label>
              <input
                id="fullName"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Jane Doe"
                required
                className="w-full bg-surface border border-outline-variant/80 rounded-lg p-2.5 text-xs font-medium focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-bold text-on-surface-variant block" htmlFor="email">
                Email Address
              </label>
              <input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="jane.doe@nrc.org"
                required
                className="w-full bg-surface border border-outline-variant/80 rounded-lg p-2.5 text-xs font-medium focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-bold text-on-surface-variant block" htmlFor="password">
                Temporary Password
              </label>
              <input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                className="w-full bg-surface border border-outline-variant/80 rounded-lg p-2.5 text-xs font-medium focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all"
              />
              <p className="text-[11px] text-secondary mt-1">Must be at least 8 characters long.</p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-xs font-bold text-on-surface-variant block" htmlFor="role">
                  System Role
                </label>
                <select
                  id="role"
                  value={role}
                  onChange={(e) => setRole(e.target.value as Role)}
                  className="w-full bg-surface border border-outline-variant/80 rounded-lg p-2 text-xs font-medium focus:outline-none focus:border-primary cursor-pointer"
                >
                  <option value="employee">Employee</option>
                  <option value="admin">Administrator</option>
                  <option value="manager">Manager</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-on-surface-variant block" htmlFor="area">
                  Department / Area
                </label>
                <select
                  id="area"
                  value={area}
                  onChange={(e) => setArea(e.target.value as Department)}
                  className="w-full bg-surface border border-outline-variant/80 rounded-lg p-2 text-xs font-medium focus:outline-none focus:border-primary cursor-pointer"
                >
                  <option value="Field Ops">Field Ops</option>
                  <option value="HQ">Headquarters</option>
                  <option value="Logistics">Logistics</option>
                  <option value="Medical">Medical</option>
                </select>
              </div>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                className="w-full bg-primary-container text-on-primary py-2.5 rounded-lg text-xs font-bold hover:bg-primary transition-colors flex justify-center items-center gap-1.5 cursor-pointer shadow-sm active:scale-95 duration-150"
              >
                <span className="material-symbols-outlined text-[18px]">how_to_reg</span>
                Register User
              </button>
            </div>
          </form>
        </div>

        {/* User Table (xl:col-span-8) */}
        <div className="xl:col-span-8 bg-surface-container-lowest rounded-2xl border border-surface-variant shadow-xs overflow-hidden flex flex-col min-h-[460px]">
          <div className="p-6 border-b border-surface-variant flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 bg-surface-bright">
            <h3 className="font-headline font-bold text-base md:text-lg text-on-surface">
              Active Personnel ({filteredUsers.length})
            </h3>
            <div className="flex items-center gap-2 w-full sm:w-auto">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Buscar personal..."
                className="text-xs px-3 py-1.5 border border-outline-variant rounded-lg bg-surface flex-1 sm:w-48 outline-none"
              />
              <select
                value={filterRole}
                onChange={(e) => setFilterRole(e.target.value)}
                className="text-xs px-2.5 py-1.5 border border-outline-variant rounded-lg bg-surface outline-none cursor-pointer"
              >
                <option value="all">Todos los roles</option>
                <option value="employee">Employee</option>
                <option value="manager">Manager</option>
                <option value="admin">Admin</option>
              </select>
            </div>
          </div>

          <div className="overflow-x-auto flex-1">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface border-b border-surface-variant">
                  <th className="py-3 px-6 text-[11px] font-semibold text-on-surface-variant uppercase tracking-wider">
                    User
                  </th>
                  <th className="py-3 px-6 text-[11px] font-semibold text-on-surface-variant uppercase tracking-wider hidden sm:table-cell">
                    Area
                  </th>
                  <th className="py-3 px-6 text-[11px] font-semibold text-on-surface-variant uppercase tracking-wider">
                    Role
                  </th>
                  <th className="py-3 px-6 text-[11px] font-semibold text-on-surface-variant uppercase tracking-wider">
                    Status
                  </th>
                  <th className="py-3 px-6 text-[11px] font-semibold text-on-surface-variant uppercase tracking-wider text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="text-xs divide-y divide-surface-variant">
                {filteredUsers.map((user) => (
                  <tr key={user.id} className="hover:bg-surface-container-low transition-colors group bg-white">
                    <td className="py-3.5 px-6">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-secondary-container flex items-center justify-center text-on-secondary-container font-bold text-xs shrink-0 overflow-hidden">
                          {user.avatar ? (
                            <img
                              src={user.avatar}
                              alt={user.name}
                              className="w-full h-full object-cover"
                              referrerPolicy="no-referrer"
                            />
                          ) : (
                            user.initials
                          )}
                        </div>
                        <div>
                          <div className="font-bold text-on-surface">{user.name}</div>
                          <div className="text-secondary text-[11px]">{user.email}</div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5 px-6 hidden sm:table-cell text-on-surface-variant font-medium">
                      {user.area}
                    </td>
                    <td className="py-3.5 px-6">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                          user.role === 'admin'
                            ? 'bg-primary-fixed text-on-primary-fixed'
                            : user.role === 'manager'
                            ? 'bg-tertiary-fixed text-on-tertiary-fixed'
                            : 'bg-surface-variant text-on-surface-variant'
                        }`}
                      >
                        {user.role}
                      </span>
                    </td>
                    <td className="py-3.5 px-6">
                      <button
                        onClick={() => onToggleStatus(user.id)}
                        className="flex items-center gap-1.5 cursor-pointer hover:opacity-80"
                        title="Click para alternar estado"
                      >
                        <div
                          className={`w-2 h-2 rounded-full ${
                            user.status === 'Active' ? 'bg-primary-container' : 'bg-outline'
                          }`}
                        />
                        <span
                          className={`font-semibold text-xs ${
                            user.status === 'Active' ? 'text-primary' : 'text-secondary'
                          }`}
                        >
                          {user.status}
                        </span>
                      </button>
                    </td>
                    <td className="py-3.5 px-6 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => onDeleteUser(user.id)}
                          className="p-1 text-secondary hover:text-error transition-colors rounded hover:bg-error-container/20"
                          title="Eliminar usuario"
                        >
                          <span className="material-symbols-outlined text-[18px]">delete</span>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="p-4 border-t border-surface-variant bg-surface-bright mt-auto flex justify-between items-center text-secondary text-xs">
            <span>Showing 1 to {filteredUsers.length} of 124 entries</span>
            <div className="flex gap-1">
              <button className="p-1 border border-outline-variant rounded hover:bg-surface-container disabled:opacity-40">
                <span className="material-symbols-outlined text-[16px]">chevron_left</span>
              </button>
              <button className="p-1 border border-outline-variant rounded hover:bg-surface-container">
                <span className="material-symbols-outlined text-[16px]">chevron_right</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
