import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { api } from "../api";

const STATUS_COLORS = {
  open: "status-open",
  in_progress: "status-progress",
  resolved: "status-resolved",
};

const PRIORITY_COLORS = {
  low: "priority-low",
  medium: "priority-medium",
  high: "priority-high",
  urgent: "priority-urgent",
};

export default function Dashboard() {
  const { user } = useAuth();
  const [tickets, setTickets] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const isAgent = user?.role === "agent" || user?.role === "admin";

  async function load() {
    setLoading(true);
    setError("");
    try {
      const params = {};
      if (statusFilter) params.status_filter = statusFilter;
      if (priorityFilter) params.priority_filter = priorityFilter;
      const data = await api.listTickets(params);
      setTickets(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, priorityFilter]);

  // Agents: tickets that need a human (escalated, unresolved) float to the top,
  // then sort by priority. Bot-handled tickets sink lower since no action is needed yet.
  const sorted = [...tickets].sort((a, b) => {
    if (isAgent) {
      const aNeedsHuman = a.escalated && a.status !== "resolved" ? 0 : 1;
      const bNeedsHuman = b.escalated && b.status !== "resolved" ? 0 : 1;
      if (aNeedsHuman !== bNeedsHuman) return aNeedsHuman - bNeedsHuman;
    }
    const order = { urgent: 0, high: 1, medium: 2, low: 3 };
    return order[a.priority] - order[b.priority];
  });

  return (
    <div>
      <div className="page-header">
        <h1>{isAgent ? "All Tickets" : "My Tickets"}</h1>
        {!isAgent && (
          <Link to="/tickets/new" className="btn btn-primary">
            + New Ticket
          </Link>
        )}
      </div>

      <div className="filters">
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
        </select>
        <select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}>
          <option value="">All priorities</option>
          <option value="urgent">Urgent</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </div>

      {error && <div className="error-box">{error}</div>}
      {loading ? (
        <p className="muted">Loading tickets...</p>
      ) : sorted.length === 0 ? (
        <div className="empty-state">
          <p>No tickets here yet.</p>
          {!isAgent && (
            <Link to="/tickets/new" className="btn btn-primary">
              Create your first ticket
            </Link>
          )}
        </div>
      ) : (
        <div className="ticket-list">
          {sorted.map((t) => (
            <Link to={`/tickets/${t.id}`} key={t.id} className="ticket-row">
              <div className="ticket-row-main">
                <span className={`pill ${PRIORITY_COLORS[t.priority]}`}>{t.priority}</span>
                <span className="ticket-title">{t.title}</span>
              </div>
              <div className="ticket-row-meta">
                <span className="pill-outline">{t.category}</span>
                <span className={`pill ${STATUS_COLORS[t.status]}`}>
                  {t.status.replace("_", " ")}
                </span>
                {isAgent && (
                  <span className="muted small">by {t.creator_name}</span>
                )}
                {t.status !== "resolved" && (
                  t.escalated ? (
                    t.assignee_name ? (
                      <span className="pill pill-assigned">👤 Assigned: {t.assignee_name}</span>
                    ) : (
                      <span className="pill pill-escalated">🙋 Needs Agent</span>
                    )
                  ) : (
                    <span className="pill pill-bot">🤖 Bot Handling</span>
                  )
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
