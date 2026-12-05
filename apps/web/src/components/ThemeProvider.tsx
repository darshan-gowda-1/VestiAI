"use client";

import { createContext, useContext, useEffect, useState } from "react";

export type AtelierTheme = "dark" | "light";

interface ThemeContextValue {
  theme: AtelierTheme;
  toggleTheme: () => void;
  setTheme: (theme: AtelierTheme) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "dark",
  toggleTheme: () => {},
  setTheme: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<AtelierTheme>("dark");

  useEffect(() => {
    const stored = typeof window !== "undefined" ? localStorage.getItem("vestiai_theme") : null;
    const initial: AtelierTheme = stored === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", initial);
    Promise.resolve().then(() => setThemeState(initial));
  }, []);

  const setTheme = (next: AtelierTheme) => {
    setThemeState(next);
    if (typeof window !== "undefined") {
      localStorage.setItem("vestiai_theme", next);
      document.documentElement.setAttribute("data-theme", next);
    }
  };

  const toggleTheme = () => {
    setTheme(theme === "dark" ? "light" : "dark");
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
