import { useEffect, useState } from "react";
import { api, clearSession, getStoredUser, setSession } from "./api";
import { AuthScreen } from "./components/AuthScreen";
import { Console } from "./components/Console";

export default function App() {
  const [user, setUser] = useState(getStoredUser());
  const [mode, setMode] = useState("login");
  const [loading, setLoading] = useState(Boolean(getStoredUser()));

  useEffect(() => {
    if (!user) {
      setLoading(false);
      return;
    }
    api("/auth/me")
      .then((profile) => {
        setUser(profile);
        setSession(undefined, profile);
      })
      .catch(() => {
        clearSession();
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="boot">Loading console…</div>;
  }

  if (!user) {
    return (
      <AuthScreen
        mode={mode}
        onMode={setMode}
        onAuthed={(token, profile) => {
          setSession(token, profile);
          setUser(profile);
        }}
      />
    );
  }

  return (
    <Console
      user={user}
      onLogout={() => {
        clearSession();
        setUser(null);
      }}
    />
  );
}