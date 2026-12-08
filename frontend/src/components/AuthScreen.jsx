import { useState } from "react";
import { api } from "../api";

export function AuthScreen({ mode, onMode, onAuthed }) {
  const [form, setForm] = useState({
    organization_name: "",
    email: "",
    password: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const path = mode === "register" ? "/auth/register" : "/auth/login";
      const body =
        mode === "register"
          ? form
          : { email: form.email, password: form.password };
      const data = await api(path, { method: "POST", body });
      onAuthed(data.access_token, data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-shell">
      <aside className="auth-brand">
        <p className="kicker">Internship prototype</p>
        <h1>Royal Webtech</h1>
        <p>
          Multi-tenant cloud control plane: organizations, JWT roles, physical
          nodes, and VM placement with four schedulers.
        </p>
      </aside>
      <form className="panel auth-card" onSubmit={submit}>
        <h2>{mode === "register" ? "Create organization" : "Sign in"}</h2>
        {mode === "register" && (
          <label>
            Organization
            <input
              required
              minLength={2}
              value={form.organization_name}
              onChange={(e) =>
                setForm({ ...form, organization_name: e.target.value })
              }
              placeholder="Acme Cloud"
            />
          </label>
        )}
        <label>
          Email
          <input
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            placeholder="you@org.com"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            required
            minLength={8}
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            placeholder="min 8 characters"
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button type="submit" disabled={busy}>
          {busy
            ? "Working…"
            : mode === "register"
              ? "Register tenant"
              : "Enter console"}
        </button>
        <p className="switch">
          {mode === "register" ? "Already have access?" : "New tenant?"}{" "}
          <button
            type="button"
            className="link"
            onClick={() => onMode(mode === "register" ? "login" : "register")}
          >
            {mode === "register" ? "Sign in" : "Register organization"}
          </button>
        </p>
      </form>
    </div>
  );
}