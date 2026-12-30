# SPEC — Verdicta, case-law research assistant (ESIB P4)

Team: Yasser Hajj Youssef, Edwin Mouawad, Joe Bou Karam
Supervisor: Georges Salloum
Repository: https://github.com/Edwinuniv/Case-Law-Research-Assistant
Full requirements: docs/Requirements_Document_P4.docx (Delivery 1, due 24/10/2026).
Requirement IDs (FR, SR, NFR) below refer to that document.

## 1. Goal

A website that answers legal research questions using U.S. Supreme Court opinions only,
links every sentence to the exact passage behind it, never shows an unverified citation,
and says "Not supported by the retrieved opinions" when the opinions do not answer (O1-O4).

## 2. Corpus (FR29, appendix A; scope fixed at the week 1 gate)

- Court: Supreme Court of the United States (CourtListener id: scotus).
- Dates: opinions filed 2000-01-01 to 2024-12-31.
- Source: CourtListener bulk data, release 2024-12-31 (C2, C4): courts, dockets,
  opinion-clusters, opinions, citations, citation-map. No API, no token.
- The 44.8 GB opinions file is streamed (or downloaded with resume), filtered, and not kept (NFR12).
- Bulk file sizes (measured 2026-10-22 with curl -I): courts 80,671 B; dockets 4,447,391,506 B;
  opinion-clusters 2,326,606,563 B; opinions 44,759,737,019 B; citations 128,900,819 B;
  citation-map 217,012,151 B (about 52 GB in total).
- Download: our connection measured about 0.7 MB/s (also with 8 parallel connections, aria2),
  so the files are downloaded once with resume (aria2c -c), about 21 hours in total, then filtered;
  the opinions file is deleted after filtering (NFR12).
- Counts (week 1 gate, measured 2026-10-23): dockets 67,888,394 read -> 499,717 scotus;
  clusters 9,833,660 read -> 188,045 scotus 2000-2024 -> 2,935 kept (rule below) = 2,477 decisions
  (1,581 in SCDB; 309 merged from copies; 82-126 per year); opinions 10,541,500 read -> 190,739 of
  scotus clusters (0 unreadable) -> 5,598 of kept decisions; citation table rows 17,859,437;
  citation-map 30,949,033 rows read -> 58,958 citations made by our opinions;
  loaded (step 1.8, 2026-10-23): 2,477 decisions (0 without text), 4,765 opinions (795 copies of an
  opinion skipped, 38 without text), 17,859,437 citations, 58,958 citation-map rows; chunks [ ] (week 2).
- Real decisions only (step 1.4b): CourtListener stores many one-line orders ("certiorari denied")
  as clusters (up to 22,544 in one year, while the Court decides about 70-90 cases a year).
  Rule, the same for every year: a decision (its clusters with the same docket and date) is kept if
  it has a Supreme Court Database id (scdb_id), or if its longest opinion has >= 300 words.
  Why 300: CourtListener links SCDB only for 2000-2019 (1,581 decisions). On those years, >= 300 words
  keeps 98% of the SCDB decisions; lowering it to 100 adds about 600 one-paragraph orders. The long
  texts outside SCDB are real opinions we want: copies of SCDB cases under another docket
  (e.g. Nevada v. Hibbs, 2003), dissents from a denial (e.g. Woodward v. Alabama, 2013) and
  in-chambers opinions (e.g. Philip Morris v. Scott, 2010).
- Copies merged (step 1.4c): one decision is sometimes stored as several clusters under different
  dockets or names (e.g. Miller v. Alabama, 2012: 3 clusters; "EPA" / "E.P.A. v. EME Homer", 2014).
  Clusters with the same date and the same docket, or the same case name (letters and digits), or the
  same official citation (U.S., S. Ct., L. Ed. 2d) form one decision (field decision_group).
  Copies with different dates (step 1.8, 2026-10-29): CourtListener also stores some decisions twice a
  few days or weeks apart (slip opinion and later version; e.g. Bruen 2022: 6480696 and 7686272, about
  60 same-name pairs, mostly 2020-2022). After loading, decisions with the same case name, dates at
  most 60 days apart and opinion texts at least 80% identical (5-word sequences) are merged into the
  copy with the most text; the others' ids become aliases. Same-name decisions with different texts
  stay apart (Bush v. Gore: stay of Dec 9 and decision of Dec 12, 2000; two Williams v. Taylor cases
  of 2000-04-18). Measured on 2026-11-05: 54 copies removed.
  Combined texts (2026-10-31): CourtListener also stores some decisions both as one combined text
  (majority + concurrences + dissents) and as separate opinions (366 of 2,421 decisions, e.g. Heller,
  Citizens United), so every passage appeared twice (measured on 2026-11-05: 1,859 opinion copies
  skipped at loading, 3,647 opinions and 18.9 million words kept, against 27.5 million before). An
  opinion whose text is at least 80% contained
  in another of the same decision is dropped: the separate opinions are kept if together they cover
  the combined text (their labels come from CourtListener), otherwise the combined text is kept.
  Safety rules: a citation is used only if all kept clusters carrying it have the same date
  (CourtListener gives new decisions placeholders such as "538 U.S. 1", shared by different cases),
  and two groups with different SCDB ids are never merged.
  Measured: 2,849 decisions by docket alone -> 2,477 after merging copies; 35 placeholder citations
  ignored; 8 merges refused because the SCDB ids differ.
- Known limit of the source: CourtListener has no official citation (U.S., S. Ct., L. Ed. 2d) for most
  decisions from 2020 on (measured after loading: decisions without any citation 2020: 42 of 126,
  2021: 123/124, 2022: 112/112, 2023: 35/94, 2024: 86/87; 2000-2019: 0-20 per year). Checked on
  2026-10-23 that the newest citations release (2026-09-30) does not fill the gap either (no U.S.
  citation in volumes 597, 602, 603; none for Dobbs or Loper Bright). Such decisions are shown and
  cited by docket number and date, the usual form before a U.S. Reports page exists:
  "Dobbs v. Jackson Women's Health Organization, No. 19-1392 (U.S. June 24, 2022)". A decision that
  has an official citation is shown with it (U.S. first, then S. Ct., then L. Ed. 2d). Rendered from
  our database (SR21); the citation check must accept this form for these decisions.
- Licence: Public Domain Mark 1.0, stored for every decision and opinion with its load date;
  rows without a licence are rejected (FR30, SR11).
- A newer quarterly release is loaded by changing CL_RELEASE only (NFR13).

## 3. Architecture

PostgreSQL 16 + pgvector, run with Docker: locally the pgvector/pgvector:pg16 image
(docker-compose.yml), online the website is built from the Dockerfile on Railway. The code only
reads DATABASE_URL, so any PostgreSQL 16 with pgvector works. Asked on 2026-10-29, the instructor
said both a direct install and Docker are acceptable and that he prefers Docker (portable, comes
pre-installed); we keep Docker. Tables: decisions, cluster_alias, opinions, chunks (vector(384)),
citations, citation_map, test_questions, query_log, eval_runs, eval_results, users, settings, jobs.

question -> input check, 3-1000 characters (SR3)
-> hybrid search: pgvector cosine + BM25, Reciprocal Rank Fusion, top 20 (SR17)
-> top 8 passages (baseline: fused order; week-10 improvement: reranker, SR18)
   (dense search is exact, no HNSW index: 57 ms for 104,904 chunks measured on 2026-10-26; HNSW took
   3 ms but is approximate and, with its default ef_search=40, returned only 40 of 50 rows, none of
   them the exact top 50. BM25 is a sparse matrix built once and saved in data/work/bm25.*;
   words are stemmed (Snowball English), so "overrule" in a question matches "overruled";
   the fusion has three settings, w_bm25, w_separate (weight of concurring/dissenting passages) and
   fusion_pool, chosen on the tune split by the rule in EVALUATION.md; defaults = plain RRF)
-> cheap gate: best passage similarity < min_retrieval => NOT SUPPORTED, model not called
-> model (30 s limit, one retry on invalid JSON) returns sentences with passage ids P1..P8
   and exact quotes, or NOT_SUPPORTED (SR4, SR19, SR20)
-> verification, 5 checks per sentence; failing sentences removed (SR22-SR25)
-> support score (SR26) -> status (SR27)
-> case names and citations shown to the user are rendered from OUR database (SR21).

Website (since step 5.6, 2026-11-06): FastAPI serves the pages and a JSON API under /api (app/api.py)
for the React front end, which replaced the Jinja pages of the guide in step 5.10 (section 11).
The research routes (/api/ask, /api/passage) are open to visitors (SR33); every /api/admin route
checks the login and the role on the server, reading the account from the database at each request;
every POST needs the session's CSRF token (X-CSRF-Token header). Each question is sent alone to
pipeline.answer (FR1); the page's "My questions" list lives only in the browser page.
Front end (step 5.8): React + Vite in frontend/ (react, react-router-dom; no UI library), built into
frontend/dist and served by FastAPI at / (every address that is not /api or /health gets the same page); the Dockerfile builds it in a first Node stage, so
Railway still runs one service. Pages: chat (research, no login), administrator login and the 9 admin pages under /admin
(step 5.9; admin JSON API in app/api_admin.py, where the router itself requires the admin role and the
CSRF token, so no admin route can be added without them). React only displays: it never decides who
may see what; /admin pages are refused by the server (401 / 403) like every admin route (SR35).

