"""Adding a decision from the admin Corpus page (SPEC 11, 2026-12-29), tests written from the rule before the code.
The embedding model is replaced by a fake one (fixed vectors), everything else is the real code on the TEST database."""
import io
import numpy as np
import pytest
from fastapi.testclient import TestClient

PW = "a-long-password"
WORDS = " ".join(f"word{i}" for i in range(60))          # an opinion long enough (50 words at least)


def opinion(kind="majority", author="Roberts", text=None):
    return {"type": kind, "author": author, "text": text or f"The Court holds that zebrafence applies. {WORDS}"}


def decision(**changes):
    d = {"case_name": "Zebra v. Fence", "date_filed": "2025-06-27", "citation": "605 U.S. 1",
         "docket_number": "24-100", "source_url": "https://www.supremecourt.gov/opinions/24pdf/24-100.pdf",
         "licence": "Public domain (opinion of the U.S. Supreme Court)", "opinions": [opinion()]}
    d.update(changes)
    return d


@pytest.fixture
def fake_embed(monkeypatch):
    """bge-small replaced: one fixed unit vector per text; the texts sent are kept to check the headers."""
    from app import embeddings
    sent = []

    def embed(texts):
        sent.extend(texts)
        v = np.zeros((len(texts), 384), dtype=np.float32)
        v[:, 0] = 1.0
        return v
    monkeypatch.setattr(embeddings, "embed_passages", embed)
    monkeypatch.setattr(embeddings, "embed_query", lambda text: np.eye(384, dtype=np.float32)[0])   # Searcher's warm-up
    return sent


@pytest.fixture
def corpus(clean_db, fake_embed, monkeypatch, tmp_path):
    """One bulk decision (id 5) with its citation, like the loaded corpus."""
    from app import config
    monkeypatch.setattr(config, "WORK", tmp_path)                 # BM25 cache files go to a temporary folder
    with clean_db.connect() as con:
        con.execute("INSERT INTO decisions (decision_id, all_cluster_ids, case_name, date_filed, citations, licence) "
                    "VALUES (5, '{5}', 'Old v. Case', '2010-01-01', '{\"550 U.S. 1\"}', 'Public Domain Mark 1.0')")
        con.execute("INSERT INTO cluster_alias VALUES (5, 5)")
        con.execute("INSERT INTO opinions (opinion_id, decision_id, label, text, licence) "
                    "VALUES (50, 5, 'Majority opinion', 'old text', 'Public Domain Mark 1.0')")
        con.execute("INSERT INTO chunks (chunk_id, opinion_id, decision_id, ord, section, is_syllabus, start_char, "
                    "end_char, text, embedding) VALUES ('50-0', 50, 5, 0, 'Opening', false, 0, 8, 'old text about "
                    "taxes', %s::vector)", ["[" + ",".join(["1"] + ["0"] * 383) + "]"])
        con.execute("INSERT INTO citations VALUES ('550', 'U.S.', '1', 5)")
    clean_db.set_setting("index_meta", {"built_at": "2026-11-19T00:00:00+00:00", "max_words": 350,
                                        "opinions": 1, "chunks": 1, "words": 4})
    return clean_db


def count(db, table, where="true", args=()):
    with db.connect() as con:
        return con.execute(f"SELECT count(*) AS n FROM {table} WHERE {where}", args).fetchone()["n"]


# ---------------- (3)(4) what an addition writes ----------------
def test_an_added_decision_gets_ids_from_900_million_and_its_passages_get_vectors(corpus, fake_embed):
    from app import corpus_add
    from app.chunking import chunk_opinion, clean
    out = corpus_add.add_decision(decision())
    assert out["decision_id"] >= 900_000_000
    with corpus.connect() as con:
        d = con.execute("SELECT * FROM decisions WHERE decision_id = %s", (out["decision_id"],)).fetchone()
        ops = con.execute("SELECT * FROM opinions WHERE decision_id = %s", (out["decision_id"],)).fetchall()
        chunks = con.execute("SELECT * FROM chunks WHERE decision_id = %s AND embedding IS NOT NULL",
                             (out["decision_id"],)).fetchall()
    assert d["case_name"] == "Zebra v. Fence" and str(d["date_filed"]) == "2025-06-27"
    assert d["licence"].startswith("Public domain") and d["docket_number"] == "24-100"
    assert [o["opinion_id"] >= 900_000_000 for o in ops] == [True]
    assert ops[0]["label"] == "Majority opinion (Roberts)"
    assert len(chunks) == len(chunk_opinion(clean(opinion()["text"]), 350)) == out["chunks"]
    # the passage is embedded after its header, like the re-index (case, year, opinion, section)
    assert fake_embed[0].startswith("Zebra v. Fence (2025) - Majority opinion (Roberts) - ")


def test_the_citation_is_found_in_our_corpus_after_adding(corpus):
    from app import corpus_add
    from app.citations import CitationIndex
    out = corpus_add.add_decision(decision())
    lookup = CitationIndex().lookup("605 U. S. 1")
    assert lookup["status"] == "IN OUR CORPUS" and lookup["decision_id"] == out["decision_id"]
    with corpus.connect() as con:
        assert con.execute("SELECT citations FROM decisions WHERE decision_id = %s",
                           (out["decision_id"],)).fetchone()["citations"] == ["605 U.S. 1"]


