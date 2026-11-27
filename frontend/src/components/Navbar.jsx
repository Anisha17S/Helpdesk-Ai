import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <nav className="navbar">
      <Link to="/" className="brand">
        🎧 AI Helpdesk
      </Link>
      <div className="nav-right">
        <span className="nav-user">
          {user?.name} <span className="badge">{user?.role}</span>
        </span>
        {user?.role === "customer" && (
          <Link to="/tickets/new" className="btn btn-sm">
            + New Ticket
          </Link>
        )}
        <button className="btn btn-sm btn-ghost" onClick={handleLogout}>
          Log out
        </button>
      </div>
    </nav>
  );
}