Search filter (step 4.6, for Edwin's case filter): `Searcher.search(question, k, settings, decision_ids)`;
with decision_ids, the pgvector list and the BM25 list only contain passages of those decisions (same
format, score still the cosine similarity); without it the whole corpus is searched as before. The setting
case_filter (off) decides whether the pipeline uses it.

## 4. Chunking strategy (FR31, SR16)

Measured on 2026-10-26 with `python -m scripts.stats` on the loaded corpus: 4,765 opinions,
238,580 paragraphs (median 88 words, 90th percentile 300, longest 24,116 words); paragraphs with at
most 250 / 350 / 400 words: 84.3% / 98.3% / 99.2%. Index built with max 350 words: 104,904 chunks
(median 292 words), 27,500,424 words in total. Since 2026-10-29 (one section per opinion, opinions on a
denial of certiorari labelled): 105,626 chunks. Since 2026-11-05 (no duplicate opinions, opinion starts
found inside PDF-style paragraphs): 2,423 decisions, 3,647 opinions, 72,593 chunks, 18,852,079 words. Since 2026-11-06 (long opinion headings recognised, lost "fi"/"fl" letters repaired in 61 opinions): 72,628 chunks, 18,852,079 words. Since 2026-11-08 (8 decisions that are not Supreme Court decisions of 2000-2024 removed, app/scope.py): 2,415 decisions, 72,502 chunks.

| Rule | Justification |
|---|---|
| Never mix two opinions | A chunk mixing majority and dissent could present a dissent as the Court's ruling. Each opinion is chunked on its own, and CourtListener's "combined" texts (majority + concurrences + dissents in one text, e.g. Loper Bright, 2024) are cut at each "JUSTICE X, concurring/dissenting." or "... delivered the opinion of the Court." line; the section names the opinion ("Kagan, J., dissenting") and is shown to the model and the reader. Texts that came from a PDF have no paragraph breaks (281 of 4,709 opinions, e.g. Kennedy v. Bremerton, 2022), so these lines are also found inside a paragraph, and the Syllabus is recognised by its standard "NOTE: Where it is feasible, a syllabus" line. |
| Whole paragraphs, at most 350 words (SR16: 250-400) | 98.3% of our paragraphs have at most 350 words (median 88), so they stay whole and quotes stay intact; at 250 words only 84.3% would. |
| Split long paragraphs between sentences | Only 1.7% of paragraphs are longer than 350 words; they are cut at sentence ends, never inside a sentence. |
| New chunk at each Part heading (I, II, A...) and at the Syllabus | The section label is stored and shown to the reader; the Syllabus (written by Court staff, not part of the opinion) is flagged. |
| Exact start/end positions | Needed to highlight the passage in its opinion (FR4, SR31); checked by tests/test_chunking.py. |
| Header embedded with each chunk | "Case (year) - opinion type - section" is added to the embedded text, so a passage keeps its context (including which Justice's opinion it is). |
| Measured choice | Step 3.5 (2026-10-29, tune split, run tune_chunks_2026-10-29T18-09-07.json): quote@8 0.364 / 0.455 / 0.364 and MRR@10 0.955 / 0.939 / 0.894 for 250 / 350 / 400 words; 350 kept by the rule in EVALUATION.md. |

Known exception: 9 chunks of 104,904 are longer than 350 words (longest 830). They are tables with
no sentence ends (e.g. the appendix of Senate recess dates in NLRB v. Noel Canning, 2014); the model
reads about the first 380 words of a chunk. Not fixed: no legal reasoning is lost.

Embeddings: BAAI/bge-small-en-v1.5 (384 numbers, normalised), the same model for passages and
questions. Passages are embedded sorted by length and saved every 2,048 (data/work/embedding_cache),
so an interrupted build resumes. The laptop CPU needed about 14 hours for 104,904 passages, so the
blocks can also be computed on a Colab GPU with the same model (scripts/export_for_colab.py; 46 blocks
in 4.5 minutes on 2026-10-26).

## 5. Verification policy (FR6, FR7, SR22-SR25)

A sentence is shown only if:
1. it cites at least one passage, and only passages that were sent to the model;
2. its quote (5+ words) appears word for word in a cited passage;
3. every citation in it exists in the CourtListener citation table AND is either a retrieved
   decision or written in the cited passage itself;
4. every case name in it is the case of a cited passage (both parties compared) or appears in one;
5. every number and date in it appears in its cited passage, or is the year of a cited decision
   (date_filed); a sentence that dates the decision must give that year.
6. it does not present a dissent or concurrence as the Court's view (added in Week 7, see section 11).

At runtime we guarantee existence, binding to retrieved opinions, and lexical support.
Semantic support is measured by groundedness: lexically at runtime (inside the support score)
and by an AI judge in evaluation (FR15).

## 6. Abstention policy (FR8, FR9, SR26-SR29)

support = (0.5 x best similarity of cited passages + 0.4 x mean groundedness
           + 0.1 x min(1, passages cited / 2)) x share of sentences that survived verification.
NOT SUPPORTED if no sentence is left or support < tau_abstain;
LOW CONFIDENCE if support < tau_confident; otherwise ANSWERED.
A NOT SUPPORTED result shows no generated text, only the message and the passages (SR28).
Thresholds are tuned on 80% of the test questions and reported on the other 20% (SR29),
with a selection rule written in EVALUATION.md before measuring.

Out of scope -> NOT SUPPORTED: decisions after 2024, other courts, personal legal advice.
Older cases (before 2000, e.g. Roe v. Wade, 1973): we answer only from what 2000-2024 opinions
say about them, and the answer cites the 2000-2024 opinion, never the older case directly.

## 7. Evaluation plan (FR13-FR20, SR37-SR40, C7, NFR16)

eval/questions.jsonl (also editable from the admin pages, exported to git):
>= 40 answerable, >= 20 unanswerable, >= 20 adversarial; split tune/test 80/20; tag eval-v1 by week 3.
Metrics: recall@1/5/10/20, MRR@10, abstention precision and recall (target >= 0.8, NFR3),
false citations shown (target 0, NFR1) computed by a checker separate from the runtime check,
using the citation table and the citation map; fabrications caught; groundedness.
Deliberate improvement (week 10): reranker, measured before and after on the same questions.

## 8. Roles (SR33-SR36)

SR33 as written (confirmed by the instructor on 2026-11-06, section 11): two roles.
Visitor: no login, no account; the public research (chat) page only.
Administrator: login; the research page and the admin pages: evaluation, test questions,
abstentions, analytics, settings, corpus and citation lookup, re-index, accounts. Administrator
accounts are created and disabled by an administrator (FR12); there is no self-registration.
Login security (administrator): bcrypt hashes (SR34); locked 15 minutes after 5 failures (SR36); the
same error message for every failed login; at most 10 failed logins per IP address in 15 minutes
(HTTP 429); a new session at each login; logout clears the session; session cookie HttpOnly,
SameSite=Lax, Secure online (HTTPS_ONLY=1); CSRF token on every POST, visitors included (they get the
token with their session from /api/me); role checked on the server at every admin request (SR35, NFR8).
Research page (visitors, step 5.12): at most 10 questions per minute per IP address on /api/ask; the
next one gets HTTP 429 with a message that says how long to wait, before the model is called and
without being saved. It protects the model credit and the demo (NFR5) now that no account is needed.

## 9. Work process

Every guide step is made on its own branch (step/<number>-<name>, never directly on main) with
small commits, and merged through a pull request after the team checks it does not conflict with
main or break a teammate's files; each pull request also updates section 10 (and any section it changes). Owners: Yasser = data path (bulk files,
ingestion, chunking, embeddings, search, reranker); Joe = database, website, deployment;
Edwin = citations, model, verification, evaluation, test questions.

## 10. Implementation status

| Part | Owner | Branch / PR | Status |
|---|---|---|---|
| 0.1-0.6 SPEC, AI log, project setup | all | step/0-setup | merged (PR #1; tag spec-v1) |
| 1.1-1.6 bulk-file reader and filters | Yasser | step/1.1-1.6-bulk-filters | merged (PR #2); run on the real files, counts in section 2 |
| 1.4b-c real decisions only, copies merged | Yasser | step/1.4-cluster-scope | merged (PR #4) |
| 1.7 database schema (db.py) | Joe | step/1.7-db | merged (PR #6, reviewed by Joe) |
| 1.8 load into PostgreSQL (ingest, chunking, seed) | Yasser | step/1.8-ingest | loaded on the real data (counts in section 2); merge after 1.4 and 1.7 |
| 1.9 citation lookup (citations, check_citation, find_case) | Edwin | step/1.9-citations | code ready; reviewed by Edwin, matches guide p.27-29; needs 1.7 |
| 1.10 tests for citations | Edwin | step/1.10-citation-tests | 5 tests pass (StaticCitationIndex, no database needed); needs 1.9 merged |

Week 2 and later (1.8 was merged in PR #5):

| Part | Owner | Branch / PR | Status |
|---|---|---|---|
| 2.1-2.3 chunking, embeddings, search index, statistics | Yasser | step/2-index | merged (PR #16) |
| 3.2-3.4 hybrid search (BM25 + pgvector, RRF), reranker switch, retrieval baseline script | Yasser | step/3-search, step/3.4-eval-v1-baseline | merged (PR #20); eval-v1 baseline: TEST recall@5 1.0, MRR@10 0.938, quote@8 0.25 (EVALUATION.md) |
| 2.1 fix + 3.2 fix: one label per opinion in combined texts; BM25 stemming | Yasser | step/3-opinion-sections | merged (PR #23) |
| 5.6 login and security for the API (roles user/admin, CSRF, login limit per IP, one login message) | Joe | step/5.6-login-security | code and tests ready (21 new tests); React pages in 5.8-5.10 |
| 5.7 research API for the chat (/api/ask, /api/passage, /api/history; query_log.user_id) | Joe | step/5.7-api-research | code and tests ready (15 new tests) |
| 5.8 React login and chat pages under /app; Dockerfile Node stage | Joe | step/5.8-react-chat | built and checked in a browser (test database, fake model); 3 new tests |
| 5.9 React admin pages (9 pages) and admin API (20 routes) | Joe | step/5.9-react-admin | built and checked in a browser (test database, fake model); 14 new tests |
| 5.10 switch: React at / and /admin; Jinja templates and routes removed; tests/test_admin.py rewritten | Joe | step/5.10-switch-to-react | built and checked in a browser (test database, fake model); 143 tests pass |
| 5.11 public research: only the administrator logs in (instructor, SR33); /api/ask and /api/passage open to visitors; /api/history removed; user accounts removed by a migration | Joe | step/5.11-public-research | checked in a browser (test database, fake model); 141 tests pass |
| 5.12 limit of questions per IP address on /api/ask (10 per minute, then HTTP 429) | Joe | step/5.12-ask-rate-limit | checked in a browser (test database, fake model); 4 new tests |
| Admin pages open on the TUNE split (overview, runs, a run, compare, threshold preview); TEST only when asked | Joe | feature/admin-tune-default | checked in a browser (test database, fake model); 5 new tests |
| Answer cites the U.S. Reports citation first, then S. Ct., then L. Ed. (best_citation, shared with the checker in app/citations.py) | Joe | feature/citation-label-us-first | 5 new tests |
| Design of the React pages: sober legal style (navy, gold accent, serif headings, admin menu on the left); CSS only plus the header brand and admin menu | Joe | feature/react-design | checked in a browser (test database); 141 tests pass |
| 3.3 settings: weighted fusion (w_bm25, w_separate, fusion_pool), tune_search, quote@8 | Yasser | step/3-search-weights | code ready; run tune_search on the real data |
| 7.2 metadata in the verifier: decision years from date_filed (check 5), case names on both parties (check 4) | Edwin | step/7.2-metadata-checks | 8 new tests; checked on the 2,477 real case names (AI_LOG) |
| 4.6 metadata search: a case named in the question limits the search to its decision (setting case_filter, off) | Edwin | step/4.6-case-filter | merged (PR #50; Searcher.search(decision_ids) in PR #52); measured on TUNE: same quote@8 and MRR@10, search 179 -> 29 ms when a case is named; on by the rule, for speed only (EVALUATION.md) |
| 10.1-10.2 week-10 improvement: quote diagnosis, hypothesis (bge-base embeddings), measured on TUNE | Yasser | step/10.1-hypothesis, step/10.2-embedding-model | measured: bge-base worse (quote@8 0.286 vs 0.429), bge-small kept (EVALUATION.md) |
| 8.2 run 2 on the fixed data; compare_runs: run 1 (saved file) against run 2 on the TUNE questions both answered | Edwin | step/8.2-run2-compare | run 2 started 2026-11-08; 3 new tests |
| Admin pages and the answer restyled like the landing page: dark dashboard, SVG rings/dials/bars/lines from /api/admin only, status with icon and words, gold citation pills, the six checks in the working steps; the run page lists the chosen split plus adversarial | Edwin | feature/admin-answer-ui (on #84) | checked in a headless browser at 1280 and 390 px with real data; 254 tests pass |
| Information pages (privacy, terms, sources, contact) in the footer; contact form with an admin Messages page | Edwin | feature/site-pages (on the welcome branch) | 12 new tests; checked in a headless browser at 1280 and 390 px |
| Welcome message for greetings (status WELCOME, fixed text, no search or model); one question per message kept | Edwin | feature/welcome-message (on #86) | 13 new tests; no eval-v1 question is a greeting |
| Defence: import_run loads saved runs into a database (the online admin pages had no run); demo_fabricated; demo question list | Edwin | feature/import-run, #77, #78 | 3 + 3 tests |
| 8.3 final numbers: false citations 0 (TUNE + adversarial 0/56, TEST 0/23), run 1 vs run 2, error analysis; EVALUATION.md and report sections filled | Edwin | step/8.3-final-numbers | outputs in eval/runs |
| 8.2 tau_abstain 0.20 chosen on TUNE, TEST reported once (precision 1.0, recall 0.8, 0 false citations); run_eval --test and show_citations read a run file | Edwin | step/8.2-tau-and-test | 2 new tests |
| 8.2 quote matching: verify.norm changed, run 2 rechecked (reverify_run), kept by the rule | Edwin | step/8.2-quote-matching | 7 + 9 new tests; eval/runs/eval_run2_reverified.json |
| 8.2 error_analysis (why answerable TUNE questions abstain; gold quote in the 8 passages); requirements table for Edwin's part | Edwin | step/8.2-error-analysis | 5 new tests; 3 gaps written down (section 11) |
| 8.2 export_run (a run saved in eval/runs with its TUNE metrics and sweep); threshold rule clarified; drafts of the final EVALUATION section and the report sections | Edwin | step/8.2-results-draft | run 2 saved after day 1 (38/85); 2 new tests |
| 6.2-6.3 Railway: pgvector database (PostgreSQL 18) and the website from main; online database filled with pg_restore of the Nov 6 dump, then remove_out_of_scope (2,415 decisions) and seed --admin; settings case_filter on, tau_abstain 0.20 | Joe | (no code change) | online since 2026-11-06, data loaded 2026-11-09; /health index_loaded true, a question answered live |

## 11. Divergences log

2026-10-22 - The repository was restarted from an empty history to follow the Requirements
Document (Delivery 1). An earlier attempt (REST API, 2023-2024, SQLite) was discarded; a backup
of its history is kept by the team.

2026-10-23 - Corpus scope narrowed from "all scotus clusters 2000-2024" (188,045, mostly one-line
orders) to real decisions (rule in section 2). The court and dates do not change.

2026-10-24 - Verifier (4.2): `verify()` removes `["P1"]` passage markers from the sentence text
before the five checks. The guide's check 5 read the 1 in "P1" as a number and removed correct
sentences. Details in AI_LOG.md.

2026-10-29 - Verifier (Week 7): check 6 added. A sentence that speaks for the Court but cites only
dissents or concurrences is removed (found in a live run: Gorsuch's concurrence in Loper Bright was
presented as "The Court rejected Chevron deference"). Details in AI_LOG.md.

2026-10-29 - Verifier (Week 7): check 4 also recognises "In re X" / "Ex parte X" case names; check 5
also reads numbers written as words ("two" to "ninety-nine"). Both were attacks that got through.
Details in AI_LOG.md.

2026-10-29 - Verifier (Week 7): a citation missing from the citation table but printed in the cited
passage is still removed (rule 3), but labelled "not in the citation table (written in the passage)"
instead of FABRICATED, so the fabrication count is not inflated by CourtListener's 2020+ gap.

2026-10-29 - Evaluation: waits and retries when the model provider refuses a call for its rate limit
(Groq free tier: 8,000 tokens per minute; one question costs about 5,000). Only the evaluation waits;
a visitor's request still ends with ERROR at once (SR4). Details in AI_LOG.md.

2026-10-29 - The planned week-10 improvement (reranker, SR18) gave no gain on the tune split
(EVALUATION.md, run tune_rerank_2026-10-29T15-53-59.json) and costs 5-69 s per question on a laptop
CPU. It stays available (use_reranker) but is off; the improvement to report will be chosen from
measured candidates (chunk size, step 3.5, first).

2026-11-06 - Website: the instructor asked for (1) a React front end instead of the server-rendered
Jinja pages of the guide (pp. 56-70), (2) login screens with proper security, (3) a chat page for the
research questions. Decision (Joe, 2026-11-06, to be confirmed with the instructor): everyone logs in,
roles "user" and "administrator", accounts created by an administrator. This changes SR33 ("visitor,
no login"), FR1, FR4, FR10, FR12, O7 and sections 1.2, 4 and 6 of the Requirements Document, which
will be updated once the instructor confirms (new SR33: "There shall be two roles, user and
administrator. Both log in. A user can use the research page only; an administrator can also use
the admin pages. Accounts are created and disabled by an administrator; there is no
self-registration."). The chat answers each question on its own: pipeline.answer does not use earlier
questions, and the page says so. The Jinja pages stay until the React pages do the same (step 5.10).
Plan: steps 5.6 (login security) to 5.10 (switch), one branch each.

2026-11-06 - Login (step 5.6): the guide's check_login said "This account is locked" only for emails
that exist, which tells an attacker which accounts exist. Every failed login now gives "Wrong email or
password." (unknown email, wrong password, locked or disabled account), and an unknown email still
costs one bcrypt check so the reply time does not give it away either. Added on top of SR36: at most
10 failed logins per IP address in 15 minutes. Known limit: on Railway the address comes from the
X-Forwarded-For header (uvicorn --proxy-headers), which a client can add to; the per-account lock
(SR36) does not depend on it.

2026-11-06 - Chat history (step 5.7): query_log (FR28, SR41) also saves who asked (user_id) and the
answer exactly as it was shown, so a user can open an earlier answer again without calling the model.
No new table. A user only sees their own questions (someone else's gives 404); the admin pages show
the questions but not who asked them.

2026-11-06 - Admin API (step 5.9): the abstention list no longer shows who asked (the admin does not
need it to tune abstention). Labels must be one of the four buttons; labelling a question that is not in
the log gives 404 (the guide's Jinja route crashed with a 500 when the label was "add as ..."). Creating
an account with a short password or a wrong role gives an error instead of doing nothing silently.

2026-11-06 - Switch (step 5.10): the React pages moved from /app to / and /admin, and the Jinja
templates and routes of the guide (pp. 56-70) were removed from app/main.py; the admin SQL now has one
copy, in app/api_admin.py. The guide's tests/test_admin.py (p. 63) checks the same behaviour through
POST /api/login and the React /admin pages. The "research aid, not legal advice" footer (SR7) is in
frontend/index.html, outside React, so it is on every page even before the JavaScript loads.

2026-11-06 - Instructor's answer: only the administrator logs in; the chat takes one independent
question per message (FR1). Dr. Salloum answered our two questions about the website: (1) login is
"only admin", visitors do not log in; (2) the chat follows the Phase 1 requirements, which ask for one
question at a time and no follow-up questions. The earlier decision "everyone logs in, roles user and
administrator" (entry above, which was waiting for his confirmation) is REVERTED in step 5.11: SR33,
FR1, FR4, FR10, FR12, O7 and sections 1.2, 4 and 6 of the Requirements Document stay as written, and
the Requirements Document needs no change. /api/ask and /api/passage are open to visitors (still with
the CSRF token, SR3 and the query log); /api/history is removed (a visitor has no account, so "My
questions" lives only in the open page); the accounts page creates administrators only; a migration
removes the 'user' accounts made during steps 5.6-5.10 (their questions stay in the log without the
account) and the database allows the role 'admin' only. All the login security of step 5.6 stays.

2026-11-06 - Question limit per IP address (step 5.12, asked by Yasser): no requirement asks for it;
it is added on top, like the login limit of step 5.6. Since step 5.11 anyone can use the research page
without an account, so a script could send questions in a loop and use up our Groq credit (Edwin's
retry for Groq's own limit, PR #28, is for the evaluation runs, not for visitors). One address may ask
10 questions per minute; the next one gets HTTP 429 and a Retry-After header, the model is not called
and the question is not saved in the query log (like a question refused by SR3, which is checked first
and does not count). Evaluation runs from the admin pages call the pipeline directly, so the limit does
not apply to them. Known limits: kept in memory (a restart empties it); on Railway the address comes from
X-Forwarded-For, as for the login limit; many visitors behind one address (a university network) share
the 10 questions; many addresses together are not limited.

2026-11-06 - Week 10 improvement (step 10.2): the hypothesis written first in EVALUATION.md (a larger
embedding model, bge-base-en-v1.5, finds the holding paragraph more often) was measured on the TUNE
split and rejected by its rule: quote@8 0.286 instead of 0.429, recall@5 0.971 instead of 1.0
(run tune_embeddings_2026-11-06T19-04-10.json). The embedding model stays bge-small-en-v1.5 (section 3);
the before/after numbers are reported as a measured regression (brief section 8).

2026-11-06 - Verifier, metadata (Edwin): check 5 also accepts the year of a cited decision (date_filed,
which the model sees in the passage header but which is often not in the text), and a sentence that
dates the decision ("its 2023 decision") must give that year. Check 4 compares both parties of a case
name instead of the first word (the guide and Week 7 compared the first word: "Trump v. Anything"
passed). Details and measurements in AI_LOG.md.

2026-11-06 - Metadata search (Edwin, the instructor: "use metadata for faster search"): no requirement asks
for it; added on top. When a question names a case of our corpus ("X v. Y", matched to decisions.case_name
with same_case), the search can look only at that decision's passages; invented or mixed names match
nothing and use the normal search. Measured search time today: about 0.27 s per question (pgvector about
0.23 s over all passages), against 1-4 s for the model, so the expected gain is mainly finding the right
passage, not answer time (SR2 is already met). Off (setting case_filter) until measured on the TUNE split
with the rule written first in EVALUATION.md. Needs a decision_ids parameter in Searcher.search
(Yasser's file), requested in writing.

2026-11-06 - Admin pages show the TUNE split by default (asked by Edwin for Week 8). The guide's admin
code (pp. 56-62, kept in the React pages of step 5.9) showed the TEST split on the overview, the list of
runs, a run, the compare page and the threshold preview. EVALUATION.md and SR29 say the thresholds are
chosen on TUNE and TEST is reported once, at the end, so an admin who opened those pages after a run saw
TEST numbers while choosing. They now show TUNE (one setting, DEFAULT_SPLIT in app/api_admin.py); TEST
is still one click away on the run page (split selector, ?split=test) for the final report.

2026-11-06 - Week 8 (Edwin): scripts/run_eval.py prints only the TUNE split and the tau sweep after a run;
the TEST split is printed with `--test RUN_ID`, once, after tau_abstain is chosen (EVALUATION.md, SR29).
The guide's version (p. 77) printed both splits after every run.

2026-11-06 - Week 8 (Edwin): Groq's free tier allows 200,000 tokens per day and a full run needs about
500,000, so a run pauses when the model provider refuses for its daily limit and is continued with
`run_eval --resume RUN_ID`. It stays one run (one run id, the settings saved when it started; a resume
is refused if the settings changed). The full run takes about 3 days; while it runs, the website shares
the same daily budget.

2026-11-07 - Week 8 (Edwin): evaluation run 1 (eval-v1, case_filter on) paused at Groq's daily limit
after 39 questions and is NOT resumed. Yasser's step/2.2-text-fixes rewrites passage texts (missing
"fi"/"fl" letters) and opinion labels (65 dissent passages labelled as majority), so finishing run 1
would mix old and new data. Decision: a fresh run 2 on the fixed data, same settings; run 1 is kept as
the "before the fix" run (eval/runs/eval_run1_before_text_fixes_2026-11-06.json), and its 39 questions
are compared with the same questions in run 2.

2026-11-06 - Which citation the answer shows (asked by Edwin after the Week 8 run). The guide's research
page (templates/ask.html; kept in app/api.py citation_label) shows the FIRST citation of the decision. In
CourtListener that is sometimes an odd reporter (Nelson v. Adams: "0 Cal. Daily Op. Serv. 3128"). The
answer now shows the official U.S. Reports citation first, then the Supreme Court Reporter (S. Ct.), then
the Lawyers' Edition (L. Ed. 2d, L. Ed.), and the first citation only when none of them exists. Edwin's
citation checker uses the same order. The side panel still lists every citation of the decision.

2026-11-06 - Corpus text (Edwin's findings on the 2026-11-05 dump): (1) headings naming several groups of
justices who "join as to Parts II and III" were not recognised, so 65 passages of 4 combined texts were
labelled as the majority; the chunker now recognises them. (2) PDF texts had lost the "fi"/"fl" ligatures
("frst" for "first", "fled" for "filed"); `scripts/fix_ligatures.py` puts the letter back only where the corpus
itself shows the real word, and only in opinions that are broken PDFs (7,098 words in 61 opinions; rules in
app/ligatures.py, report in ingestion_reports). Re-indexed: 72,628 chunks. Retrieval unchanged
(EVALUATION.md); Edwin's final week 8 run and the online database (step 6.3) use this dump.

2026-11-08 - Step 8.3 (Edwin): the false-citation checker (SR38) checks the citation the answer page shows
(U.S. Reports, then S. Ct., then L. Ed., as app/api.py after Joe's #58) and accepts it if any row of the
citation table for it is the passage's decision (a decision can be stored twice; two short orders can share
a page). Check 3 uses every row too. A case name outside our corpus is still removed (rule 4) but labelled
"case name not in our corpus or the cited passage": only citations can be proved fabricated, so the
"fabrications caught" count now counts citations only.

2026-11-08 - Week 8 (Edwin): run 2 data. Yasser's dump of 2026-11-06 21:20 UTC (text fixes, PR #59) still held
the 8 decisions his step/1.8-out-of-scope branch lists as not SCOTUS 2000-2024 (7 old cases filed under
2005-2010, 1 Sixth Circuit case); no test question uses them. They were removed from the local database with
his script (dry run, then --apply) before run 2 started, so the data does not change during the run: 2,415
decisions, 72,502 chunks. The restore empties eval_runs, so run 2 has database id 1; run 1 exists only in its
file. `scripts/compare_runs.py` reads a run from a file or the database and compares the two on the TUNE
questions both answered (run 1 stopped after 39).

2026-11-08 - Week 8 (Edwin): the threshold rule (EVALUATION.md, 2026-10-26) did not define "best balance" or
say what to do if no tau reaches 0.80 for both precision and recall. Clarified while run 2 was running and
before its sweep was printed: the highest min(precision, recall), then the fewest wrong answers, then the
lowest tau; if no tau qualifies, the same order on all tau and NFR3 reported as not met. A run is now saved
to eval/runs with `scripts/export_run.py`, because a restore of the database empties eval_runs.

2026-11-08 - Requirements check (Edwin, docs/requirements_edwin.md): two readings written down. (1) SR39:
abstention precision and recall are computed on the answerable and unanswerable questions; the adversarial
questions have their own rate (adversarial abstention rate), so the threshold is not tuned on the attack
questions (the guide's evaluate.metrics). (2) SR23: a citation that is in the citation table but is not a
retrieved decision is kept when it is written in the cited passage itself (a passage of Loper Bright that
cites Chevron); this is rule 3 of section 5, a wider reading of SR23's "must match an opinion we retrieved".
NFR2 is met by rule for numbers and dates, and only approximately for other facts (quote and groundedness).

2026-11-09 - Week 8 (Edwin): how run 2 was made. Questions 1-38 on 2026-11-08 with Edwin's Groq key; it paused
at the daily limit. To finish sooner, the run was resumed on 2026-11-09 with a teammate's key (same model,
openai/gpt-oss-120b, same settings: a key is not a setting). A first try with an incomplete key failed with
AuthenticationError on 6 questions (A039-A042, U001, U002); the run was stopped, those 6 error rows were
deleted (they say nothing about the system) and the run set back to paused. Questions 39-85 then ran with
Yasser's key. Run 2 finished with 85 of 85 questions and 0 errors (eval/runs/eval_run2.json). To do after the
run: an authentication error should pause the run like the daily limit, not save an ERROR per question.

2026-11-09 - Requirements check (Yasser, docs/requirements_yasser.md): three readings written down.
(1) SR10: the court is not stored on each row; the whole corpus is one court (COURT in the config, shown in
the coverage line). (2) SR11: the bulk files carry no licence per row; the Public Domain Mark covers the
CourtListener data as a whole, so every row gets config.LICENCE. A row without a licence is refused by the
loading code and by the schema (NOT NULL), now with tests (tests/test_licence.py). (3) SR16: a paragraph
longer than 350 words (often a PDF text with no paragraph breaks) is cut at sentence ends, not at a
paragraph end; the last chunk of an opinion can be shorter than 250 words (section 4).

2026-11-09 - Verifier (Edwin, step 8.2): quote matching changed after run 2, by the rule written before measuring
(EVALUATION.md). `verify.norm` (guide code) makes every hyphen "-" (NFKC turns the model's U+2011 into U+2010),
drops CourtListener page markers "*490", and joins words broken at a line end ("mar- riage"). Check 2 ignores the
quote's final . , ; :. Quotes with "..." are still refused. Measured on run 2's saved sentences
(eval/runs/eval_run2_reverified.json), with no new model answers: all four conditions of the rule hold, so it is kept.
The TEST split is reported with this verifier.

2026-11-09 - Week 8 (Edwin): thresholds. tau_abstain = 0.20, chosen on the TUNE split of the rechecked run 2 by the
threshold rule (EVALUATION.md); tau_confident stays 0.70, min_retrieval 0.35. TEST reported once with it: abstention
precision 1.0, recall 0.8, 0 false citations of 23 shown. Set in the local settings; the default in app/config.py
(DEFAULT_SETTINGS, Yasser's file) and the online settings (admin Settings page, Joe) still say 0.55, to change by them.

2026-11-09 - Requirements check (Joe, docs/requirements_joe.md): two readings written down.
(1) SR37: test questions added or edited on the admin page are saved in the database, not straight into git.
The admin downloads them with "Export" (`/api/admin/questions/export`, same JSONL format) and a team member
commits eval/questions.jsonl. On purpose: the evaluation set is frozen (tag eval-v1) and must not change
without a visible commit. (2) SR5: the online database (Railway, step 6.3) is filled with `pg_restore` of
Yasser's dump (same data as run 2: 2,415 decisions, 72,502 passages), not with `seed --corpus`: the bulk files
(about 52 GB) are not on the server and the embeddings were made on Colab. scripts/seed.py still does every
part on a new database, and is used online for the admin account (`seed --admin`).

2026-11-12 - Research page (Edwin): a greeting or "what can you do" gets a welcome message instead of "Not supported".
Before, "hello, what can you do" went through the search and the model and ended "not supported", which is correct
but unhelpful. Now pipeline.answer first checks whether the WHOLE message is a greeting or a help phrase (a fixed,
narrow list; "Hello, did the Court overrule Chevron?" is not a greeting) and returns status WELCOME with our own text:
what Verdicta does, its coverage and two example questions. No search, no model call, no legal statement, so FR2,
NFR2 and SR28 are unchanged; FR8 applies to legal questions. None of the 85 eval-v1 questions is a greeting (tested),
so the evaluation numbers stay valid. The instructor's rule is unchanged: one independent question per message, no
follow-up questions (entry of 2026-11-06); asking him whether follow-ups may now be added is pending.

2026-11-12 - Website (Edwin, team decision): information pages /privacy, /terms, /sources and /contact, linked from the
footer on every page, and a contact form. The privacy page describes what the code really does: questions are saved in
query_log (FR28) without name, account or IP address; the IP address is used only in memory for the limits; one
necessary session cookie; no trackers; Groq and Railway receive data; questions and contact messages are kept with no
fixed deletion date (team decision). The form (app/api_site.py) is open to visitors with the CSRF token, checks its
fields, allows 3 messages per address in 10 minutes, and stores name, email and message in contact_messages; an
administrator reads and deletes them (admin page "Messages", admin role + CSRF). The address shown comes from
CONTACT_EMAIL. Files of others changed and told: app/db.py, app/main.py, frontend/index.html, frontend/src/main.jsx
(Joe), app/config.py and .env.example (Yasser).

2026-11-12 - Visitor accounts (Yasser, team decision; replaces the "administrator only" part of the 2026-11-06 entry and
step 5.11). A visitor may create an account on /signup (email + password) to keep their question history; the research
page stays open to everyone without an account (SR33, FR1). Written before the code; the instructor is to be told
before the defence. Rules: (1) roles are 'admin' and 'user'; sign-up only ever makes a 'user'; administrators are still
made only by the seed script or the Accounts page; (2) sign-up never changes an existing account (an email already used
is refused with "An account with this email already exists", unlike create_user, which resets it for FR12); (3) a
password of at least 10 characters, as on the Accounts page, until Joe's password policy replaces both; (4) at most 5
accounts per IP address per hour, kept in memory like the other limits; (5) after sign-up the visitor is logged in and
sent to the research page; the login page sends a 'user' to the research page and an 'admin' to /admin; (6) a logged-in
user's questions are saved with their user_id; GET /api/history lists ONLY their own questions and /api/history/{id}
returns one of them, anything else is 404 (another visitor's questions stay readable only on the admin pages); (7) a
'user' gets 403 on every /api/admin route, as before; (8) the start-up migration no longer deletes 'user' accounts,
and the role rule allows ('admin', 'user'). No name is asked: only the email and a bcrypt hash are stored. The privacy
page says so. Changed files of others, told: app/db.py, app/api.py, app/api_admin.py, frontend/src/pages/Chat.jsx,
the 5.11 tests (Joe); frontend/src/pages/Privacy.jsx (Edwin).

2026-11-13 - Meeting with Dr. Salloum (Edwin, Yasser, Joe). He asked for: (1) follow-up questions, now required, the
model reading the whole chat; (2) visitors without an account limited to one or two questions, their chat not saved;
only logged-in users keep a chat; (3) admins seeing every question asked; (4) a users list with details for the admins;
(5) PDF exports of one user or of all users; (6) a log per user (shown in the user's details) and a separate admin
log; (7) free and paid accounts; (8) smarter, fuller answers, follow-ups reusing the passages already sent unless new
ones are needed; (9) prompt caching and fewer tokens; (10) demo questions and their answers saved in the database for
the jury; (11) still no invented citation, no opinion, nothing unrelated to the passages or the law: such a question
gets a simple message that Verdicta is a case-law research assistant. Team decisions the same day: 1 question per
browser session without an account, logged for the admins but no saved chat; free 10 questions a day, paid 100 (set by
an admin, no real payment). This changes SR33 (accounts exist; a visitor gets one question) and FR1 (follow-ups); FR28
stays (every question logged). Plan, split and order: docs/PLAN_2026-11-13.md.

2026-11-12 - Instructor's answer on follow-up questions (Edwin). We wrote to Dr. Salloum that, after his answer of
2026-11-06 (one independent question per message, no follow-up questions; entry above), we were considering follow-up
questions: the visitor asks about an answer, and the new answer explains the passages already shown and answers the new
question, still only from real, verified passages with the same checks, measured with a rule written first, or else we
keep one question per message. He answered on 2026-11-12 at 20:49: "Akid" (Lebanese: "of course"). Follow-ups are
therefore allowed on those terms; the rule is in EVALUATION.md ("Follow-up questions rule", written before any code).
Independent questions stay as they are. Files of others that will change, with Joe's agreement: app/api.py (/api/ask
accepts the previous answer's id, checked against the session) and frontend/src/pages/Chat.jsx (the follow-up in the
thread).

2026-11-13 - The two logs (part 3 of docs/PLAN_2026-11-13.md, Yasser; Dr. Salloum's request 6). Written before the code.
(1) **User log** (table user_log): one row per thing an account does, with the time and a small JSON detail. Events:
signup, login, login_failed (wrong password or locked; the attempt is on a known account), logout, question (with the
query_log id), follow_up (with the query_log id; Joe's chats), plan_change (Joe's plans), refused (a limit or a rule
said no: e.g. too many questions; the reason is in the detail). Visitors without an account have no user log: their
questions stay anonymous in query_log (FR28/SR41). (2) **Admin log** (table admin_log): everything an administrator
does: login, logout, and every change made through /api/admin (any request that is not a GET), plus the exports
(downloading a log, a list or a PDF). Each row keeps the admin, the action, the account it concerns if any, and the
answer's HTTP status; it is written by one middleware, so a new admin route is logged without extra code. (3) Every
action calls one helper (app/logs.py: log_user, log_admin). A log that cannot be written never blocks the action
(the error goes to the server output). (4) No IP address, no browser information and no password are stored in the
logs (the privacy page says what is kept). (5) Only administrators read the logs: GET /api/admin/users/{id}/log and
GET /api/admin/log, each also downloadable as a CSV file (?format=csv). Rows are never edited; they are deleted only
with their account (ON DELETE CASCADE for the user log). Joe's admin pages (part 2) show them; the PDF exports
(part 4) include them.

2026-11-13 - Saved demo answers (Edwin; Dr. Salloum at the meeting of 13 Nov: the demo questions and their answers
saved in the database, so the jury sees them with no tokens and no waiting). Not a cache of every question: only the
example questions of the chat page (config.EXAMPLE_QUESTIONS). Each one is answered ONCE by the real pipeline, with
every check of the verifier, by `python -m scripts.make_demo_answers`, and stored as shown (table demo_answers).
/api/ask returns the saved answer when the question is the same one (case, spaces and the final ? ignored): no search,
no model call, not counted in the limit per address, but logged in query_log like any question (FR28), with the reason
"saved demo answer of <date>". The page labels it "Saved answer · checked on <date>" instead of the time taken. An
ERROR while making them (e.g. the model's daily limit) is not saved; the answer saved before is kept. Any other
question goes through the pipeline as before, so the evaluation is not affected. Files of others changed and told:
app/db.py (one new table) and app/api.py (the check at the start of /api/ask) (Joe).

2026-11-13 - Sign in with Google (Yasser's decision). Written before the code. (1) The sign-up and login pages show a
"Continue with Google" button (Google Identity Services). The browser gets a signed ID token from Google and sends it
to POST /api/auth/google (with the CSRF token, like every POST). (2) The server checks the token with Google's public
keys (google-auth: signature, audience = our GOOGLE_CLIENT_ID, issuer, expiry) and accepts only an email that Google
marks as verified. No Google password or token is stored; only the email, as for any account. (3) A new email makes a
'user' account (the same as POST /api/signup: counted in the 5 sign-ups per address per hour; its password is a random
secret nobody knows, so only Google opens it until an administrator sets a password). An email that already has a
'user' account logs into that account. (4) Administrator accounts are refused (HTTP 403, "Administrators log in with
their password"): they keep the password with the 15-minute lock (SR36), so a Google account can never open the admin
pages. A disabled account is refused (403). A bad or expired token: 401, nothing saved. (5) Logs: user_log 'signup' or
'login' with detail {"method": "google"}; a refused administrator goes to admin_log as login_failed. (6) The button is
shown only when GOOGLE_CLIENT_ID is set (GET /api/me gives it; it is public, not a secret); without it the route answers
404 and the site works as before. Files of others changed and told: app/api.py (the route and the client id in /api/me)
(Joe).

2026-11-13 - The two logs, clarified after Edwin's review of PR #96 (Yasser). (a) A failed login on an
administrator's email is written to the admin log as an ATTEMPT ON that account (detail attempt_on_account: true;
the PDF says "failed login attempt on this account"), made by anyone who typed that email, not an action by the
administrator; on a visitor's account it is the user log's login_failed. (b) The reason of a failed login is the
account's state before the try: "wrong password", "locked", "disabled", or "wrong password (account now locked)" for
the try that locked it. (c) Only the last part of an admin path decides whether a read is logged (export, log, pdf).
(d) An administrator's own questions are kept in query_log with their user_id, not in the logs (the logs are for
visitors' accounts and for administrative actions); to be confirmed by the team.

2026-11-13 - PDF exports (part 4 of docs/PLAN_2026-11-13.md, Yasser; Dr. Salloum's request 5). Written before the code.
(1) **One user**: GET /api/admin/users/{id}/pdf: the account's details (email, role, plan if the account has one,
active, signed up, last login, number of logins, last activity, number of questions), its log (newest first, from
the user log) and its questions (newest first, from query_log: date, status, question; not the answers). (2) **All
users**: GET /api/admin/users/pdf: one table row per account with the same details. (3) Admins only (403/401 for
anyone else), and each download is written to the admin log (the path contains /pdf). (4) The figures are counted
from the logs and query_log at the moment of the export; the PDF says when it was made and by which admin.
(5) Made with ReportLab (BSD licence), no external service; no IP or password in the PDF (there is none in the logs).

2026-11-14 - One question for a visitor without an account (part 1 of docs/PLAN_2026-11-13.md, Joe; Dr. Salloum's
request 2). Written before the code. (1) A visitor who is not logged in may ask **one** question per browser session
(the session cookie). The question is answered and logged in query_log like before, with no user_id (FR28, SR41);
nothing is saved for the visitor (no history, no chat). (2) A second question from the same session is refused with
HTTP 403 and "You have used your free question. Log in or sign up to keep asking.", BEFORE the search and the model;
the refusal is not saved (a visitor has no user log). (3) Only a real answer uses up the question: a question refused
by SR3, a greeting (WELCOME) or an ERROR (e.g. the model's limit) does not count, so the visitor can try again.
(4) The example questions (saved demo answers, 0 tokens) never count and are always answered, so the jury can click
them. (5) A logged-in account is not limited by this rule (its daily limit is the next step: plans). (6) GET /api/me
says how many free questions the session has left (1 or 0; none for an account), so the page can show "Log in to
continue" instead of the question box. (7) Known limit, said honestly: a visitor who deletes the cookie gets a new
session and a new question; the 10 questions a minute per address (step 5.12) still apply on top.

2026-11-14 - Free and paid accounts, questions per day (part 1 of docs/PLAN_2026-11-13.md, Joe; Dr. Salloum's request 7).
Written before the code. (1) Every 'user' account has a plan, 'free' (the default, also for accounts made before) or
'paid'. There is no real payment (a student project; the Terms page says so): an administrator switches an account
with POST /api/admin/users/{id}/plan {"plan": "free" | "paid"}; only a 'user' account has a plan (an administrator: 400).
Each switch is written to the account's user log (plan_change, with the old plan, the new plan and the administrator's
email) and, by the middleware, to the admin log. (2) A free account may ask **10** questions a day, a paid account
**100**. The two numbers are settings (free_daily_questions, paid_daily_questions), changed by an administrator with
POST /api/admin/limits (whole numbers from 1 to 1000). (3) "A day" starts at midnight, Beirut time. The questions of the
day are counted from query_log (the account's rows since midnight); like the visitor's question, only real answers
count: greetings (WELCOME), ERRORs and the example questions (saved demo answers) do not. (4) The question after the
limit is refused with HTTP 429 and "You have used your 10 questions for today (free plan). The limit starts again at
midnight, Beirut time.", BEFORE the search and the model; it is not saved in query_log but written to the user log
(refused, reason "daily limit"). (5) Administrators have no daily limit. (6) GET /api/me gives a logged-in 'user' its
plan, its daily limit and the questions left today, so the page can show them. (7) GET /api/admin/users gives each
account's plan. The admin page buttons (switch the plan, change the limits) come with the admin pages (part 2).

2026-11-14 - Saved chats for logged-in accounts, and follow-ups connected (part 1 of docs/PLAN_2026-11-13.md, Joe;
Dr. Salloum's requests 1 and 2; Edwin's pipeline.answer(history=...)). Written before the code. (1) A logged-in account
(user or admin) keeps its chats: a table chats (id, user_id, title = the first question cut to 80 characters,
created_at, updated_at), and each question of a chat in query_log with its chat_id. Visitors without an account have
no chat: a chat_id sent by a visitor is refused (401 "Log in to keep a chat."). (2) POST /api/ask takes an optional
chat_id. Without it, an account's question starts a NEW chat; with it, the question is added to that chat, which must
be the account's own (someone else's or an unknown chat: 404, before the model). The answer gives its chat_id.
(3) Each answer keeps, in query_log, what a follow-up needs (pipeline.turn_of: the question, every passage the model
had, and only the VERIFIED sentences with their quotes); a greeting or an ERROR keeps nothing (turn_of gives None).
(4) **Follow-ups are switched by a setting, follow_ups, OFF by default** (EVALUATION.md, follow-up questions rule:
switched on only after followups-v1 meets the rule; Edwin decides). Off: every question of a chat is answered on its
own, exactly as now (pipeline.answer without history). On: a question in an existing chat is answered with
answer(question, ..., history=[the chat's earlier turns, oldest first, the last 10 at most; the pipeline keeps the
last followup_max_turns]); a new chat has no history. An administrator switches it with POST /api/admin/follow-ups
{"on": true|false}. (5) The user log writes follow_up (with the chat id) for a question added to an existing chat, and
question for the first question of a chat. (6) GET /api/chats lists the account's own chats, newest first (id, title,
updated_at, number of questions); GET /api/chats/{id} gives one of its own chats with every question and the answer
as it was shown; someone else's: 404; not logged in: 401. (7) The daily limit (plans) counts every question, in a chat
or not. (8) The research page shows "My chats" for an account (a new chat, or an earlier one continued) and keeps the
page-only list for a visitor. /api/history stays as it is (Yasser's, 2026-11-12).

2026-11-14 - Admin pages: the accounts and one account's details (part 2 of docs/PLAN_2026-11-13.md, Joe; Dr. Salloum's
request 4). Written before the code. (1) GET /api/admin/users lists EVERY account (administrators and visitors'
accounts), each with: email, role, plan, active, locked until, signed up (created_at), last login, number of logins,
last activity, number of questions; never the password hash. The figures are counted the same way as Yasser's PDF
exports (app/exports.py summaries: the user log for a visitor's account, the admin log for an administrator, query_log
for the questions), so the page and the PDF always agree. (2) GET /api/admin/users/{id} gives one account: the same
details, its questions (newest first: id, date, status, question, chat), its chats (as GET /api/chats gives them) and
its log (the user log for a visitor's account; for an administrator, the admin log rows that administrator made).
Unknown account: 404. (3) Administrators only (a 'user': 403; not logged in: 401). (4) Reading one account's details
is reading someone's data, so it is written to the admin log (action "GET /api/admin/users/{id}", with the account),
like the exports. (5) The Accounts page (frontend/src/admin/Users.jsx, restyled by Edwin; changed with Joe's OK, Edwin
told) shows the list, a Free/Paid switch for visitors' accounts, the two daily limits and the follow-ups switch; a click
on an account opens its details page (UserDetail.jsx) with its questions, chats, log and the PDF button.

2026-11-14 - Admin pages: every question asked, and the admin log (part 2 of docs/PLAN_2026-11-13.md, Joe; Dr. Salloum's
requests 3 and 6). Written before the code. (1) GET /api/admin/all-questions lists every question asked on the site
(visitors without an account, visitors' accounts, administrators), newest first, 100 per page (?page=1, 2...; the
answer gives the total): id, date, status, question, who (the account's email and id, or none for a visitor) and chat.
(2) Filters, which can be combined: ?status= one of the statuses (ANSWERED, LOW_CONFIDENCE, NOT_SUPPORTED, ERROR,
WELCOME); ?who=visitors (no account) or ?who=<account id>; ?q= a piece of text in the question (case ignored). An
unknown status or a bad who: 400. (3) GET /api/admin/all-questions/{id}: one question with its reason and the answer
as it was shown (details.shown); unknown: 404. (4) The admin log page shows GET /api/admin/log (Yasser) with its CSV
download. (5) Administrators only (a 'user': 403; not logged in: 401). Reading these lists is not written to the admin
log (they are the site's own questions, like the Abstentions page); one account's details and the exports still are.

2026-11-15 - Paying for the paid plan, in Stripe TEST mode (Edwin; Edwin's decision, after Joe's free/paid plans of
14 Nov). Written before the code. Replaces "no real payment, an administrator switches an account to paid" as the only
way: the administrator's switch stays. (1) **Test mode only**: no real money moves. The server accepts only a Stripe
test key: a secret key sk_test_... or a restricted key rk_test_... (added 2026-11-16, before the code: Edwin's key is a
restricted one, which can only do what it is allowed); a live key (sk_live_... or rk_live_...) is refused at start-up
and payments stay off. Stripe's test card
4242 4242 4242 4242 pays. (2) **Off unless set up**: STRIPE_SECRET_KEY and STRIPE_PRICE_ID (a monthly price made in
the Stripe dashboard) in the environment; without them the /api/billing routes answer 404 and the pricing page says
payments are not set up. STRIPE_WEBHOOK_SECRET is optional (see 5). (3) **Choosing the plan**: a public page /pricing
compares Free and Paid (the daily limits come from the settings, the price label from PAID_PRICE_LABEL). A visitor is
sent to sign up first; an administrator has no plan (no limit); a 'user' account on the free plan gets "Upgrade".
(4) **Paying**: POST /api/billing/checkout (a logged-in 'user' on the free plan, CSRF) creates a Stripe Checkout
session (subscription, our price, the account id as client_reference_id) and returns its address; the browser goes
to Stripe's own page, so card numbers never reach our server and nothing about the card is stored. Back on
/pricing?session_id=..., POST /api/billing/confirm asks Stripe for that session: only if it is complete and paid AND
was made for the account that is logged in, the account becomes paid. An administrator account, a paid account, or
another account's session: refused (400/403), nothing changes. (5) **Webhook** (when STRIPE_WEBHOOK_SECRET is set):
POST /api/billing/webhook checks Stripe's signature (a bad or missing signature: 400, nothing changes);
checkout.session.completed does the same as (4); customer.subscription.deleted makes the account free again. The same
event twice changes nothing the second time. (6) **Cancelling**: POST /api/billing/cancel (the paid account itself)
cancels the subscription at Stripe and makes the account free at once. (7) **Kept**: only Stripe's customer id and
subscription id on the account (users.stripe_customer_id, users.stripe_subscription_id), to cancel later; no card
data, no amount. Every change is a plan_change row in the user log, with "by": "stripe" (or the administrator's
email, as before). (8) An administrator switching an account back to free does not cancel its Stripe subscription
(test mode: no money); the Accounts page shows the switch as before. Terms and Privacy say all of this. Files of
others changed, told: app/api.py, app/db.py (two columns), frontend router and pages (Joe).

2026-11-19 - Forgot password by email, and error messages that reveal nothing (Edwin; on a branch for Yasser's
opinion first). Written before the code. Replaces "an administrator resets it for you" on /forgot for 'user'
accounts. (1) **Asking**: POST /api/password/forgot {email} (CSRF) ALWAYS answers the same text, whether the email
has an account or not ("If an account exists for this email, we have sent a link..."), so nobody can learn who has
an account. The email goes out in the background, so the answer takes the same time either way. A link is sent only
for an active 'user' account; administrators keep their reset by another administrator (Accounts page, FR12) and
get no email. At most 5 asks per address (IP) in 15 minutes (then 429), and at most one email per account in
2 minutes (the extra asks are silently ignored: no mail bombing). (2) **The link**: PUBLIC_URL/reset?token=... with a
random token (32 bytes); the database keeps only its SHA-256 hash (table password_resets), so a stolen database
gives no working link. Valid 30 minutes, once. The link uses PUBLIC_URL from the environment, never the Host header
of the request (an attacker could otherwise make us email a link to their own site). (3) **Resetting**:
POST /api/password/reset {token, password} (CSRF): the same password rule as sign-up (10 characters); a wrong,
used or expired token, or a disabled account, gives ONE message ("This link is not valid any more. Ask for a new
one."). On success: the new bcrypt hash, the account unlocked (failed logins 0), every reset token of the account
deleted, a password_reset row in the user log; the user then logs in. The reset page removes the token from the
address bar and sends no Referer. (4) **Email**: through Resend's HTTPS API when RESEND_API_KEY and MAIL_FROM are
set (Railway blocks SMTP). Without them, locally, the link is printed in the server's console (for testing); with
HTTPS_ONLY=1 (online) it is never printed, only "email not set up". (5) **Error messages**: no answer of the server
shows a stack trace, an SQL error, a file path or the values that were sent: an unexpected error gives HTTP 500 and
"Something went wrong on our side. Please try again."; a badly formed request gives 422 and "Some fields are missing
or not valid." (FastAPI's default 422 echoes the values sent back, a password included). Known limit: logging in on
another device is not ended by a reset (the session is a signed cookie, kept up to 8 hours). (6) **Pages**: the
React app shows its own "page not found" page (not a jump to the home page) and a "something went wrong" page if a
page crashes, with no technical detail. Files of others changed, told: app/api.py, app/main.py, app/db.py (one
table), frontend router and Login.jsx (Joe).

2026-11-20 - Emails from verdicta.team@gmail.com: verification code, forgot password, notifications, contact form
(Edwin; the team's Gmail account, made by Edwin). Written before the code. Replaces "Resend + our own domain" of
2026-11-19 (4): no domain is needed. (1) **Sending**: through the Gmail API over HTTPS (Railway blocks SMTP), with
the account's OAuth refresh token (GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN; made once with
scripts/gmail_token.py); on a laptop, SMTP with a Gmail app password also works (SMTP_USER, SMTP_PASSWORD). Without
either: printed in the console locally, never online (as before). Sending never blocks or breaks a request: it runs
after the answer, and a failure is only written to the server's log. (2) **Verification code**: a new account made
with a password gets a 6-digit code by email; valid 15 minutes, 5 wrong tries then a new code is needed, a new code
at most once a minute, and at most 5 codes per account in 24 hours, the sign-up's code included (added
2026-11-20 before the code, after Yasser's review: a new code every minute allowed about 7,200 guesses a day); only an
HMAC of the code is stored. Until it is verified, the account may ask one question
(like a visitor) and may not buy the paid plan; everything else works. Google accounts are verified (Google checked
the address); administrators are verified. Accounts made before this rule are verified. (3) **Notifications**, to
the account's own address only: welcome (once verified), password changed (after a reset), plan changed (paid or
free, by Stripe or an administrator), account disabled or enabled by an administrator. No marketing, no question
content in an email. (4) **Contact form**: each message is still saved (as before) and is also emailed to the
CONTACT_EMAIL addresses and verdicta.team@gmail.com, with Reply-To the visitor's address; the visitor gets no
automatic email (otherwise anyone could make us email a stranger). (5) **Design**: one template in the site's look
(dark header with the logo, white card, gold button, a box for a code, the team's signature, the "not legal advice"
footer), with a plain-text copy; everything a user typed is escaped. (6) The tests run with verification off
(tests/conftest.py), except the tests of this rule, so the other tests keep their accounts unchanged.
Files of others changed, told: app/api.py, app/api_admin.py, app/db.py (a column, a table, the log events), app/config.py,
app/logs.py, the frontend router, Login.jsx and Chat.jsx.

2026-11-20 - Page previews for administrators (Edwin, on request). Written before the code. An admin page "Previews"
(/admin/previews) shows the loading screen (and plays it again on a button), the small loader used inside pages, the
three error pages of the React app (page not found, page crashed, server unreachable), and the server's own 401 and
403 pages; a button really crashes the page to show the crash page at work. The 401 and 403 pages come from
GET /admin-preview/401 and /admin-preview/403, which answer an administrator only (others: the real refusal) and change
nothing. Nothing else changes: the pages shown are the real ones, in the chosen appearance. Files of others changed,
told: app/main.py (the preview address), the frontend router and the admin menu (Joe).
2026-11-20 - Feedback on an answer (Edwin; from CedarPay's reviews, 1 of 7 features). Written before the code.
(1) Under each answer (not an ERROR), "Was this answer helpful?" with yes / no; after "no", an optional reason (wrong
case or citation, missed the Court's holding, incomplete, it should have answered, other) and an optional comment of
at most 500 characters. (2) Only the person who got the answer may rate it: an account its own answers, a visitor the
answers of its browser session (the session remembers its last 20 answer ids; nothing about the visitor is stored).
Someone else's answer: 404. One rating per answer: rating again changes it. (3) Kept in answer_feedback with the
answer's id and the account (none for a visitor); an answer deleted deletes its rating. (4) The admin page "Feedback"
shows the counts (helpful, not helpful, by reason) and the latest ratings with the question, the answer's status and
the comment, newest first. (5) The ratings are not used by the system itself (no learning, no change of answers): they
are read by the team, to find answers to look at. Privacy page says so. Files of others changed, told: app/api.py (the
session remembers a visitor's answers), app/db.py (one table), frontend router and admin menu (Joe).

2026-11-20 - My account (Edwin; from CedarPay's profile, change password and delete account, 2 of 7). Written before
the code. (1) A page /account for a logged-in 'user' account: its email, verified or not, member since, the plan and the
questions left today. (2) Change password: the current password and a new one (10 characters at least). A wrong
current password counts as a failed login (5 lock the account for 15 minutes, SR36), so the page cannot be used to
guess. On success: a password_changed row in the user log and a notice email. An account made with Google has no
password it knows: it uses "Forgot password?" to set one. (3) Delete my account: confirmed with the password, or, for
an account made with Google, by typing its email address. It deletes the account, its questions and their answers,
its chats, ratings, codes, reset links and its user log; a paid plan's Stripe test subscription is cancelled first;
a last email confirms it; the session ends. FR28 (every question logged) does not hold for a deleted account's
questions: the privacy page promises that deleting removes them. (4) Administrators have no /account page: another
administrator manages their account. Files of others changed, told: app/main.py (the router), app/db.py (the log's
list of events), app/logs.py, the frontend router and the header (Joe, Yasser).

2026-11-20 - An answer as a PDF (Edwin; from CedarPay's printable receipts, 3 of 7). Written before the code.
(1) "Download PDF" under an answer gives a one-page (or more) research note: the question, the date, the answer's
status and what it means, each verified sentence with its citation, then "Sources": for each citation the case, the
citation, which opinion (majority, concurrence or dissent) and the exact words quoted from it; the coverage line and
"a research aid, not legal advice". (2) It is made from the answer exactly as it was shown (saved in query_log), never
asked again: no model call, no new search. (3) Only the person who got the answer may download it (the same rule as
the feedback: an account its own answers, a visitor its session's last 20); someone else's: 404. An ERROR or a
greeting has no PDF (400). (4) Nothing is kept: the PDF is made on request. Files of others changed, told: none
(a new route in Edwin's api_site.py, a new module; the button in Edwin's Answer.jsx).

2026-11-20 - A guided tour of the research page (Edwin; from CedarPay's tutorial, 4 of 7; for NFR9 usability).
Written before the code. On the first visit of the research page in a browser, a short tour highlights, one at a time:
the question box, the example questions, "My questions", Settings, and ends with how to read an answer (the status
badges, the gold citation that opens the exact passage, PDF and feedback). Next / Back / Skip, Escape closes it; a
step whose part is not on the screen (a phone's closed sidebar) is skipped. Seen once per browser (localStorage); "Take
the tour" in Settings shows it again. Only on the page: nothing is sent to the server or kept about the visitor.
Files of others changed, told: the frontend router (Joe).

2026-11-20 - Announcements (Edwin; from CedarPay's announcement system, 5 of 7). Written before the code. (1) On the
admin page "Announcements" an administrator writes a short message (at most 300 characters, plain text), chooses
"information" or "warning", and when it ends (and, if not now, when it starts); the end must come after the start and
at most 30 days ahead. (2) A banner shows the messages that are active now (at most 3, newest first) at the top of
every page, for everyone; a visitor may close a message, and it stays closed in that browser (localStorage). (3) The
admin page lists them (active, coming, ended) and deletes one; every change is in the admin log (as every
/api/admin change). (4) GET /api/announcements is public and gives only the active messages. Files of others changed,
told: app/db.py (one table), the frontend router and the admin menu (Joe).

2026-11-20 - Saved answers, bookmarks (Edwin; from CedarPay's saved beneficiaries, 6 of 7). Written before the code.
(1) A logged-in account may save one of its own answers ("Save" under the answer; "Saved" to remove it); at most 200
saved answers. Visitors cannot (their answers live only in the browser session); someone else's answer: 404.
(2) The page "Saved answers" (/saved) lists them, newest saved first, and opens each one as it was shown (the saved
answer: no model call), with its citations and passages. (3) GET /api/answers/{id} gives an account's own saved-or-not
answer as it was shown (the same rule as the PDF). (4) Saved answers are deleted with the answer or the account.
Files of others changed, told: app/db.py (one table), Chat.jsx (which answers are saved), the frontend router (Joe).
Changed 2026-12-30 (Edwin), written before the code: the saved answers open INSIDE the research page, where the
user asks questions, not as an information page next to Privacy and Terms. "★ Saved answers" in the chat sidebar
shows the list in the chat's main area (/research?view=saved) with "← Back to the chat", which returns to the chat
as it was (the same questions, nothing reloaded); the question box is hidden while the list is shown. /saved
redirects there, so older links keep working. The list, the opening of an answer and "★ Saved" to remove it are
unchanged (rules 1-4). Files of others changed, told: Chat.jsx and the frontend router (Joe).
The same for My account (2026-12-30, Edwin, written before the code): "My account" (header and chat sidebar)
opens the account's details, password change and deletion in the chat's main area (/research?view=account) with
"← Back to the chat"; /account redirects there. What the account section does is unchanged (2026-11-20 rules); after
a deletion the user still lands on the home page, logged out. Files of others changed, told: Chat.jsx, main.jsx (Joe).

2026-11-20 - In-app notifications (Edwin; from CedarPay's notifications, 7 of 7). Written before the code. (1) A bell in
the header for a logged-in account, with the number of unread notices; opening it shows the latest 20 (newest first)
and marks them all read. (2) A notice is written for the same events as the emails of 2026-11-20: welcome (email
verified), password changed (reset or account page), plan changed (Stripe or an administrator), account disabled or
enabled by an administrator; each with a short text and, when useful, a link inside the site. (3) Only the account's
own notices; a visitor has none (401). At most 50 kept per account (the oldest go first); deleted with the account.
(4) The page asks for new notices when it opens and every minute while it is in front. Files of others changed,
told: app/db.py (one table), app/api.py, app/api_admin.py (the events), the header in main.jsx (Joe).

2026-11-21 - Passage summaries (Edwin; after "summurize the first passage" was answered about another case on the live
site). Written before the code; the measurement rule is in EVALUATION.md ("Passage summaries"). (1) In a chat, a
message about the passages of the last answer ("summarize the first passage", "explain passage 3", "summarise all the
passages") is answered from those passages only: no new search, the same verifier, citations only to the requested
passages. (2) With no earlier answer, or a passage the last answer did not have, a fixed text of ours explains how to
ask (no search, no model call, not counted as a question). (3) Off until the measurement holds (setting
passage_summaries); while off, a passage request gets the fixed text pointing to the passages under the answer.
Files of others changed, told: app/api.py (the chat's last answer is given to the pipeline; Joe).

2026-11-21 - Citation-map rows of skipped copies (Yasser; after Edwin found 2,011 of our 3,639 opinions with no
citation-map row, e.g. the Shelby County majority). Written before the code. CourtListener often stores one opinion
twice (e.g. Harvard XML and HTML with citations); step 1.8 keeps one copy and skips the others, but its citation
finder mostly ran on the HTML copy, so the map rows hang on the copy we skipped (947 citing opinions of the map are
not in our table, 940 of them belong to one of our decisions; Shelby: our 9515886 has none, its skipped copy 931614
has them). Rule: (1) the rows of a skipped copy are given to OUR opinion of the same decision with the same text
(the loader's own test: 5-word sequences, Jaccard >= 0.6; the closest if several); (2) if the copy is a combined text
(majority + separate opinions), to each of our opinions it contains (80% of their 5-word sequences); (3) if the copy
is one part of a combined text we kept, to that text; (4) otherwise to nobody, and it is counted in the report: no
guess. Only citation_map changes (rows added, none removed, a row already there is not added twice); no re-index.
Dry run by default (counts per rule, Shelby shown), --apply to write; the report is saved (ingestion_reports).
Result (2026-11-21, Yasser's database, --apply after the dry run gave the same numbers): 947 skipped copies in the
map; 483 given to 1 opinion, 457 combined copies given to each opinion they contain, 7 copies of decisions we do not
have (counted, given to nobody); 54,852 rows added; our opinions without any row 2,011 -> 495; the Shelby County
majority 0 -> 51 rows. Rule 2 is at the decision level: a citation made in a combined copy's dissent is also given to
the majority it contains (for the checker: "cited by this decision"), never to another decision.

2026-11-21 - Case names ending in "Revisions: <date>" (Yasser; Edwin's note, seen in the answer PDFs: "SEC v.
Jarkesy Revisions: 6/27/24"). Written before the code. Read-only check on Yasser's database: 7 of 2,415 names end
with " Revisions: M/D/YY" (2024 slip opinions: NRA v. Vullo, Garland v. Cargill, Chiaverini, Rahimi, Jarkesy, Ohio
v. EPA, Purdue Pharma); "School District No. 92" and the long official names are real and stay. Rule: (1) a case
name loses a trailing "Revisions: <date>" (or "Revision:"), and nothing else; (2) the loader cleans names when it
loads them; (3) scripts/fix_case_names repairs a loaded database: dry run lists each change, --apply writes it,
in decisions.case_name only. No re-index: the page and the model read the name from decisions at each question;
only the 7 decisions' stored embeddings were computed with the old name (until the next re-index). The site is
restarted after --apply (the citation index keeps the names in memory).
Result (2026-11-21, Yasser's database): the dry run listed exactly the 7 names, each losing only its "Revisions:
<date>"; --apply changed those 7 of 2,415 (report saved in ingestion_reports, kind case_names).

2026-11-21 - Edit, versions, copy and a navigator in the chat (Edwin, on request, like the screenshots he sent).
Written before the code. (1) Under each question the user wrote: copy, and edit. Editing sends the new wording as a
NEW question, answered by the pipeline like any other (it counts toward the limits; nothing earlier is changed or
deleted, FR28 keeps every row). The old and new wordings are versions of the same place in the chat: "< 1 / 2 >"
switches between them, and each version shows its own answer and the questions asked after it (a tree: every
question has a parent, the answer it followed; versions share a parent). (2) For an account, the parent is saved
with the question (query_log details), only a question of the same chat may be a parent (404 otherwise, before the
model), and reopening a chat shows every version; a chat saved before this has no parents and reads as one line. A
visitor's versions live only in the page, like the rest of a visitor's questions. (3) A passage request ("summarise
the first passage") uses the parent's answer, the one on screen, not the chat's newest row. Follow-ups (off) still
read the chat in order: noted, to change when they are switched on. (4) Under each answer: copy (the shown sentences
and their citations as plain text). (5) On the right of the conversation, one mark per question on screen, the one in
view highlighted, click to go there; a round button to go back to the bottom when the page is scrolled up. Files of
others changed, told: app/api.py and app/db.py (the parent), pages/Chat.jsx and research.css (Joe).

2026-11-21 - Pinned chats (Edwin, on request). Written before the code. (1) In "My chats", an account can pin a chat:
pinned chats come first, under "Pinned", the most recently pinned on top; the others follow as before (most recent
activity first). Unpinning puts the chat back among the others. (2) Asking in a pinned chat keeps it pinned and in its
place. (3) Only the account's own chats (404 otherwise), at most 10 pinned at once (409 for an 11th: unpin one first).
(4) The time of pinning is kept with the chat (chats.pinned_at, added at start-up like the other new columns), and a
deleted account's chats go with it. Files of others changed, told: app/db.py, app/api.py, pages/Chat.jsx (Joe).

2026-12-29 - Adding a decision from the admin Corpus page (Yasser, the supervisor's request). Written before the code.
(1) The Corpus page gets "Add a decision": case name, date filed, citation (optional, e.g. "602 U.S. 1"), docket
number and source link (optional), licence (required, SR11; filled with "Public domain (opinion of the U.S. Supreme
Court)"), and one or more opinions, each with its type (majority, plurality, unanimous, concurring, concurring in part,
dissenting, opinion), its author (optional) and its text. The text is pasted, or read from a .txt or .pdf file the admin
chooses: the file is only read and shown in the box, so the admin checks the text before adding. (2) Refused before
anything is written (400, with the reason): a missing name, date, licence or text; a date that is not a date or is in
the future; an opinion under 50 words; a citation eyecite cannot read. Refused with 409: a citation that is already
one of our decisions, or the same case name on the same date. (3) Ids: an added decision and its opinions get ids from
900,000,000 up (CourtListener's are far lower), so they never clash with the bulk data and are recognised as added.
(4) Indexing, the same way as the re-index but for this decision only: text cleaned (chunking.clean), cut with the
current chunk size, each passage embedded with bge-small after its header (case, year, opinion, section) and stored in
chunks with its vector (pgvector). The citation goes into decisions.citations and into the citation table, so the
lookup and the verifier's check 3 find it IN OUR CORPUS; if CourtListener's table already has that citation for another
cluster, that cluster is linked to the new decision (cluster_alias) instead. One transaction: all or nothing.
(5) Then, in a background job shown on the Overview, the search index is reloaded (BM25 is rebuilt, about 20 s; the
index_meta counts are updated). (6) Only an added decision can be removed (with its opinions, passages, citation rows
and links), followed by the same reload; the bulk corpus is not edited one decision at a time. (7) No evaluation is
started: the test questions are about the bulk corpus (2,415 decisions, 2000-2024), and every saved run and number in
the report is about that corpus. A decision outside 2000-2024 is accepted and marked "outside the evaluated scope" on the
page. Each addition and removal is saved in ingestion_reports (kinds "added" and "removed") and in the admin log.
Files of others changed, told: app/api_admin.py and frontend/src/admin/Corpus.jsx (Joe).