def test_a_citation_courtlistener_already_knows_links_its_cluster_instead_of_a_new_row(corpus):
    from app import corpus_add
    from app.citations import CitationIndex
    with corpus.connect() as con:
        con.execute("INSERT INTO citations VALUES ('605', 'U.S.', '1', 777)")     # outside our corpus until now
    assert CitationIndex().lookup("605 U.S. 1")["status"] == "EXISTS OUTSIDE OUR CORPUS"
    out = corpus_add.add_decision(decision())
    assert count(corpus, "citations", "volume = '605'") == 1                       # no second row
    assert CitationIndex().lookup("605 U.S. 1")["decision_id"] == out["decision_id"]


def test_a_decision_without_a_citation_can_be_added(corpus):
    from app import corpus_add
    out = corpus_add.add_decision(decision(citation=""))
    assert count(corpus, "citations") == 1                                         # only the bulk one
    with corpus.connect() as con:
        assert con.execute("SELECT citations FROM decisions WHERE decision_id = %s",
                           (out["decision_id"],)).fetchone()["citations"] == []


def test_several_opinions_each_keep_their_type_and_author(corpus):
    from app import corpus_add
    out = corpus_add.add_decision(decision(opinions=[opinion(), opinion("dissenting", "Sotomayor"),
                                                     opinion("concurring", "")]))
    with corpus.connect() as con:
        labels = [r["label"] for r in con.execute("SELECT label FROM opinions WHERE decision_id = %s ORDER BY "
                                                  "opinion_id", (out["decision_id"],))]
    assert labels == ["Majority opinion (Roberts)", "Dissenting opinion (Sotomayor)", "Concurring opinion"]


def test_the_counts_of_the_index_follow_the_addition(corpus):
    from app import corpus_add
    out = corpus_add.add_decision(decision())
    meta = corpus.get_settings()["index_meta"]
    assert meta["chunks"] == 1 + out["chunks"] and meta["opinions"] == 2
    assert meta["built_at"] != "2026-11-19T00:00:00+00:00"            # a new key, so BM25 is rebuilt


def test_the_keyword_search_finds_the_new_passage_after_the_reload(corpus):
    from app import corpus_add
    from app.search import Searcher
    out = corpus_add.add_decision(decision())
    found = Searcher().keyword("zebrafence", 5)
    assert found and found[0][0].startswith(f"{out['opinion_ids'][0]}-")


def test_outside_2000_2024_is_accepted_and_marked(corpus):
    from app import corpus_add
    assert corpus_add.add_decision(decision())["outside_scope"] is True              # 2025
    assert corpus_add.add_decision(decision(case_name="Other v. One", citation="",
                                            date_filed="2020-03-02"))["outside_scope"] is False


def test_each_addition_is_saved_in_the_ingestion_reports(corpus):
    from app import corpus_add
    corpus_add.add_decision(decision())
    assert count(corpus, "ingestion_reports", "kind = 'added'") == 1


# ---------------- (2) refusals: nothing is written ----------------
@pytest.mark.parametrize("changes", [
    {"case_name": "  "}, {"date_filed": ""}, {"date_filed": "27/06/2025"}, {"date_filed": "2999-01-01"},
    {"licence": ""}, {"opinions": []}, {"opinions": [opinion(text="Too short to be an opinion.")]},
    {"opinions": [opinion(kind="poem")]}, {"citation": "not a citation"},
])
def test_bad_input_is_refused_with_400_and_nothing_is_written(corpus, changes):
    from app import corpus_add
    with pytest.raises(corpus_add.AddError) as e:
        corpus_add.add_decision(decision(**changes))
    assert e.value.status == 400 and e.value.message
    assert count(corpus, "decisions") == 1 and count(corpus, "chunks") == 1


def test_a_citation_of_one_of_our_decisions_is_refused_with_409(corpus):
    from app import corpus_add
    with pytest.raises(corpus_add.AddError) as e:
        corpus_add.add_decision(decision(citation="550 U.S. 1"))
    assert e.value.status == 409 and "Old v. Case" in e.value.message


def test_the_same_name_on_the_same_date_is_refused_with_409(corpus):
    from app import corpus_add
    with pytest.raises(corpus_add.AddError) as e:
        corpus_add.add_decision(decision(case_name="old v. case", date_filed="2010-01-01", citation=""))
    assert e.value.status == 409


def test_all_or_nothing_when_the_embedding_fails(corpus, monkeypatch):
    from app import corpus_add, embeddings

    def broken(texts):
        raise RuntimeError("model down")
    monkeypatch.setattr(embeddings, "embed_passages", broken)
    with pytest.raises(RuntimeError):
        corpus_add.add_decision(decision())
    assert count(corpus, "decisions") == 1 and count(corpus, "opinions") == 1 and count(corpus, "citations") == 1


