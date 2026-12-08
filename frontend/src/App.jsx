import { useEffect, useMemo, useState } from "react";
import { api, clearSession, getStoredUser, setSession } from "./api";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "vms", label: "Virtual machines" },
  { id: "nodes", label: "Physical nodes" },
  { id: "team", label: "Team" },
];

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

function AuthScreen({ mode, onMode, onAuthed }) {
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
        <ul>
          <li>Tenants cannot see each other’s VMs</li>
          <li>Over-allocation is rejected at schedule time</li>
          <li>Admin / operator / viewer permissions</li>
        </ul>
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
          {busy ? "Working…" : mode === "register" ? "Register tenant" : "Enter console"}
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

function Console({ user, onLogout }) {
  const [tab, setTab] = useState("overview");
  const [nodes, setNodes] = useState([]);
  const [vms, setVms] = useState([]);
  const [team, setTeam] = useState([]);
  const [algorithms, setAlgorithms] = useState([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const canWriteVms = user.role === "admin" || user.role === "operator";
  const isAdmin = user.role === "admin";

  async function refresh() {
    const [nodeData, vmData, algoData] = await Promise.all([
      api("/nodes"),
      api("/vms"),
      api("/scheduler/algorithms"),
    ]);
    setNodes(nodeData);
    setVms(vmData);
    setAlgorithms(algoData.algorithms || []);
    if (isAdmin) {
      setTeam(await api("/users"));
    }
  }

  useEffect(() => {
    refresh().catch((err) => setError(err.message));
  }, []);

  async function run(action, success) {
    setError("");
    setNotice("");
    try {
      const result = await action();
      await refresh();
      setNotice(success || result.message || "Done");
    } catch (err) {
      setError(err.message);
    }
  }

  const stats = useMemo(() => {
    const cpu = nodes.reduce((sum, n) => sum + n.total_cpu, 0);
    const ram = nodes.reduce((sum, n) => sum + n.total_ram, 0);
    const usedCpu = nodes.reduce((sum, n) => sum + n.used_cpu, 0);
    const usedRam = nodes.reduce((sum, n) => sum + n.used_ram, 0);
    return { cpu, ram, usedCpu, usedRam, running: vms.filter((v) => v.status === "running").length };
  }, [nodes, vms]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <p className="kicker">Royal Webtech</p>
          <strong>{user.organization_name}</strong>
        </div>
        <div className="who">
          <span className="pill">{user.role}</span>
          <span>{user.email}</span>
          <button className="ghost" onClick={onLogout}>
            Sign out
          </button>
        </div>
      </header>

      <nav className="tabs">
        {TABS.map((item) => (
          <button
            key={item.id}
            className={tab === item.id ? "active" : ""}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      {(error || notice) && (
        <div className={`banner ${error ? "bad" : "ok"}`}>
          {error || notice}
        </div>
      )}

      {tab === "overview" && (
        <Overview stats={stats} nodes={nodes} algorithms={algorithms} vms={vms} />
      )}
      {tab === "vms" && (
        <VmPanel
          vms={vms}
          algorithms={algorithms}
          canWrite={canWriteVms}
          onCreate={(body) => run(() => api("/vms", { method: "POST", body }))}
          onStart={(id) => run(() => api(`/vms/${id}/start`, { method: "POST" }))}
          onStop={(id) => run(() => api(`/vms/${id}/stop`, { method: "POST" }))}
          onDelete={(id) => run(() => api(`/vms/${id}`, { method: "DELETE" }))}
        />
      )}
      {tab === "nodes" && (
        <NodePanel
          nodes={nodes}
          isAdmin={isAdmin}
          onCreate={(body) => run(() => api("/nodes", { method: "POST", body }))}
        />
      )}
      {tab === "team" && (
        <TeamPanel
          team={team}
          isAdmin={isAdmin}
          onInvite={(body) => run(() => api("/users", { method: "POST", body }))}
        />
      )}
    </div>
  );
}

function Overview({ stats, nodes, algorithms, vms }) {
  return (
    <section className="grid">
      <article className="panel metric">
        <span>Cluster CPU</span>
        <strong>
          {stats.usedCpu}/{stats.cpu}
        </strong>
      </article>
      <article className="panel metric">
        <span>Cluster RAM (GB)</span>
        <strong>
          {stats.usedRam}/{stats.ram}
        </strong>
      </article>
      <article className="panel metric">
        <span>Running VMs (this tenant)</span>
        <strong>{stats.running}</strong>
      </article>
      <article className="panel span-2">
        <h3>Shared physical nodes</h3>
        <p className="muted">
          Capacity is global. Only your organization’s VMs are listed below.
        </p>
        {nodes.map((node) => (
          <div key={node.id} className="bar-row">
            <div>
              <b>{node.name}</b>
              <small>
                CPU {node.used_cpu}/{node.total_cpu} · RAM {node.used_ram}/
                {node.total_ram}
              </small>
            </div>
            <div className="bars">
              <Meter value={node.used_cpu} max={node.total_cpu} />
              <Meter value={node.used_ram} max={node.total_ram} />
            </div>
          </div>
        ))}
      </article>
      <article className="panel">
        <h3>Schedulers</h3>
        {algorithms.map((algo) => (
          <p key={algo.id}>
            <b>{algo.name}</b>
            <br />
            <span className="muted">{algo.description}</span>
          </p>
        ))}
      </article>
      <article className="panel span-3">
        <h3>Tenant VMs</h3>
        {vms.length === 0 ? (
          <p className="muted">No VMs yet. Open Virtual machines to allocate one.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Node</th>
                <th>CPU</th>
                <th>RAM</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {vms.map((vm) => (
                <tr key={vm.id}>
                  <td>{vm.name}</td>
                  <td>{vm.node_name || "—"}</td>
                  <td>{vm.cpu}</td>
                  <td>{vm.ram}</td>
                  <td>
                    <span className={`pill ${vm.status}`}>{vm.status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </article>
    </section>
  );
}

function VmPanel({ vms, algorithms, canWrite, onCreate, onStart, onStop, onDelete }) {
  const [form, setForm] = useState({
    name: "",
    cpu: 2,
    ram: 4,
    algorithm: "least_loaded",
  });

  return (
    <section className="split">
      <form
        className="panel"
        onSubmit={(event) => {
          event.preventDefault();
          onCreate({
            ...form,
            cpu: Number(form.cpu),
            ram: Number(form.ram),
          });
        }}
      >
        <h3>Allocate VM</h3>
        {!canWrite && (
          <p className="muted">Viewer role is read-only.</p>
        )}
        <label>
          Name
          <input
            required
            disabled={!canWrite}
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="web-1"
          />
        </label>
        <div className="row">
          <label>
            CPU
            <input
              type="number"
              min="1"
              required
              disabled={!canWrite}
              value={form.cpu}
              onChange={(e) => setForm({ ...form, cpu: e.target.value })}
            />
          </label>
          <label>
            RAM (GB)
            <input
              type="number"
              min="1"
              required
              disabled={!canWrite}
              value={form.ram}
              onChange={(e) => setForm({ ...form, ram: e.target.value })}
            />
          </label>
        </div>
        <label>
          Scheduler
          <select
            disabled={!canWrite}
            value={form.algorithm}
            onChange={(e) => setForm({ ...form, algorithm: e.target.value })}
          >
            {algorithms.map((algo) => (
              <option key={algo.id} value={algo.id}>
                {algo.name}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={!canWrite}>
          Place VM
        </button>
      </form>
      <div className="panel">
        <h3>Fleet</h3>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Node</th>
              <th>CPU / RAM</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {vms.map((vm) => (
              <tr key={vm.id}>
                <td>{vm.name}</td>
                <td>{vm.node_name || "—"}</td>
                <td>
                  {vm.cpu} / {vm.ram}
                </td>
                <td>
                  <span className={`pill ${vm.status}`}>{vm.status}</span>
                </td>
                <td className="actions">
                  {vm.status === "running" ? (
                    <button
                      className="ghost"
                      disabled={!canWrite}
                      onClick={() => onStop(vm.id)}
                    >
                      Stop
                    </button>
                  ) : (
                    <button
                      className="ghost"
                      disabled={!canWrite}
                      onClick={() => onStart(vm.id)}
                    >
                      Start
                    </button>
                  )}
                  <button
                    className="ghost danger"
                    disabled={!canWrite}
                    onClick={() => onDelete(vm.id)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function NodePanel({ nodes, isAdmin, onCreate }) {
  const [form, setForm] = useState({ name: "", total_cpu: 8, total_ram: 16 });

  return (
    <section className="split">
      <form
        className="panel"
        onSubmit={(event) => {
          event.preventDefault();
          onCreate({
            ...form,
            total_cpu: Number(form.total_cpu),
            total_ram: Number(form.total_ram),
          });
        }}
      >
        <h3>Register node</h3>
        <p className="muted">
          Physical hosts are shared by every tenant. Only admins can add them.
        </p>
        <label>
          Name
          <input
            required
            disabled={!isAdmin}
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="gpu-delta"
          />
        </label>
        <div className="row">
          <label>
            CPU cores
            <input
              type="number"
              min="1"
              disabled={!isAdmin}
              value={form.total_cpu}
              onChange={(e) => setForm({ ...form, total_cpu: e.target.value })}
            />
          </label>
          <label>
            RAM (GB)
            <input
              type="number"
              min="1"
              disabled={!isAdmin}
              value={form.total_ram}
              onChange={(e) => setForm({ ...form, total_ram: e.target.value })}
            />
          </label>
        </div>
        <button type="submit" disabled={!isAdmin}>
          Add node
        </button>
      </form>
      <div className="panel">
        <h3>Inventory</h3>
        <table>
          <thead>
            <tr>
              <th>Node</th>
              <th>CPU free</th>
              <th>RAM free</th>
            </tr>
          </thead>
          <tbody>
            {nodes.map((node) => (
              <tr key={node.id}>
                <td>{node.name}</td>
                <td>
                  {node.free_cpu} / {node.total_cpu}
                </td>
                <td>
                  {node.free_ram} / {node.total_ram}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function TeamPanel({ team, isAdmin, onInvite }) {
  const [form, setForm] = useState({
    email: "",
    password: "",
    role: "operator",
  });

  if (!isAdmin) {
    return (
      <section className="panel">
        <h3>Team</h3>
        <p className="muted">Only organization admins can view and invite members.</p>
      </section>
    );
  }

  return (
    <section className="split">
      <form
        className="panel"
        onSubmit={(event) => {
          event.preventDefault();
          onInvite(form);
        }}
      >
        <h3>Invite member</h3>
        <label>
          Email
          <input
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
        </label>
        <label>
          Temporary password
          <input
            type="password"
            required
            minLength={8}
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
        </label>
        <label>
          Role
          <select
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
          >
            <option value="admin">admin — nodes, users, VMs</option>
            <option value="operator">operator — VMs only</option>
            <option value="viewer">viewer — read only</option>
          </select>
        </label>
        <button type="submit">Add user</button>
      </form>
      <div className="panel">
        <h3>Members</h3>
        <table>
          <thead>
            <tr>
              <th>Email</th>
              <th>Role</th>
            </tr>
          </thead>
          <tbody>
            {team.map((member) => (
              <tr key={member.id}>
                <td>{member.email}</td>
                <td>
                  <span className="pill">{member.role}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Meter({ value, max }) {
  const pct = max ? Math.min(100, Math.round((value / max) * 100)) : 0;
  return (
    <div className="meter">
      <div style={{ width: `${pct}%` }} />
    </div>
  );
}
