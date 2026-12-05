"use client";

import { createContext, useContext, useEffect, useState } from "react";

export type AtelierTheme = "light" | "dark";

interface ThemeContextValue {
  theme: AtelierTheme;
  toggleTheme: () => void;
  setTheme: (theme: AtelierTheme) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "light",
  toggleTheme: () => {},
  setTheme: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<AtelierTheme>("light");

  useEffect(() => {
    const stored = typeof window !== "undefined" ? localStorage.getItem("vestiai_obsidian_atelier_theme") : null;
    const initial: AtelierTheme = stored === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", initial);
    Promise.resolve().then(() => setThemeState(initial));
  }, []);

  const setTheme = (next: AtelierTheme) => {
    setThemeState(next);
    if (typeof window !== "undefined") {
      localStorage.setItem("vestiai_obsidian_atelier_theme", next);
      document.documentElement.setAttribute("data-theme", next);
    }
  };

  const toggleTheme = () => {
    setTheme(theme === "light" ? "dark" : "light");
  };

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useAtelierTheme() {
  return useContext(ThemeContext);
}