# ---------------- (6) removal ----------------
def test_removing_an_added_decision_removes_everything_it_brought(corpus):
    from app import corpus_add
    from app.citations import CitationIndex
    out = corpus_add.add_decision(decision())
    corpus_add.remove_decision(out["decision_id"])
    for table, col in [("decisions", "decision_id"), ("opinions", "decision_id"), ("chunks", "decision_id"),
                       ("cluster_alias", "decision_id"), ("citations", "cluster_id")]:
        assert count(corpus, table, f"{col} = %s", (out["decision_id"],)) == 0, table
    assert CitationIndex().lookup("605 U.S. 1")["status"] == "NOT FOUND"
    assert corpus.get_settings()["index_meta"]["chunks"] == 1
    assert count(corpus, "ingestion_reports", "kind = 'removed'") == 1


def test_removing_gives_courtlisteners_cluster_back(corpus):
    from app import corpus_add
    from app.citations import CitationIndex
    with corpus.connect() as con:
        con.execute("INSERT INTO citations VALUES ('605', 'U.S.', '1', 777)")
    corpus_add.remove_decision(corpus_add.add_decision(decision())["decision_id"])
    assert CitationIndex().lookup("605 U.S. 1")["status"] == "EXISTS OUTSIDE OUR CORPUS"   # its row is kept


def test_only_added_decisions_can_be_removed(corpus):
    from app import corpus_add
    with pytest.raises(corpus_add.AddError) as e:
        corpus_add.remove_decision(5)                                    # the bulk corpus
    assert e.value.status == 400 and count(corpus, "decisions") == 1
    with pytest.raises(corpus_add.AddError) as e:
        corpus_add.remove_decision(900_000_999)
    assert e.value.status == 404


# ---------------- (1) reading a file into the box ----------------
def test_a_text_file_is_read():
    from app import corpus_add
    assert corpus_add.read_file("opinion.txt", "The Court holds.\n".encode()) == "The Court holds."


def test_a_pdf_file_is_read():
    from reportlab.pdfgen import canvas
    from app import corpus_add
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    pdf.drawString(72, 720, "The Court holds that the statute applies.")
    pdf.save()
    assert "The Court holds that the statute applies." in corpus_add.read_file("opinion.pdf", buf.getvalue())


def test_other_files_are_refused():
    from app import corpus_add
    with pytest.raises(corpus_add.AddError) as e:
        corpus_add.read_file("opinion.docx", b"PK...")
    assert e.value.status == 400


# ---------------- the admin routes ----------------
@pytest.fixture
def c(corpus, monkeypatch, tmp_path):
    from app import api, main
    (tmp_path / "index.html").write_text("<div id=root></div>")
    monkeypatch.setattr(main, "FRONTEND", tmp_path)
    reloads = []
    monkeypatch.setattr(main, "load_index", lambda: reloads.append(1))
    api.FAILED_BY_IP.clear()
    with TestClient(main.app) as client:
        reloads.clear()                                   # the start-up load is not the one we test
        client.reloads = reloads
        yield client


def csrf(c):
    return {"X-CSRF-Token": c.get("/api/me").json()["csrf"]}


def as_admin(c, db):
    db.create_user("boss@example.com", PW)
    assert c.post("/api/login", json={"email": "boss@example.com", "password": PW}, headers=csrf(c)).status_code == 200
    return csrf(c)


def test_visitors_cannot_add_remove_or_read_files(c, corpus):
    h = csrf(c)
    assert c.post("/api/admin/corpus/add", json=decision(), headers=h).status_code == 401
    assert c.post("/api/admin/corpus/5/remove", headers=h).status_code == 401
    assert c.post("/api/admin/corpus/read-file", files={"file": ("a.txt", b"x")}, headers=h).status_code == 401
    assert count(corpus, "decisions") == 1


def test_an_admin_adds_a_decision_and_the_index_is_reloaded_in_a_job(c, corpus):
    import time
    h = as_admin(c, corpus)
    r = c.post("/api/admin/corpus/add", json=decision(), headers=h)
    assert r.status_code == 200 and r.json()["decision_id"] >= 900_000_000 and r.json()["job"]
    for _ in range(50):
        if c.reloads:
            break
        time.sleep(0.05)
    assert c.reloads == [1]
    added = [x for x in c.get("/api/admin/corpus").json()["decisions"] if x["decision_id"] >= 900_000_000]
    assert added and added[0]["added"] is True and added[0]["outside_scope"] is True


def test_the_routes_give_the_reason_of_a_refusal(c, corpus):
    h = as_admin(c, corpus)
    r = c.post("/api/admin/corpus/add", json=decision(citation="550 U.S. 1"), headers=h)
    assert r.status_code == 409 and "Old v. Case" in r.json()["detail"]
    assert c.post("/api/admin/corpus/5/remove", headers=h).status_code == 400
    r = c.post("/api/admin/corpus/read-file", files={"file": ("a.txt", b"The Court holds.")}, headers=h)
    assert r.status_code == 200 and r.json()["text"] == "The Court holds."
