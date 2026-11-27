import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { api } from "../api";

export default function TicketDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [ticket, setTicket] = useState(null);
  const [agents, setAgents] = useState([]);
  const [reply, setReply] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const [aiSummary, setAiSummary] = useState("");
  const [aiDraft, setAiDraft] = useState("");
  const [aiBusy, setAiBusy] = useState(""); // "" | "summarize" | "draft" | "categorize"
  const [sendingReply, setSendingReply] = useState(false);
  const [escalating, setEscalating] = useState(false);

  const isAgent = user?.role === "agent" || user?.role === "admin";

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await api.getTicket(id);
      setTicket(data);
      if (isAgent) {
        const agentList = await api.listAgents();
        setAgents(agentList);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function handleFieldUpdate(field, value) {
    try {
      const updated = await api.updateTicket(id, { [field]: value });
      setTicket((t) => ({ ...t, ...updated }));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSendReply(e) {
    e.preventDefault();
    if (!reply.trim()) return;
    setSendingReply(true);
    setError("");
    try {
      await api.addMessage(id, reply);
      setReply("");
      // If this isn't escalated yet, the bot may reply automatically —
      // give it a moment before refreshing so the reply is already saved.
      if (!ticket.escalated && ticket.status !== "resolved") {
        await new Promise((r) => setTimeout(r, 600));
      }
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSendingReply(false);
    }
  }

  async function handleEscalate() {
    setEscalating(true);
    setError("");
    try {
      await api.escalateTicket(id);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setEscalating(false);
    }
  }

  async function handleSummarize() {
    setAiBusy("summarize");
    setError("");
    try {
      const res = await api.aiSummarize(id);
      setAiSummary(res.summary);
    } catch (err) {
      setError(err.message);
    } finally {
      setAiBusy("");
    }
  }

  async function handleDraft() {
    setAiBusy("draft");
    setError("");
    try {
      const res = await api.aiDraftReply(id);
      setAiDraft(res.draft);
    } catch (err) {
      setError(err.message);
    } finally {
      setAiBusy("");
    }
  }

  async function handleRecategorize() {
    setAiBusy("categorize");
    setError("");
    try {
      await api.aiCategorize(id);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setAiBusy("");
    }
  }

  function useDraftAsReply() {
    setReply(aiDraft);
    setAiDraft("");
  }

  if (loading) return <p className="muted">Loading ticket...</p>;
  if (!ticket) return <p className="error-box">Ticket not found.</p>;

  return (
    <div className="ticket-detail">
      <button className="btn btn-ghost btn-sm" onClick={() => navigate(-1)}>
        ← Back
      </button>

      {error && <div className="error-box">{error}</div>}

      <div className="ticket-header-card">
        <div>
          <h1>{ticket.title}</h1>
          <p className="muted">
            Opened by {ticket.creator_name} on{" "}
            {new Date(ticket.created_at).toLocaleDateString()}
          </p>
        </div>
        <div className="ticket-tags">
          <span className={`pill priority-${ticket.priority}`}>{ticket.priority}</span>
          <span className={`pill status-${ticket.status.replace("_", "-")}`}>
            {ticket.status.replace("_", " ")}
          </span>
          <span className="pill-outline">{ticket.category}</span>
          {ticket.escalated ? (
            ticket.assignee_name ? (
              <span className="pill pill-assigned">👤 Assigned: {ticket.assignee_name}</span>
            ) : (
              <span className="pill pill-escalated">🙋 Needs Agent</span>
            )
          ) : (
            <span className="pill pill-bot">🤖 Bot handling ({ticket.bot_attempts} {ticket.bot_attempts === 1 ? "reply" : "replies"})</span>
          )}
        </div>
      </div>

      <div className="ticket-original">{ticket.description}</div>

      {ticket.status !== "resolved" && (
        <div className={`bot-status-banner ${ticket.escalated ? "escalated" : "bot"}`}>
          {ticket.escalated ? (
            <span>🙋 This ticket has been escalated to a human agent{ticket.assignee_name ? ` (${ticket.assignee_name})` : ""}.</span>
          ) : (
            <span>🤖 Our AI assistant is helping with this ticket. It'll escalate to a human automatically if it can't resolve it.</span>
          )}
          {!isAgent && !ticket.escalated && (
            <button className="btn btn-sm btn-ghost" onClick={handleEscalate} disabled={escalating}>
              {escalating ? "Connecting..." : "Talk to a human instead"}
            </button>
          )}
        </div>
      )}
      {ticket.status === "resolved" && (
        <div className="bot-status-banner resolved">
          <span>✅ This ticket is marked resolved.</span>
        </div>
      )}

      {isAgent && (
        <div className="agent-controls card-form">
          <h3>Agent Controls</h3>
          <div className="agent-controls-row">
            <div>
              <label>Status</label>
              <select
                value={ticket.status}
                onChange={(e) => handleFieldUpdate("status", e.target.value)}
              >
                <option value="open">Open</option>
                <option value="in_progress">In Progress</option>
                <option value="resolved">Resolved</option>
              </select>
            </div>
            <div>
              <label>Priority</label>
              <select
                value={ticket.priority}
                onChange={(e) => handleFieldUpdate("priority", e.target.value)}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
            <div>
              <label>Assign to</label>
              <select
                value={ticket.assigned_to || ""}
                onChange={(e) =>
                  handleFieldUpdate("assigned_to", e.target.value ? Number(e.target.value) : null)
                }
              >
                <option value="">Unassigned</option>
                {agents.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="ai-actions">
            <button
              type="button"
              className="btn btn-ai"
              onClick={handleRecategorize}
              disabled={aiBusy !== ""}
            >
              {aiBusy === "categorize" ? "Analyzing..." : "🤖 Re-categorize with AI"}
            </button>
            <button
              type="button"
              className="btn btn-ai"
              onClick={handleSummarize}
              disabled={aiBusy !== ""}
            >
              {aiBusy === "summarize" ? "Summarizing..." : "🤖 Summarize Thread"}
            </button>
            <button
              type="button"
              className="btn btn-ai"
              onClick={handleDraft}
              disabled={aiBusy !== ""}
            >
              {aiBusy === "draft" ? "Drafting..." : "🤖 Draft Reply"}
            </button>
          </div>

          {aiSummary && (
            <div className="ai-box">
              <strong>AI Summary</strong>
              <p>{aiSummary}</p>
            </div>
          )}

          {aiDraft && (
            <div className="ai-box">
              <strong>AI Draft Reply</strong>
              <p>{aiDraft}</p>
              <button type="button" className="btn btn-sm" onClick={useDraftAsReply}>
                Use this as my reply
              </button>
            </div>
          )}
        </div>
      )}

      <div className="thread">
        <h3>Conversation</h3>
        {ticket.messages.length === 0 && <p className="muted">No replies yet.</p>}
        {ticket.messages.map((m) => (
          <div
            key={m.id}
            className={`message ${m.sender_id === user.id ? "message-mine" : ""} ${m.is_ai_generated ? "message-bot" : ""}`}
          >
            <div className="message-sender">
              {m.is_ai_generated ? "🤖 " : ""}{m.sender_name || "Unknown"}
              <span className="muted small"> · {new Date(m.created_at).toLocaleString()}</span>
            </div>
            <div className="message-body">{m.message}</div>
          </div>
        ))}
      </div>

      <form className="reply-form" onSubmit={handleSendReply}>
        <textarea
          value={reply}
          onChange={(e) => setReply(e.target.value)}
          placeholder="Write a reply..."
          rows={4}
        />
        <button className="btn btn-primary" disabled={sendingReply || !reply.trim()}>
          {sendingReply ? "Sending..." : "Send Reply"}
        </button>
      </form>
    </div>
  );
}
