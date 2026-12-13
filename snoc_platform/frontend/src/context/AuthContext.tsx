// Authentication context. Currently a mock: on mount it auto-logs the user
// in as an admin (no backend call), and `login` always succeeds. Components
// read `user`/`isAuthenticated` to gate access and render the user's role.
import { createContext, useContext, useState, useCallback, useEffect, type ReactNode } from 'react';

// The two supported dashboard roles: admins see all pages, animateurs only
// the execute page (see ADMIN_PAGES/ANIMATEUR_PAGES in App.tsx).
type Role = 'admin' | 'animateur';

interface User {
  email: string;
  role: Role;
  name: string;
}

// Value exposed to consumers through the useAuth() hook.
interface AuthContextType {
  user: User | null;
  login: (email: string, password: string) => Promise<boolean>;
  logout: () => void;
  isAuthenticated: boolean;
  loading: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Mock authentication: always restore the admin session on mount instead
  // of validating a stored JWT against the backend.
  useEffect(() => {
    setUser({ email: 'admin@snoc.dz', role: 'admin', name: 'Admin SNOC' });
    setLoading(false);
  }, []);

  // Mock login: accepts any credentials and reports success.
  const login = useCallback(async (_email: string, _password: string): Promise<boolean> => {
    return true;
  }, []);

  // Clear the session, which flips isAuthenticated to false.
  const logout = useCallback(() => {
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, login, logout, isAuthenticated: !!user, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

// Hook that throws if used outside of the AuthProvider tree.
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
