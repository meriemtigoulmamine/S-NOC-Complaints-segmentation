// Theme context: dark/light mode. The choice is persisted in localStorage
// ('theme' key) and applied by toggling the 'dark' class on <html>, which
// Tailwind's dark: variants and CSS variables respond to.
import { createContext, useContext, useState, useEffect, type ReactNode } from 'react';

// Value exposed to consumers through the useTheme() hook.
interface ThemeContextType {
  dark: boolean;
  setDark: (v: boolean) => void;
}

const ThemeContext = createContext<ThemeContextType | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  // Initial value comes from localStorage so the theme survives reloads.
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark');

  // Sync the class on the root element and persist whenever the value changes.
  useEffect(() => {
    if (dark) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    localStorage.setItem('theme', dark ? 'dark' : 'light');
  }, [dark]);

  return (
    <ThemeContext.Provider value={{ dark, setDark }}>
      {children}
    </ThemeContext.Provider>
  );
}

// Hook that throws if used outside of the ThemeProvider tree.
export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider');
  return ctx;
}
