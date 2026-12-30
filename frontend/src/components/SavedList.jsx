// Saved answers (Edwin, SPEC 11, 2026-11-20, from CedarPay's saved beneficiaries): an account's saved answers, newest
// saved first; each opens as it was shown (GET /api/answers/{id}: no model call), with its citations and passages.
// Shown inside the research page since 2026-12-30 (SPEC 11): onBack returns to the chat, onRemoved tells the chat
// which answer is no longer saved (its "☆ Save" button under the answer changes back).
import { useEffect, useState } from "react";
import { api } from "../api.js";
import Answer from "./Answer.jsx";
import "./saved.css";

const STATUS = { ANSWERED: "Verified answer", LOW_CONFIDENCE: "Low confidence", NOT_SUPPORTED: "Not supported" };

export default function SavedList({ onBack, onOpenPassage, onRemoved }) {
  const [list, setList] = useState(null);
  const [opened, setOpened] = useState({});            // query_id -> the answer, once opened
  const [shown, setShown] = useState(null);            // which one is open
  const [error, setError] = useState("");
  useEffect(() => { api("/bookmarks").then(setList, (e) => setError(e.message)); }, []);

  async function toggle(id) {
    if (shown === id) { setShown(null); return; }
    if (!opened[id]) {
      try { setOpened({ ...opened, [id]: await api(`/answers/${id}`) }); } catch (e) { setError(e.message); return; }
    }
    setShown(id);
  }
  async function unsave(id) {
    try { await api("/bookmarks", { query_id: id, saved: false }); } catch (e) { setError(e.message); return; }
    setList(list.filter((b) => b.query_id !== id));
    if (shown === id) setShown(null);
    onRemoved?.(id);
  }

  return (
    <div className="sv">
      <button type="button" className="sv-back" onClick={onBack}><span aria-hidden="true">←</span> Back to the chat</button>
      <h1 className="sv-title">Saved <em>answers</em></h1>
      {error && <p className="sv-err" role="alert">{error}</p>}
      {!list && !error && <p className="sv-note">Loading…</p>}
      {list && list.length === 0 && <p className="sv-note">Nothing saved yet. Under an answer, <b>☆ Save</b> keeps it
        here. <button type="button" className="sv-link" onClick={onBack}>Ask a question</button></p>}
      {list && list.map((b) => (
        <div key={b.query_id} className="sv-item">
          <div className="sv-head">
            <button className="sv-open" onClick={() => toggle(b.query_id)} aria-expanded={shown === b.query_id}>
              <span className="sv-q">{b.question}</span>
              <span className="sv-meta">{STATUS[b.status] || b.status} · asked {b.asked_at.slice(0, 10)} · saved {b.saved_at.slice(0, 10)}</span>
            </button>
            <button className="sv-remove" onClick={() => unsave(b.query_id)} aria-label="Remove from saved answers">★ Saved</button>
          </div>
          {shown === b.query_id && opened[b.query_id] &&
            <Answer a={opened[b.query_id]} onOpen={onOpenPassage} />}
        </div>
      ))}
    </div>
  );
}
