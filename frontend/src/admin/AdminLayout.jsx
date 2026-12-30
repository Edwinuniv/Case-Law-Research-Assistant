// The admin menu, on the left of every admin page. Pages are only reachable for admins:
// the server refuses /admin (401/403) and every /api/admin call.
// While an admin page is open, the body gets the dark background of the dashboard (admin.css).
import { useEffect } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import Logo from "../components/Logo.jsx";   // the Verdicta logo for the theme (Edwin, 2026-11-19; was the seal)
import "./admin.css";

const PAGES = [["", "Overview"], ["eval", "Evaluation"], ["questions", "Test questions"],
  ["abstentions", "Abstentions"], ["analytics", "Analytics"], ["settings", "Settings"], ["previews", "Previews"],
  ["corpus", "Corpus & citations"], ["messages", "Messages"], ["users", "Accounts"],
  ["all-questions", "All questions"], ["feedback", "Feedback"], ["announcements", "Announcements"], ["log", "Admin log"]];
// all-questions and log: Joe, SPEC 11, 2026-11-14; previews and feedback: Edwin, 2026-11-20

export default function AdminLayout({ user }) {
  useEffect(() => {
    document.body.classList.add("ad-dark");
    return () => document.body.classList.remove("ad-dark");
  }, []);
  return (
    <div className="ad">
      <nav className="ad-side" aria-label="Administration">
        <div className="ad-brand"><Logo /><div><b>Verdicta</b><small>Administration</small></div></div>
        {PAGES.map(([path, name]) => (
          // end: only the page itself is marked, so a run (/admin/eval/7) or a comparison is not shown as "Evaluation"
          <NavLink key={path} end={path === "" || path === "eval"} to={"/admin/" + path}><i aria-hidden="true" />{name}</NavLink>
        ))}
        {/* straight to the chat as the visitor sees it (Edwin, 2026-11-19); the chat links back for administrators */}
        <Link to="/research" className="ad-to-chat">Open the chat <span aria-hidden="true">→</span></Link>
        <span className="ad-who">{user.email}</span>
      </nav>
      <section><Outlet /></section>
    </div>
  );
}
