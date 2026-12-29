"""Adding one decision from the admin Corpus page, and removing it again (Yasser, SPEC 11, 2026-12-29).

The supervisor asked for a way to add a new document after the bulk load. The decision goes through the SAME steps as
the bulk corpus, for this decision only: text cleaned, cut into passages with the current chunk size, each passage
embedded with bge-small after its header and stored in pgvector, its citation put where the lookup and the verifier
read citations. The caller (app/api_admin.py) then reloads the search index in a background job."""
import datetime
import io
import re
from psycopg.types.json import Jsonb
from app import db, embeddings
from app.chunking import OPINION_TYPES, chunk_opinion, clean
from app.citations import parse
from app.indexing import vector_literal

FIRST_ID = 900_000_000                  # added decisions and opinions: never clash with CourtListener's ids
MIN_WORDS = 50                          # a shorter "opinion" is a mistake (a title, a sentence)
MAX_FILE = 20 * 1024 * 1024             # 20 MB: a long opinion as PDF is about 1 MB
# what the form offers -> CourtListener's opinion type, so the label is made the same way as for the bulk corpus
TYPES = {"majority": "020lead", "plurality": "025plurality", "unanimous": "015unamimous",
         "concurring": "030concurrence", "concurring in part": "035concurrenceinpart",
         "dissenting": "040dissent", "opinion": "010combined"}


class AddError(Exception):
    """A refusal with its HTTP status (400 bad input, 404 unknown, 409 already there) and the reason, in words."""
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def label_of(kind, author):
    """Same labels as the bulk corpus (ingest.opinion_label): 'Dissenting opinion (Sotomayor)'."""
    label = OPINION_TYPES[TYPES[kind]]
    return f"{label} ({author})" if author else label


def checked(data):
    """(2) Every refusal for bad input, before anything is written. Returns the cleaned values."""
    name = (data.get("case_name") or "").strip()
    licence = (data.get("licence") or "").strip()
    if not name:
        raise AddError(400, "The case name is missing.")
    if not licence:
        raise AddError(400, "The licence is missing (no licence, no row: SR11).")
    try:
        filed = datetime.date.fromisoformat((data.get("date_filed") or "").strip())
    except ValueError:
        raise AddError(400, "The date filed must be a date like 2025-06-27.") from None
    if filed > datetime.date.today():
        raise AddError(400, "The date filed is in the future.")
    citation = None
    if (data.get("citation") or "").strip():
        p = parse(data["citation"])
        if not p:
            raise AddError(400, f"The citation \"{data['citation'].strip()}\" cannot be read (e.g. 602 U.S. 1).")
        citation = p                                               # (volume, reporter, page)
    opinions = data.get("opinions") or []
    if not opinions:
        raise AddError(400, "Add at least one opinion with its text.")
    ops = []
    for n, op in enumerate(opinions, start=1):
        kind = (op.get("type") or "").strip().lower()
        if kind not in TYPES:
            raise AddError(400, f"Opinion {n}: unknown type \"{kind}\".")
        text = clean(op.get("text") or "")
        if len(text.split()) < MIN_WORDS:
            raise AddError(400, f"Opinion {n} has fewer than {MIN_WORDS} words.")
        ops.append({"label": label_of(kind, (op.get("author") or "").strip()), "type": TYPES[kind],
                    "author": (op.get("author") or "").strip() or None, "text": text})
    return {"case_name": name, "date_filed": filed, "citation": citation, "licence": licence, "opinions": ops,
            "docket_number": (data.get("docket_number") or "").strip() or None,
            "source_url": (data.get("source_url") or "").strip() or None}


def next_id(con, table, column):
    return max(FIRST_ID - 1, con.execute(f"SELECT coalesce(max({column}), 0) AS m FROM {table}").fetchone()["m"]) + 1


