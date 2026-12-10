import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("educheck_token");
    if (!token) {
      setReady(true);
      return;
    }
    api("/api/auth/me")
      .then((data) => setUser(data.user))
      .catch(() => {
        localStorage.removeItem("educheck_token");
        localStorage.removeItem("educheck_user");
      })
      .finally(() => setReady(true));
  }, []);

  function saveSession(data) {
    localStorage.setItem("educheck_token", data.token);
    localStorage.setItem("educheck_user", JSON.stringify(data.user));
    setUser(data.user);
  }

  function logout() {
    localStorage.removeItem("educheck_token");
    localStorage.removeItem("educheck_user");
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, ready, saveSession, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
