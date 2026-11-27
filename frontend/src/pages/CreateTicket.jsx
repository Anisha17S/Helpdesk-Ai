import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";

export default function CreateTicket() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const ticket = await api.createTicket({ title, description });
      navigate(`/tickets/${ticket.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="form-page">
      <h1>New Support Ticket</h1>
      <p className="muted">
        Describe your issue and our AI will automatically categorize and prioritize it.
      </p>

      <form className="card-form" onSubmit={handleSubmit}>
        {error && <div className="error-box">{error}</div>}

        <label>Title</label>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Short summary of your issue"
          required
        />

        <label>Description</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Give as much detail as you can..."
          rows={8}
          required
        />

        <button className="btn btn-primary" disabled={busy}>
          {busy ? "Submitting..." : "Submit Ticket"}
        </button>
      </form>
    </div>
  );
}
