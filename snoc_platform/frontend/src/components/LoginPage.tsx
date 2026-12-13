// Login screen: collects email/password, validates the fields client-side,
// and delegates authentication to AuthContext (which is mocked). Includes a
// theme toggle and demo credential hints for development.
import { useState } from 'react';
import { Moon, Sun } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';

export function LoginPage() {
  const { login } = useAuth();
  const { dark, setDark } = useTheme();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  // Validate both fields are filled, then call the auth login.
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email || !password) {
      setError('Veuillez remplir tous les champs');
      return;
    }
    const ok = await login(email, password);
    if (!ok) setError('Email ou mot de passe incorrect');
  };

  return (
    // Full-screen centered layout with a theme toggle in the corner.
    <div className="flex items-center justify-center min-h-screen relative" style={{ backgroundColor: "var(--bg)" }}>
      {/* Theme switch (sun/moon icon). */}
      <button
        onClick={() => setDark(!dark)}
        className="absolute top-4 right-4 w-9 h-9 rounded-full flex items-center justify-center cursor-pointer transition-all duration-200 hover:opacity-80"
        style={{ backgroundColor: "var(--input-bg)" }}
      >
        {dark ? <Sun size={16} style={{ color: "var(--text)" }} /> : <Moon size={16} style={{ color: "var(--text)" }} />}
      </button>
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm rounded-2xl p-8 shadow-lg"
        style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}
      >
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold" style={{ color: "var(--text)" }}>SNOC</h1>
          <p className="text-sm mt-1" style={{ color: "var(--text-muted)" }}>Connectez-vous</p>
        </div>

        <div className="flex flex-col gap-4">
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            className="w-full px-4 py-2.5 rounded-xl text-sm border outline-none focus:ring-2 focus:ring-[#C60000]/20 focus:border-[#C60000] transition-all"
            style={{ backgroundColor: "var(--bg)", borderColor: "var(--border)", color: "var(--text)" }}
          />
          <input
            type="password"
            placeholder="Mot de passe"
            value={password}
            onChange={e => setPassword(e.target.value)}
            className="w-full px-4 py-2.5 rounded-xl text-sm border outline-none focus:ring-2 focus:ring-[#C60000]/20 focus:border-[#C60000] transition-all"
            style={{ backgroundColor: "var(--bg)", borderColor: "var(--border)", color: "var(--text)" }}
          />
          {error && <p className="text-red-600 text-xs text-center">{error}</p>}
          <button
            type="submit"
            className="w-full py-2.5 rounded-xl text-sm font-semibold text-white bg-[#C60000] hover:bg-[#a80000] transition-colors cursor-pointer"
          >
            Se connecter
          </button>
        </div>

        {/* Demo credentials shown for the mock authentication. */}
        <div className="mt-6 text-xs text-center" style={{ color: "var(--text-muted)" }}>
          <p>Démo — utilisez :</p>
          <p className="mt-1"><strong>admin@snoc.dz</strong> / admin123</p>
          <p><strong>animateur@snoc.dz</strong> / anim123</p>
        </div>
      </form>
    </div>
  );
}
