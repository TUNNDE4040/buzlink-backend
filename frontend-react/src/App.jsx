import { useMemo, useState } from "react";

const defaultState = {
  apiBase: "http://127.0.0.1:8000/api",
  regEmail: "",
  regName: "",
  regPassword: "password123",
  regRole: "customer",
  regLocation: "Yaba, Lagos",
  loginEmail: "",
  loginPassword: "password123",
  serviceCategory: "electrician",
  serviceTitle: "Quick Home Repair",
  serviceDescription: "Reliable home maintenance service in Lagos.",
  serviceLocation: "Ikeja, Lagos",
  bookingServiceId: "",
  bookingDate: "2026-02-20",
  bookingNote: "Need urgent help",
  bookingLocation: "Yaba, Lagos"
};

export default function App() {
  const [state, setState] = useState(defaultState);
  const [token, setToken] = useState("");
  const [whoami, setWhoami] = useState("None");
  const [output, setOutput] = useState("");
  const [metrics, setMetrics] = useState(null);

  const apiBase = useMemo(() => state.apiBase.trim().replace(/\/$/, ""), [state.apiBase]);

  const update = (key, value) => setState((prev) => ({ ...prev, [key]: value }));

  async function request(path, options = {}) {
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {})
    };
    if (token) headers.Authorization = `Bearer ${token}`;

    const response = await fetch(`${apiBase}${path}`, { ...options, headers });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Request failed: ${response.status}`);
    return data;
  }

  async function run(label, fn) {
    try {
      const data = await fn();
      setOutput(`${label}\n${JSON.stringify(data, null, 2)}`);
    } catch (error) {
      setOutput(`${label}\n${error.message}`);
    }
  }

  return (
    <main className="container">
      <h1>Buzlink React Client</h1>
      <p className="hint">Use this as the React baseline instead of static frontend.</p>

      <section className="card">
        <label>
          API Base URL
          <input value={state.apiBase} onChange={(e) => update("apiBase", e.target.value)} />
        </label>
      </section>

      <section className="card grid">
        <div>
          <h2>Register</h2>
          <label>Email <input value={state.regEmail} onChange={(e) => update("regEmail", e.target.value)} /></label>
          <label>Full Name <input value={state.regName} onChange={(e) => update("regName", e.target.value)} /></label>
          <label>Password <input type="password" value={state.regPassword} onChange={(e) => update("regPassword", e.target.value)} /></label>
          <label>Role
            <select value={state.regRole} onChange={(e) => update("regRole", e.target.value)}>
              <option value="customer">customer</option>
              <option value="provider">provider</option>
            </select>
          </label>
          <label>Location <input value={state.regLocation} onChange={(e) => update("regLocation", e.target.value)} /></label>
          <button
            onClick={() =>
              run("Register", () =>
                request("/auth/register", {
                  method: "POST",
                  body: JSON.stringify({
                    email: state.regEmail,
                    full_name: state.regName,
                    password: state.regPassword,
                    role: state.regRole,
                    location: state.regLocation
                  })
                })
              )
            }
          >
            Register
          </button>
        </div>

        <div>
          <h2>Login</h2>
          <label>Email <input value={state.loginEmail} onChange={(e) => update("loginEmail", e.target.value)} /></label>
          <label>Password <input type="password" value={state.loginPassword} onChange={(e) => update("loginPassword", e.target.value)} /></label>
          <button
            onClick={() =>
              run("Login", async () => {
                const login = await request("/auth/login", {
                  method: "POST",
                  body: JSON.stringify({ email: state.loginEmail, password: state.loginPassword })
                });
                setToken(login.access_token);
                const me = await request("/auth/me");
                setWhoami(`${me.email} (${me.role})`);
                return { login, me };
              })
            }
          >
            Login
          </button>
          <p><strong>Logged in as:</strong> {whoami}</p>
        </div>
      </section>

      <section className="card grid">
        <div>
          <h2>Create Service</h2>
          <label>Category
            <select value={state.serviceCategory} onChange={(e) => update("serviceCategory", e.target.value)}>
              <option value="electrician">electrician</option>
              <option value="plumber">plumber</option>
            </select>
          </label>
          <label>Title <input value={state.serviceTitle} onChange={(e) => update("serviceTitle", e.target.value)} /></label>
          <label>Description <textarea value={state.serviceDescription} onChange={(e) => update("serviceDescription", e.target.value)} /></label>
          <label>Location <input value={state.serviceLocation} onChange={(e) => update("serviceLocation", e.target.value)} /></label>
          <button
            onClick={() =>
              run("Create Service", () =>
                request("/services", {
                  method: "POST",
                  body: JSON.stringify({
                    category: state.serviceCategory,
                    title: state.serviceTitle,
                    description: state.serviceDescription,
                    location: state.serviceLocation
                  })
                })
              )
            }
          >
            Create Service
          </button>
        </div>

        <div>
          <h2>Create Booking</h2>
          <label>Service ID <input value={state.bookingServiceId} onChange={(e) => update("bookingServiceId", e.target.value)} /></label>
          <label>Requested Date <input value={state.bookingDate} onChange={(e) => update("bookingDate", e.target.value)} /></label>
          <label>Note <input value={state.bookingNote} onChange={(e) => update("bookingNote", e.target.value)} /></label>
          <label>Location <input value={state.bookingLocation} onChange={(e) => update("bookingLocation", e.target.value)} /></label>
          <button
            onClick={() =>
              run("Create Booking", () =>
                request("/bookings", {
                  method: "POST",
                  body: JSON.stringify({
                    service_id: Number(state.bookingServiceId),
                    requested_date: state.bookingDate,
                    note: state.bookingNote,
                    location: state.bookingLocation
                  })
                })
              )
            }
          >
            Create Booking
          </button>
        </div>
      </section>

      <section className="card">
        <h2>Provider Metrics</h2>
        <button
          onClick={() =>
            run("Metrics", async () => {
              const data = await request("/metrics/overview");
              setMetrics(data);
              return data;
            })
          }
        >
          Load Metrics
        </button>
        {metrics && (
          <div className="metrics-grid">
            <Metric label="Users" value={metrics.users.total} />
            <Metric label="Customers" value={metrics.users.customers} />
            <Metric label="Providers" value={metrics.users.providers} />
            <Metric label="Services" value={metrics.services.total} />
            <Metric label="Bookings" value={metrics.bookings.total} />
            <Metric label="Pending" value={metrics.bookings.pending} />
            <Metric label="Accepted" value={metrics.bookings.accepted} />
            <Metric label="Rejected" value={metrics.bookings.rejected} />
            <Metric label="Acceptance %" value={`${metrics.bookings.acceptance_rate_percent}%`} />
          </div>
        )}
      </section>

      <section className="card">
        <h2>Output</h2>
        <pre>{output}</pre>
      </section>
    </main>
  );
}

function Metric({ label, value }) {
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
