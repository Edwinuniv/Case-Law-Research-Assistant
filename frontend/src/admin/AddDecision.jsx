// "Add a decision" on the Corpus page (Yasser, SPEC 11, 2026-12-29: the supervisor's request).
// The admin fills in the decision and its opinions (pasted, or read from a .txt/.pdf file and shown here to be
// checked), then the server cuts the text into passages, embeds them (bge-small) into pgvector and reloads the search.
import { useState } from "react";
import { api, upload } from "../api.js";

const LICENCE = "Public domain (opinion of the U.S. Supreme Court)";
const EMPTY_OPINION = { type: "majority", author: "", text: "" };
const EMPTY = { case_name: "", date_filed: "", citation: "", docket_number: "", source_url: "", licence: LICENCE,
                opinions: [EMPTY_OPINION] };
const words = (t) => (t.trim() ? t.trim().split(/\s+/).length : 0);

export default function AddDecision({ types, onAdded }) {
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState(null);                // { ok: bool, text }
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const setOp = (i, k, v) => setForm({ ...form, opinions: form.opinions.map((o, j) => (j === i ? { ...o, [k]: v } : o)) });

  async function readFile(i, file) {
    if (!file) return;
    setBusy(`Reading ${file.name}…`); setMsg(null);
    try { setOp(i, "text", (await upload("/admin/corpus/read-file", file)).text); }
    catch (err) { setMsg({ ok: false, text: err.message }); }
    setBusy("");
  }

  async function add(e) {
    e.preventDefault();
    setBusy("Cutting into passages and computing the vectors…"); setMsg(null);
    try {
      const r = await api("/admin/corpus/add", form);
      setMsg({ ok: true, text: `${r.case_name} added: ${r.opinions} opinion(s), ${r.chunks} passages stored with their ` +
        `vectors. The search index is reloading (job ${r.job}, about 20 s).` +
        (r.outside_scope ? " Outside 2000–2024: not part of the evaluated corpus." : "") });
      setForm(EMPTY);
      onAdded();
    } catch (err) { setMsg({ ok: false, text: err.message }); }
    setBusy("");
  }

  return (
    <form className="ad-card" onSubmit={add}>
      <h3>Add a decision</h3>
      <p className="muted">Cut into passages, embedded with bge-small and stored in pgvector, like the bulk corpus.
        The evaluation numbers stay those of the bulk corpus (2,415 decisions, 2000–2024).</p>
      <div className="ad-form">
        <label className="ad-field" style={{ flex: "2 1 260px" }}>Case name<input required value={form.case_name}
          onChange={set("case_name")} placeholder="Trump v. United States" /></label>
        <label className="ad-field">Date filed<input type="date" required value={form.date_filed} onChange={set("date_filed")} /></label>
        <label className="ad-field">Citation (optional)<input value={form.citation} onChange={set("citation")} placeholder="603 U.S. 593" /></label>
        <label className="ad-field">Docket number (optional)<input value={form.docket_number} onChange={set("docket_number")} placeholder="23-939" /></label>
        <label className="ad-field" style={{ flex: "2 1 260px" }}>Source link (optional)<input type="url" value={form.source_url}
          onChange={set("source_url")} placeholder="https://www.supremecourt.gov/opinions/..." /></label>
        <label className="ad-field" style={{ flex: "2 1 260px" }}>Licence<input required value={form.licence} onChange={set("licence")} /></label>
      </div>
      {form.opinions.map((o, i) => (
        <fieldset key={i} className="ad-opinion">
          <legend>Opinion {i + 1}</legend>
          <div className="ad-form">
            <label className="ad-field">Type<select value={o.type} onChange={(e) => setOp(i, "type", e.target.value)}>
              {types.map((t) => <option key={t} value={t}>{t[0].toUpperCase() + t.slice(1)}</option>)}</select></label>
            <label className="ad-field">Author (optional)<input value={o.author} onChange={(e) => setOp(i, "author", e.target.value)}
              placeholder="Roberts" /></label>
            <label className="ad-field">Read a .txt or .pdf file<input type="file" accept=".txt,.pdf"
              onChange={(e) => readFile(i, e.target.files[0])} /></label>
            {form.opinions.length > 1 && <button type="button" className="light"
              onClick={() => setForm({ ...form, opinions: form.opinions.filter((_, j) => j !== i) })}>Remove this opinion</button>}
          </div>
          <label className="ad-field" style={{ display: "block" }}>Text ({words(o.text).toLocaleString("en-US")} words; check it before adding)
            <textarea rows={8} required value={o.text} onChange={(e) => setOp(i, "text", e.target.value)}
              placeholder="Paste the opinion, or read it from a file above." style={{ width: "100%" }} /></label>
        </fieldset>
      ))}
      <div className="ad-form">
        <button type="button" className="light" onClick={() => setForm({ ...form, opinions: [...form.opinions, EMPTY_OPINION] })}>
          + Another opinion</button>
        <button disabled={!!busy}>Add the decision</button>
      </div>
      {busy && <p className="muted" role="status">{busy}</p>}
      {msg && <p className={msg.ok ? "ad-ok" : "error"} role={msg.ok ? "status" : "alert"}>{msg.text}</p>}
    </form>
  );
}
