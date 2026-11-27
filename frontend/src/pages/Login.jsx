import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("customer@demo.com");
  const [password, setPassword] = useState("password123");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <h1>Welcome back</h1>
        <p className="muted">Log in to the AI Helpdesk</p>

        {error && <div className="error-box">{error}</div>}

        <label>Email</label>
        <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required />

        <label>Password</label>
        <input
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          type="password"
          required
        />

        <button className="btn btn-primary" disabled={busy}>
          {busy ? "Logging in..." : "Log in"}
        </button>

        <p className="muted small">
          No account? <Link to="/signup">Sign up</Link>
        </p>

        <div className="demo-hint">
          <strong>Demo logins</strong> (after running seed.py), password{" "}
          <code>password123</code>:
          <br />
          customer@demo.com · agent@demo.com · admin@demo.com
        </div>
      </form>
    </div>
  );
}
