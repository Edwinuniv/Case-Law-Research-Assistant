# Verdicta — Case-law Research Assistant (ESIB P4)

Answers legal research questions from U.S. Supreme Court opinions (2000–2024, CourtListener bulk
data), links every sentence to its passage, never shows an unverified citation, and answers
"Not supported by the retrieved opinions" when the opinions do not answer.

Team: Yasser Hajj Youssef, Edwin Mouawad, Joe Bou Karam · Supervisor: Georges Salloum.
Build guide: docs/Verdicta_Build_Guide.pdf · Requirements: docs/Requirements_Document_P4.docx.

## Run locally
    docker compose up -d                       # PostgreSQL + pgvector
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env                       # then fill in the keys
    python -m pytest -q                        # uses the TEST database
    uvicorn app.main:app --reload              # http://127.0.0.1:8000  (admin: /admin; build React first, below)

## React front end (the website's pages)
Needs Node.js 22 (in WSL: `curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs`).

    cd frontend
    npm install                                # once (about 50 MB, into frontend/node_modules)
    npm run build                              # writes frontend/dist; uvicorn serves it at http://127.0.0.1:8000
    npm run dev                                # while changing the React code: http://127.0.0.1:5173 (uvicorn must run too)

The landing page is http://127.0.0.1:8000 and the research (chat) page http://127.0.0.1:8000/research; neither needs an account.
Without an account, a visitor gets ONE question per browser session (the example questions are always answered);
after it, the page asks them to log in or sign up.
An account is on the free plan (10 questions a day) or the paid plan (100 a day; no real payment): an administrator
switches it (POST /api/admin/users/{id}/plan) and changes the two limits (POST /api/admin/limits). A day starts at
midnight, Beirut time. Administrators have no daily limit.
A logged-in account keeps its chats ("My chats" on the research page; GET /api/chats). Follow-up questions read the
chat only when an administrator switches them on (POST /api/admin/follow-ups {"on": true}); they are off by default
until the follow-up measurement in EVALUATION.md is done.
The admin page "Accounts" (http://127.0.0.1:8000/admin/users) lists every account with its details (sign-up, last
login, logins, last activity, plan, questions), switches plans, sets the daily limits and the follow-ups; a click on an
account opens its questions, chats and log.
"All questions" (http://127.0.0.1:8000/admin/all-questions) lists every question asked on the site, with filters;
"Admin log" (http://127.0.0.1:8000/admin/log) shows everything the administrators did, downloadable as CSV.
A visitor may create an account ("Sign up" on the landing page, http://127.0.0.1:8000/signup) to keep their questions:
after sign-up the research page opens, and "My questions" shows the account's own questions again at the next login.
The administrator logs in at http://127.0.0.1:8000/login and lands on the admin pages (http://127.0.0.1:8000/admin);
a visitor's account lands on the research page and cannot open the admin pages. An administrator moves between the two with
"Open the chat" (under the admin menu) and "Admin pages" (in the chat's sidebar). Run `npm run build` again after each
`git pull` that changes frontend/, then restart uvicorn. Administrator accounts are made with `python -m scripts.seed --admin`
(ADMIN_EMAIL and ADMIN_PASSWORD in .env) or on the admin page "Accounts"; sign-up only ever makes a visitor's account.
Every account has an activity log (sign-up, logins, logouts, questions, refusals) and every administrator action is
written to the admin log; administrators read them at `/api/admin/users/{id}/log` and `/api/admin/log`, and add
`?format=csv` to download them as a file (the admin pages show them). PDF exports: on the admin page "Accounts",
"Download all accounts as PDF" (`/api/admin/users/pdf`) and a "PDF" link per account (`/api/admin/users/{id}/pdf`:
details, log and questions). They use ReportLab, so run `pip install -r requirements.txt` again after pulling.

The footer links to four information pages: /privacy, /terms, /sources and /contact. The Contact page shows the
addresses in `CONTACT_EMAIL`, separated by commas so the whole team receives the mail (.env, and the Railway variables online) and has a form; messages are read and deleted on
the admin page "Messages". The privacy page describes what the site really collects: change it if the code changes that.

The research page answers one question per message (no follow-up questions, as the instructor asked). A greeting or
"what can you do" gets a short welcome message (what Verdicta does, its coverage, example questions) instead of
"not supported": it is our fixed text, with no search and no model call.

Previews: the admin page "Previews" shows the loading screen (and plays it again), the small loader, the three error
pages of the site and the server's 401/403 pages, in the chosen appearance; a button crashes the page on purpose.
My account (a logged-in user account; "My account" in the header or the chat sidebar): details and plan, change
password, delete the account with its questions, chats and ratings (a paid test subscription is cancelled first). It
opens inside the research page (/research?view=account) with "← Back to the chat"; /account redirects there.

Notifications: a bell in the header (user accounts) counts unread notices (welcome, password changed, plan changed,
account disabled or enabled) and shows the latest 20; opening it marks them read.

Saved answers: a logged-in account keeps an answer with "☆ Save" and finds it with "★ Saved answers" in the chat
sidebar: the list opens inside the research page (/research?view=saved; /saved redirects there), each answer as it was
shown, with its citations and passages; "← Back to the chat" returns to the chat as it was. At most 200.

Announcements: on the admin page "Announcements", a short message (information or warning, at most 300 characters,
up to 30 days) shown as a banner at the top of every page until it ends; visitors can close it.

Guided tour: the first visit of the research page shows a short tour (question box, examples, My questions, Settings,
how to read an answer); Settings > "Take the tour" shows it again.

PDF: "⤓ PDF" under an answer downloads it as a research note (question, verified sentences, citations and the exact
quotes); made from the saved answer, only for the person who got it.

Feedback: under each answer, "Was this answer helpful?" (yes, or no with a reason and a comment); administrators
read the ratings on the admin page "Feedback". Only the person who got an answer can rate it.

Appearance: the round Settings button at the bottom left of every page switches the whole site between dark (the
default, as designed) and light. The choice is kept in the browser (localStorage) and applies to every page;
nothing is sent to the server.

### Paid plan with Stripe (test mode, no real money)
The page /pricing compares Free and Paid; a free account upgrades on Stripe's own payment page. Only Stripe **test**
keys are accepted. To switch it on:
1. Create a free account at stripe.com and stay in **Test mode**.
2. Products > Add product "Verdicta Paid" with a monthly price; copy its price id (`price_...`).
3. Developers > API keys: copy the secret key (`sk_test_...`), or create a restricted key (`rk_test_...`) with
   Checkout Sessions and Subscriptions set to Write (safer: it can do nothing else).
4. In `.env` (and the Railway variables online): `STRIPE_SECRET_KEY`, `STRIPE_PRICE_ID`, optionally `PAID_PRICE_LABEL`.
   Run `pip install -r requirements.txt` again (stripe), then restart uvicorn.
5. Stripe chooses the payment methods its page shows (it showed Cash App Pay and US bank for a US account). To offer
   only the card: Settings > Payment methods (in test mode) and turn the others off. The code cannot do this: Stripe
   refuses `payment_method_types` now.
6. Pay with the test card 4242 4242 4242 4242, any future date, any CVC. Back on /pricing the server asks Stripe
   whether the payment is complete, then the account is paid.
7. Optional, online: Developers > Webhooks > add the endpoint `https://<site>/api/billing/webhook` with the events
   `checkout.session.completed` and `customer.subscription.deleted`, and put its signing secret in
   `STRIPE_WEBHOOK_SECRET`. Locally the webhook is not needed.

## Deploy (week 6)
The `Dockerfile` builds the website (it downloads the embedding model and the reranker while
building). On Railway: a pgvector database + this repo as a service, with the `.env` variables
(plus `HTTPS_ONLY=1`; with it the site refuses to start if `SESSION_SECRET` is still the default), then `DATABASE_URL="postgresql://...public url..." python -m scripts.seed --all` from a laptop.

### Replacing the passages (a re-index, e.g. Yasser's chunks dump)
Replace only the `chunks` table, then **restart the web service**: the keyword search (BM25) is built when the site
starts and is cached while the number of passages and the index settings stay the same, so without a restart the
site keeps searching the old passages. Locally, also delete `data/work/bm25.*` (rebuilt at the next start, about 20 s).

    psql "$DATABASE_URL" -c "TRUNCATE chunks;"
    pg_restore -d "$DATABASE_URL" --data-only --single-transaction chunks_119.dump

After a change of case names (`python -m scripts.fix_case_names --apply`) restart too: the citation index keeps the
names in memory. Saved demo answers point to passages: make them again afterwards (`scripts.make_demo_answers`).

### Adding a decision (admin, Corpus page; Yasser, 2026-12-29)
Admin > Corpus & citations > **Add a decision**: case name, date filed, citation (optional), licence, and one or more
opinions (type, author, text pasted or read from a `.txt`/`.pdf` file into the box, to be checked first). The server cuts
the text into passages with the current chunk size, embeds them with bge-small into pgvector, records the citation (the
lookup then says IN OUR CORPUS), and reloads the search in a job shown on the Overview (about 20 s, no restart needed).
Only an added decision (id from 900,000,000 up) has a **Remove** button. No evaluation is started: the saved runs and
the report's numbers are about the bulk corpus (2,415 decisions, 2000-2024).

### In the chat (Edwin, 2026-11-21)
Under each question: copy, and edit (the new wording is sent as a new question; "< 1 / 2 >" switches between the
versions, each with its own answer). Under each answer: copy (the sentences with their citations). On the right of a
long chat, one mark per question (click to go there) and a button back to the bottom. In "My chats", pin a chat to
keep it at the top (at most 10).

### Settings switched from the command line
Two features are switched on by a setting, only after their measurement passed (EVALUATION.md). Online:
`railway run python -c "..."`; the site reads the settings at each question, no restart needed.

    python -c "from app import db; db.set_setting('prompt_version', 'v2')"        # fuller answers (answer v2; 'v1' undoes)
    python -c "from app import db; db.set_setting('passage_summaries', True)"     # "summarise the first passage" (False undoes)

While `passage_summaries` is off, such a request gets a fixed line pointing to the passages under the answer (never
an answer about another case).

### Sign in with Google (optional)
1. Google Cloud console > APIs & Services > OAuth consent screen: app name Verdicta, user type External, your email.
2. Credentials > Create credentials > OAuth client ID > Web application. Authorised JavaScript origins:
   `https://case-law-research-assistant-production.up.railway.app` and `http://localhost:8000` (no redirect URI needed).
3. Put the client id in `GOOGLE_CLIENT_ID` (in `.env` locally, in the Railway variables online) and restart.
   No client secret is used. Without the variable the button is hidden. Google works for user accounts only:
   administrators always log in with their password.

### Emails from verdicta.team@gmail.com
The site emails: the 6-digit code that verifies a new account, the forgot-password link, notices (welcome, password
changed, plan changed, account disabled/enabled) and every contact message to the team (CONTACT_EMAIL addresses and
verdicta.team@gmail.com, "reply" goes to the visitor). Set `PUBLIC_URL` to the site's own address (online:
`https://case-law-research-assistant-production.up.railway.app`): links and the logo in the emails use it.
**Online (Railway blocks SMTP): the Gmail API**, once:
1. Google Cloud console, the project of "Sign in with Google": APIs & Services > Library > enable **Gmail API**.
2. OAuth consent screen: add the scope `.../auth/gmail.send`; Audience: **Publish app** ("In production"), otherwise
   the token stops working after 7 days. Google shows "unverified app" once, to us only: continue.
3. Credentials > Create credentials > OAuth client ID > **Desktop app**. Put its id and secret in `.env` as
   `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET`.
4. `python -m scripts.gmail_token`, open the printed address, sign in **as verdicta.team@gmail.com**, allow; copy the
   printed `GMAIL_REFRESH_TOKEN=...` into `.env`.
5. On Railway, add the same three variables (and `PUBLIC_URL`), then redeploy.
**On a laptop, simpler:** a Gmail app password (Google account > Security > 2-Step Verification > App passwords) in
`SMTP_USER=verdicta.team@gmail.com` and `SMTP_PASSWORD`. With neither, emails are printed in the uvicorn console
locally (to test) and never online. `EMAIL_VERIFICATION=0` turns the verification code off (default on).

## Build the data (week 1-2)
    python -m scripts.filter_dockets
    python -m scripts.filter_clusters
    curl -sS https://storage.courtlistener.com/bulk-data/opinions-2024-12-31.csv.bz2 | lbzip2 -dc | python -m scripts.filter_opinions -
    python -m scripts.scope_decisions              # calibration table, then --min-words N
    python -m scripts.filter_citations
    python -m scripts.filter_citation_map
    python -m scripts.seed --all               # loads everything into DATABASE_URL
    python -m scripts.remap_citation_map       # map rows of skipped opinion copies -> our opinions (dry run; --apply)

## Useful commands
    python -m scripts.check_citation "603 U.S. 593"
    python -m scripts.find_case "loper"
    python -m scripts.merge_duplicates         # copies of one decision (dry run; --apply merges)
    python -m scripts.fix_ligatures            # lost fi/fl letters in PDF texts (dry run; --apply repairs)
    python -m scripts.fix_line_breaks          # words broken at a line end, page markers *490 (dry run; --apply)
    python -m scripts.check_scope              # decisions that may not be SCOTUS 2000-2024 (read-only)
    python -m scripts.remove_out_of_scope      # remove the ones listed in app/scope.py (dry run; --apply)
    python -m scripts.fix_case_names           # names ending in 'Revisions: 6/27/24' (dry run; --apply), then restart
    python -m scripts.find_quote "Bruen" "historical tradition"   # exact sentences for a gold_quote
    python -m scripts.check_questions eval/questions_yasser.jsonl # check a questions file before committing
    python -m scripts.check_followups          # check eval/followups.jsonl (follow-up pairs, eval/FOLLOWUPS.md)
    python -m scripts.ask "Did the Supreme Court overrule Chevron deference?"
    python -m scripts.chat                     # a chat in the terminal: follow-up questions (answer v2; "new", "quit")
    python -m scripts.chat_scripted eval/chats/counterman_messages.txt   # the same chat before/after a change (uses the model)
    python -m scripts.make_demo_answers        # answer the chat page's example questions once and save them (uses the model)
    python -m scripts.eval_retrieval "baseline"
    python -m scripts.eval_retrieval "eval-v1 baseline" --split test   # the numbers for the report
    python -m scripts.tune_search              # search settings on the TUNE split (EVALUATION.md)
    python -m scripts.tune_rerank              # reranker variants on the TUNE split
    python -m scripts.export_for_colab --sizes 250 350 400   # embeddings for step 3.5, on a Colab GPU
    python -m scripts.tune_chunks              # step 3.5: chunk size 250 / 350 / 400 on the TUNE split
    python -m scripts.diagnose_quotes          # why gold quotes miss the 8 passages (TUNE split; --all)
    python -m scripts.export_for_colab --model BAAI/bge-base-en-v1.5   # another model's embeddings (Colab)
    python -m scripts.tune_embeddings          # step 10.2: bge-small vs bge-base on the TUNE split
    python -m scripts.tune_case_filter "note"  # search only the case named in the question: off vs on (TUNE split)
    python -m scripts.seed --questions         # after editing eval/questions.jsonl
    python -m scripts.run_eval "note"          # all test questions; prints the TUNE split and the tau sweep
    python -m scripts.run_eval --resume RUN_ID # continue a run paused at Groq's daily limit (200,000 tokens/day)
    python -m scripts.run_eval --test RUN_ID   # the TEST split, once, after tau_abstain is chosen (EVALUATION.md)
    python -m scripts.run_followups            # the follow-up pairs (followups-v1), TUNE: metrics + the rule's verdict
    python -m scripts.run_followups --resume eval/runs/followups_tune_<date>.json   # after Groq's daily limit
    python -m scripts.run_followups --test     # the TEST pairs, once, after the decision on TUNE
    python -m scripts.run_summaries            # passage summaries (summaries-v1, 14 requests): the 4 conditions (EVALUATION.md)
    python -m scripts.run_summaries --resume   # continue after Groq's daily limit (it says how long to wait)
    python -m scripts.show_citations RUN_ID    # step 8.3: every citation shown or removed in a run (TUNE; --test once)
    python -m scripts.export_run RUN_ID NAME "which dump"   # save a run in eval/runs (after each resume: a restore erases runs)
    python -m scripts.compare_runs eval/runs/RUN.json RUN_ID   # two runs (file or database) on the TUNE questions both answered
    python -m scripts.error_analysis RUN       # why answerable TUNE questions were 'not supported' (RUN = id or eval/runs file)
    python -m scripts.reverify_run eval/runs/RUN.json   # a run's saved sentences checked again by a changed verifier (no new answers)
    python -m scripts.demo_fabricated ["question"]   # defence: a lying draft through the real verifier (no model call, no key)
    python -m scripts.import_run eval/runs/FILE.json ...   # load saved runs into DATABASE_URL (online admin pages); once per file
