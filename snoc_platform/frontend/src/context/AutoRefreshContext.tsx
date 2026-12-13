// Auto-refresh context: a global on/off switch controlling whether pages
// poll their data on an interval. The preference is persisted in
// localStorage so it survives page reloads, and defaults to enabled.
import { createContext, useContext, useState, useCallback, useEffect, type ReactNode } from "react";

// Value exposed to consumers through the useAutoRefresh() hook.
interface AutoRefreshContextType {
  autoRefresh: boolean;
  toggleAutoRefresh: () => void;
  setAutoRefresh: (value: boolean) => void;
}

const AutoRefreshContext = createContext<AutoRefreshContextType | undefined>(undefined);

export function AutoRefreshProvider({ children }: { children: ReactNode }) {
  // Initialize from localStorage ("autoRefresh" JSON flag), default true.
  const [autoRefresh, setAutoRefresh] = useState(() => {
    const saved = localStorage.getItem("autoRefresh");
    return saved ? JSON.parse(saved) : true;
  });

  // Persist every change back to localStorage.
  useEffect(() => {
    localStorage.setItem("autoRefresh", JSON.stringify(autoRefresh));
  }, [autoRefresh]);

  // Flip the current value.
  const toggleAutoRefresh = useCallback(() => {
    setAutoRefresh((prev) => !prev);
  }, []);

  return (
    <AutoRefreshContext.Provider value={{ autoRefresh, toggleAutoRefresh, setAutoRefresh }}>
      {children}
    </AutoRefreshContext.Provider>
  );
}

// Hook that throws if used outside of the AutoRefreshProvider tree.
export function useAutoRefresh() {
  const context = useContext(AutoRefreshContext);
  if (!context) {
    throw new Error("useAutoRefresh must be used within an AutoRefreshProvider");
  }
  return context;
}