def update_meta(con, chunks, opinions, words):
    """The counts of the index follow the change; a new built_at gives BM25 a new key, so it is rebuilt."""
    meta = (db.get_settings().get("index_meta") or {}).copy()
    if not meta:
        meta = {"max_words": db.get_settings().get("chunk_max_words", 350), "chunks": 0, "opinions": 0, "words": 0}
    meta.update(chunks=meta.get("chunks", 0) + chunks, opinions=meta.get("opinions", 0) + opinions,
                words=meta.get("words", 0) + words,
                built_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds"))
    con.execute("INSERT INTO settings (key, value) VALUES ('index_meta', %s) ON CONFLICT (key) DO UPDATE "
                "SET value = EXCLUDED.value", (Jsonb(meta),))


def add_decision(data):
    """(3)(4) Checks, passages and vectors first; then everything is written in ONE transaction (all or nothing)."""
    d = checked(data)
    max_words = db.get_settings().get("chunk_max_words", 350)
    with db.connect() as con:                                      # (2) 409: already one of our decisions
        if d["citation"]:
            vol, rep, page = d["citation"]
            ours = con.execute("""SELECT d.case_name FROM citations c JOIN cluster_alias a ON a.cluster_id = c.cluster_id
                                  JOIN decisions d ON d.decision_id = a.decision_id
                                  WHERE c.volume = %s AND c.reporter = %s AND c.page = %s LIMIT 1""",
                               (vol, rep, page)).fetchone()
            if ours:
                raise AddError(409, f"{vol} {rep} {page} is already one of our decisions: {ours['case_name']}.")
        same = con.execute("SELECT case_name FROM decisions WHERE lower(case_name) = lower(%s) AND date_filed = %s",
                           (d["case_name"], d["date_filed"])).fetchone()
        if same:
            raise AddError(409, f"{same['case_name']} ({d['date_filed']}) is already one of our decisions.")

    # passages and their vectors, computed before any write: a failing model leaves the database untouched
    rows = []
    for k, op in enumerate(d["opinions"]):
        for n, ch in enumerate(chunk_opinion(op["text"], max_words)):
            header = f"{d['case_name']} ({d['date_filed'].year}) - {op['label']} - {ch['section']}"
            rows.append({"op": k, "ord": n, **ch, "embed_text": header + "\n" + ch["text"]})
    vectors = embeddings.embed_passages([r["embed_text"] for r in rows])

    with db.connect() as con:                                      # one transaction
        decision_id = next_id(con, "decisions", "decision_id")
        first_op = next_id(con, "opinions", "opinion_id")
        clusters = [decision_id]
        cite_text = []
        if d["citation"]:
            vol, rep, page = d["citation"]
            cite_text = [f"{vol} {rep} {page}"]
            known = [r["cluster_id"] for r in con.execute(
                "SELECT DISTINCT cluster_id FROM citations WHERE volume = %s AND reporter = %s AND page = %s",
                (vol, rep, page))]
            clusters += known                     # CourtListener's cluster now points to the new decision
        con.execute("""INSERT INTO decisions (decision_id, all_cluster_ids, docket_number, case_name, date_filed,
                       citations, source_url, licence) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (decision_id, clusters, d["docket_number"], d["case_name"], d["date_filed"], cite_text,
                     d["source_url"], d["licence"]))
        for c in clusters:
            con.execute("INSERT INTO cluster_alias VALUES (%s, %s)", (c, decision_id))
        if d["citation"] and len(clusters) == 1:                  # a citation the table did not know yet
            con.execute("INSERT INTO citations VALUES (%s, %s, %s, %s)", (*d["citation"], decision_id))
        opinion_ids = []
        for k, op in enumerate(d["opinions"]):
            opinion_id = first_op + k
            opinion_ids.append(opinion_id)
            con.execute("""INSERT INTO opinions (opinion_id, decision_id, cluster_id, type, label, author, text,
                           text_field, sha256, licence) VALUES (%s,%s,%s,%s,%s,%s,%s,'admin',
                           encode(sha256(convert_to(%s, 'UTF8')), 'hex'),%s)""",
                        (opinion_id, decision_id, decision_id, op["type"], op["label"], op["author"], op["text"],
                         op["text"], d["licence"]))
        for r, v in zip(rows, vectors):
            con.execute("""INSERT INTO chunks (chunk_id, opinion_id, decision_id, ord, section, is_syllabus,
                           start_char, end_char, text, embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)""",
                        (f"{opinion_ids[r['op']]}-{r['ord']}", opinion_ids[r["op"]], decision_id, r["ord"],
                         r["section"], r["is_syllabus"], r["start"], r["end"], r["text"], vector_literal(v)))
        update_meta(con, len(rows), len(opinion_ids), sum(len(r["text"].split()) for r in rows))
    report = {"decision_id": decision_id, "case_name": d["case_name"], "date_filed": str(d["date_filed"]),
              "citation": cite_text[0] if cite_text else None, "opinions": len(opinion_ids), "chunks": len(rows),
              "outside_scope": not 2000 <= d["date_filed"].year <= 2024}
    db.save_report("added", report)
    return {**report, "opinion_ids": opinion_ids}


def remove_decision(decision_id):
    """(6) Only an added decision (id from 900,000,000 up) is removed, with everything it brought."""
    with db.connect() as con:
        d = con.execute("SELECT case_name FROM decisions WHERE decision_id = %s", (decision_id,)).fetchone()
        if not d:
            raise AddError(404, "No such decision.")
        if decision_id < FIRST_ID:
            raise AddError(400, "Only a decision added from this page can be removed; the bulk corpus is not "
                                "edited one decision at a time.")
        counts = con.execute("""SELECT count(*) AS chunks, coalesce(sum(array_length(regexp_split_to_array(trim(text),
                                '\\s+'), 1)), 0) AS words FROM chunks WHERE decision_id = %s""", (decision_id,)).fetchone()
        n_ops = con.execute("SELECT count(*) AS n FROM opinions WHERE decision_id = %s", (decision_id,)).fetchone()["n"]
        con.execute("DELETE FROM chunks WHERE decision_id = %s", (decision_id,))
        con.execute("DELETE FROM citations WHERE cluster_id = %s", (decision_id,))   # our own row only
        con.execute("DELETE FROM decisions WHERE decision_id = %s", (decision_id,))  # opinions and links cascade
        update_meta(con, -counts["chunks"], -n_ops, -int(counts["words"]))
    report = {"decision_id": decision_id, "case_name": d["case_name"], "chunks": counts["chunks"], "opinions": n_ops}
    db.save_report("removed", report)
    return report


def read_file(filename, data):
    """(1) A .txt or .pdf file -> its text, only to be shown in the box (nothing is written)."""
    if len(data) > MAX_FILE:
        raise AddError(400, "The file is larger than 20 MB.")
    ext = (filename or "").lower().rsplit(".", 1)[-1]
    if ext == "txt":
        text = data.decode("utf-8", errors="replace")
    elif ext == "pdf":
        from pypdf import PdfReader
        try:
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        except Exception:
            raise AddError(400, "This PDF cannot be read.") from None
    else:
        raise AddError(400, "Only .txt and .pdf files can be read.")
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    if not text:
        raise AddError(400, "No text was found in the file (a scanned PDF has only images).")
    return text
