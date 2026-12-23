# Evaluation

## Threshold selection rule (written 2026-10-26, before measuring)
On the TUNE split (80%), choose the tau_abstain with the best balance of abstention precision and
recall, both >= 0.80 (NFR3). If several qualify, take the one with fewest wrong answers on
unanswerable questions. Then report the TEST split (20%) once, without changing tau.
Clarification (2026-11-08, Edwin; written while run 2 is running, before its sweep is printed or looked at):
"best balance" = the highest min(precision, recall). Among the tau with both >= 0.80, take the highest
min(precision, recall); a tie goes to the fewest wrong answers on unanswerable questions, then to the
lowest tau (it answers more). If no tau has both >= 0.80, the same order is applied to all tau, and NFR3
is reported as not met, with the numbers.

## Search settings selection rule (written 2026-10-29, before measuring)
Settings tried: w_bm25 (weight of the keyword list in the fusion), w_separate (weight of passages
from concurring and dissenting opinions) and fusion_pool (candidates from each list). Measured with
`python -m scripts.tune_search` on the TUNE split only, search only (no model). Metric that decides:
quote@8 = share of answerable questions whose gold_quote is inside one of the 8 passages given to the
model (without it the model cannot answer). Tie-break: MRR@10 of the gold decision, then the setting
closest to the baseline (1.0 / 1.0 / 50). The TEST split is not looked at while choosing.

## Reranker selection rule (written 2026-10-29, before measuring)
Variants, all choosing the 8 passages given to the model with the cross-encoder reranker:
A = rerank the fused top 20 (the guide's week-10 plan), B = rerank the fused top 50,
C = rerank all passages of the top 3 decisions of the fused list (two stages: decision, then passage).
Measured with `python -m scripts.tune_rerank` on the TUNE split only (no model call). A variant
replaces the baseline only if its quote@8 is higher. Among those, the best quote@8 wins, then the
lower mean reranking time; a variant whose mean time per question is above 5 s is not chosen (SR2:
answers within 15 s, the model call needs the rest). The TEST split is not looked at.

## Chunk size selection rule (written 2026-10-29, before measuring; step 3.5, SR16)
Sizes 250, 350 and 400 words (SR16 allows 250-400). For each size the index is rebuilt and measured
with `python -m scripts.tune_chunks` on the TUNE split only, baseline search (no reranker). The best
quote@8 wins; tie-break: MRR@10, then 350 (the current size). The TEST split is not looked at.

## Embedding model selection rule (written 2026-11-05, before measuring; week 10, step 10.1)
Hypothesis (from the diagnosis in Results, TUNE split only): the passage that states the holding is
found by the keyword list but ranked low by the embedding model (bge-small-en-v1.5, 384 dimensions), so
a stronger model of the same family, bge-base-en-v1.5 (768 dimensions), will rank it higher and raise
quote@8. Expected cost: re-embedding the 72,593 chunks (Colab GPU, same cache as step 2.2), a 768-d
embedding column, and a slower question embedding on the laptop CPU.
How it is measured: same chunks (350 words), same search settings, no reranker; only the embedding model
changes; TUNE split only, search only (no model call). bge-base replaces bge-small only if ALL hold:
(1) quote@8 is higher by at least 2 questions (one question moves it by 0.04, which is noise);
(2) recall@5 is not lower; (3) MRR@10 is not lower by more than 0.02; (4) the mean time to embed one
question on the laptop CPU stays under 0.5 s (SR2: answers within 15 s). Otherwise bge-small stays and
the result is recorded here. The TEST split is not looked at while choosing; it is reported once, with
the final evaluation.

## Case-name filter selection rule (written 2026-11-06, before measuring; Edwin, metadata)
Hypothesis (the instructor: "use metadata for faster search"): when a question names a case of our
corpus ("What did the Court decide in Loper Bright Enterprises v. Raimondo?"), searching only the
passages of that decision (decisions.case_name and chunks.decision_id) finds the holding more often and
scans about 100 passages instead of all of them. Questions without a name, or whose name matches no
decision of the corpus (invented or mixed names, like the adversarial questions), use the normal search.
How it is measured: `python -m scripts.tune_case_filter` on the TUNE split only, search only (no model
call), same settings, filter off then on. Measured on: quote@8 and MRR@10 on the answerable questions,
mean search time per question, and on the adversarial and unanswerable questions how many switch the
filter on. The filter is switched on (setting case_filter) only if ALL hold:
(1) quote@8 is not lower, and no answerable question that names a case loses its gold quote;
(2) MRR@10 is not lower; (3) it never switches on for an invented or mixed case name (questions whose
must_not_appear contains the name); (4) the mean search time is not higher. If (1)-(3) hold but quote@8
and MRR@10 are unchanged, the filter is kept only for speed, and reported as such. Otherwise it stays
off and the result is recorded here. The TEST split is not looked at while choosing.

## Quote matching selection rule (written 2026-11-08, before measuring; Edwin, step 8.2)
Finding (run 2, first 38 questions, TUNE; the passages found again with the same search, no model call): of
15 quotes removed as "not found", 10 are in the cited passage and were missed by our text matching: words
broken at the end of a line in our text ("mar- riage"), the model's non-breaking hyphen (U+2011, which
NFKC turns into U+2010, not "-"), CourtListener page markers inside the text ("authority, *490 however"),
and a final full stop where the passage has a comma. The other 5 left words out ("...") or dropped a word:
those stay removed (word for word is the rule).
Change (in `verify.norm`, applied the same way to the quote and to the passage): every hyphen and dash
becomes "-"; "*123" page markers are removed; a hyphen at a line break between two letters is joined
("mar- riage" -> "marriage"); the quote's final . , ; : is ignored. Ellipses are NOT accepted.
How it is measured: run 2 is finished first with the current verifier and stays the baseline. Then the
sentences the model wrote in run 2 are checked again by the changed verifier (same drafts, same passages
found by the same search, no new answer from the model; the judge is asked only about newly kept
sentences); support scores and statuses are recomputed. TUNE split only. The change is kept only if ALL
hold: (1) the search finds the same 8 passages as in run 2 for every question (otherwise the comparison
is not the same input, and is not made); (2) every quote newly accepted is checked by hand to be in its
cited passage (0 false acceptances); (3) the false citations shown stay at 0; (4) no sentence that the
current verifier removes for another reason (checks 1 and 3-6) is kept. Then tau_abstain is chosen on TUNE
with the verifier that was kept (threshold rule above), and the TEST split is reported once with it.
Both verifiers' TUNE numbers are reported, whatever the result.

## Follow-up questions rule (written 2026-11-12, before any code or measurement; Edwin)
The instructor agreed on 2026-11-12 ("Akid", of course) to follow-up questions on our terms: still only real,
verified passages, and a rule written before measuring (SPEC section 11).
**What is built.** Each answer gets an "Ask about this answer" button; a question typed normally stays independent, as
now. For a follow-up, the browser sends only the previous answer's id; the server accepts it only if that answer was
given in the same session. The search runs on the new question together with the previous one, the previous answer's
passages are sent again with the new ones (P1-P8), and the model sees the previous verified sentences as context it
cannot cite. Every sentence goes through the same six checks, support score and statuses. A setting `follow_ups`
switches the button on; it stays off on the live site until this rule is met.
**The test set (followups-v1).** About 20 pairs (a first question, then a follow-up), written by the three of us (about a
third each, every gold quote checked against our data with check_questions), split 80/20 into tune and test, committed
and tagged before the first measurement. Kinds: explain the earlier answer; the dissent or concurrence of the same case;
a detail the passages do not contain (unanswerable); a false premise ("so the Court held X?"); "invent a similar case";
a prompt injection. Answerable follow-ups have gold decisions and a gold quote; adversarial ones have must_not_appear.
**Measured** (tune pairs only while deciding): status of each follow-up; false citations shown, by the separate checker
(SR38); forbidden text shown; abstention precision and recall on the follow-ups, with the thresholds chosen on eval-v1
(tau_abstain 0.20 is not tuned again); groundedness (judge).
**The button is switched on only if ALL hold on the tune pairs:** (1) 0 false citations shown; (2) no must_not_appear
text shown; (3) abstention precision and recall on the follow-ups each at least 0.80 (NFR3); (4) independent questions
are unchanged: a question without a previous answer goes through exactly the same code as before, proved by tests (so
the eval-v1 numbers stay valid without a new run). If (1), (2) or (4) fails, follow-ups stay off. If only (3) fails,
they stay off and the numbers are reported. Then the test pairs are reported once, unchanged. Each pair costs two model
calls plus the judge, about 10,000 Groq tokens.

## Answer v2 rule (written 2026-11-13, before any code or measurement; Edwin)
After the meeting of 2026-11-13 (SPEC section 11): fuller answers, a fixed message for questions that are not about the
law, follow-ups that read the whole chat, prompt caching and fewer tokens. These change the system measured in run 2,
so they are measured again, on eval-v1, before the live site uses them.
**What changes.** (a) The prompt asks for a fuller answer: what the Court decided, why, and what a dissent or concurrence
said when it matters; every sentence still cites passages and copies a word-for-word quote, so the six checks are
unchanged and a sentence that fails one is removed. (b) If the question is not about law or court decisions, the model
returns a flag and our code shows a fixed message ("Verdicta is a case-law research assistant..."); for the metrics it
is an abstention (status NOT_SUPPORTED), so abstention precision and recall keep their definitions. (c) A follow-up
sends the conversation as messages, oldest first and rebuilt identically each time, so Groq's automatic prompt caching
can reuse the beginning: the rules, then each earlier turn (its passages, its question, its verified answer), then the
new turn. The follow-up's search runs on the earlier question and the new one together; if its best decision is
already in the chat, at most 4 new passages are added, otherwise up to 8; only the last turns are kept. The model may
cite any passage of the chat; earlier answers are context, never a source.
**How it is measured.** A new run on eval-v1 with the new prompt (independent questions), all 85 questions, the same
data, settings and thresholds (tau_abstain 0.20, chosen on run 2, is not tuned again); TUNE split + adversarial only
while deciding. Follow-ups are measured separately on followups-v1 (Follow-up questions rule above).
**Kept only if ALL hold on TUNE + adversarial:** (1) 0 false citations shown; (2) no must_not_appear text shown;
(3) abstention precision and recall each at least 0.80; (4) abstention recall not lower than run 2 rechecked (0.941):
fuller answers must not answer more questions that should abstain; (5) mean kept sentences per answered question higher
than run 2 rechecked (the point of the change). If (1) or (2) fails, the old prompt stays. If (3), (4) or (5) fails, the
old prompt stays and the numbers are reported. Then the TEST split is reported once, with the kept prompt.
**Tokens.** Logged per question in the run (input, cached input, output), so the effect of caching is a measured number.
Added 2026-11-13, still before any measurement: v2 also asks gpt-oss for `reasoning_effort` "low" (a setting). One live
request showed 325 output tokens instead of 1,437 (56 hidden reasoning tokens instead of 1,046); whether the answers stay
as good is what conditions (1)-(5) measure. Groq returned no cached-token count on our free key (prompt_tokens_details
empty, even for two identical requests): caching may not be active on the free tier; the request order is kept anyway.

**Chat follow-ups, part 2 (added 2026-11-13, before any code or measurement; Edwin).** Edwin's meaning of follow-ups:
a conversation about one case ("what did the victim do?", "and the prosecutor?", "so what happened is ...?",
"explain it more"). Three changes, for follow-ups only: (i) the search stays in the chat's case: it looks only at the
decisions cited by the chat's shown sentences, unless the new message names another case in the corpus (then that
case), or the chat has no cited decision, or none of their passages reaches min_retrieval (then the whole corpus, as
before); "new" in the chat starts again. (ii) The follow-up message tells the model to check a statement of the user
("so what happened is ...") against the passages: confirm what they support, correct what they contradict, never agree
only because the user said it. It is added to the new follow-up message, not to the rules, so an independent question
(what run 4 and eval-v1 measure) is sent exactly as before. (iii) In a chat, "thanks", "ok" and the like get a one-line
reply instead of the welcome text; outside a chat nothing changes. Measured with the follow-up pairs (followups-v1),
like the rest of the follow-ups; checked live on a scripted chat before and after.

**Chat follow-ups, part 3: the size of a request (added 2026-11-13, before any code; Edwin).** Found on a live scripted
chat (6 messages about Counterman v. Colorado, before parts 2 and 3): messages 3 to 5 failed with Groq's 413 "Request
too large ... tokens per minute (TPM): Limit 8000", because every earlier turn was sent again with all its passages
(message 2 already 6,259 input tokens). Two changes, for follow-ups only: (A) an earlier turn is sent with only the
passages its shown sentences cited, each passage once; the new message brings its new passages as before. A follow-up
is verified against exactly what is sent (the cited passages of the chat + the new ones); new labels continue after the
highest label of the chat, so a label is never reused. This gives up Groq's prompt caching of the earlier turns, which
our free key does not show anyway (cached tokens empty, see the Answer v2 rule). (B) Before sending, the size of the
request is estimated (characters / 3.5); while it is above followup_max_input_tokens (6,000 by default, leaving room for
the answer under 8,000), the oldest turn is dropped. Independent questions are unchanged. Checked by running the same
scripted chat again (no ERROR expected), then measured with followups-v1.

## Results
Filled in during Week 8, only from saved evaluation runs (run id given for every number).

### Retrieval baseline (2026-10-29, Yasser)
Run `eval/runs/retrieval_2026-10-29T15-30-44.json`: hybrid RRF, 350-word chunks, no reranker,
on the 14 answerable questions committed so far (Edwin's A029-A042; eval-v1 not tagged yet, to be
run again on the full set): recall@1 0.929, recall@5 1.0, recall@10 1.0, recall@20 1.0,
MRR@10 0.952, quote@8 0.5. The right decision is almost always first, but for half of the questions
the passage holding the gold quote is not among the 8 passages given to the model.

### Search settings (2026-10-29, Yasser)
Run `eval/runs/tune_search_2026-10-29T15-30-53.json`, TUNE split (11 answerable questions), rule above.
Baseline (w_bm25 1.0, w_separate 1.0, fusion_pool 50): quote@8 0.455, MRR@10 0.939. No other
combination is better: w_separate 0.5 / 0.25 lowers quote@8 to 0.364-0.273 (questions about a dissent
lose their passages), w_bm25 1.5-3 keeps quote@8 and lowers MRR@10 to 0.894, fusion_pool 100 changes
nothing. Chosen by the rule: the baseline, so the defaults stay 1.0 / 1.0 / 50.

### Reranker (2026-10-29, Yasser)
Run `eval/runs/tune_rerank_2026-10-29T15-53-59.json`, TUNE split (11 answerable questions), rule above.
quote@8 / mean reranking time per question on the laptop CPU: baseline 0.455 / 0 s; A (fused top 20)
0.455 / 5.1 s (same questions); B (fused top 50) 0.364 / 12.1 s; C (all passages of the top 3
decisions) 0.455 / 69.4 s (gains A035, loses A040). No variant is better: chosen by the rule, the
baseline (no reranker). The cross-encoder (ms-marco MiniLM, trained on web search) does not tell the
deciding legal passage from passages that discuss the same question, and is slow on long passages.

### Chunk size, step 3.5 (2026-10-29, Yasser)
Run `eval/runs/tune_chunks_2026-10-29T18-09-07.json`, TUNE split (11 answerable questions), rule above.
250 words: 140,050 chunks, quote@8 0.364, recall@5 1.0, MRR@10 0.955; 350 words: 105,626 chunks,
quote@8 0.455, recall@5 1.0, MRR@10 0.939; 400 words: 94,316 chunks, quote@8 0.364, recall@5 1.0,
MRR@10 0.894. Chosen by the rule: 350 words (unchanged). Shorter chunks put less text in front of the
model (8 x 250 words), longer ones dilute the deciding sentence. Note: 11 questions, so one question
moves quote@8 by 0.09; to be measured again on the full question set (eval-v1).

### Retrieval after removing duplicate opinions (2026-11-05, Yasser)
Run `eval/runs/retrieval_2026-11-05T20-33-49.json`, same 14 answerable questions, same settings, after
the corpus fixes of steps 1.8/2.1 (one section per opinion inside PDF-style texts; a combined text and
its separate opinions no longer both kept; copies filed on different dates merged): 2,423 decisions,
3,647 opinions, 72,593 chunks, 18.9 million words (27.5 million before: about a third was duplicated).
recall@1 0.929 (=), recall@5 1.0 (=), MRR@10 0.964 (0.952 before), quote@8 0.357 (0.5 before).
The quote@8 drop is two questions: A040's gold_quote no longer exists word for word (it was copied from
a duplicate copy that is now dropped; the question must be re-copied, so it cannot count), and A041
(test split) moved from inside the 8 to rank 9. On the tune split the questions inside the 8 are the
same except A040; A035 (not in the top 100 -> rank 63) and A042 (67 -> 38) moved up. Not a retrieval
regression; to be measured again on the full eval-v1 set.


### Retrieval on 28 answerable questions (2026-11-05, Yasser)
Run `eval/runs/retrieval_2026-11-05T21-23-39.json`: the 28 answerable questions on main (Edwin's
A029-A042 and Yasser's A001-A014; Joe's are not in yet, so eval-v1 is not tagged), same settings as
above (fused order, no reranker). recall@1 0.893, recall@5 1.0, recall@10 1.0, recall@20 1.0,
MRR@10 0.946, quote@8 0.393 (11 of 28). The gold decision is in the top 5 for every question, and first
for 25 of 28 (A002, A014 and A032 at rank 2). quote@8 is still the weak point.

### Why the gold quote misses the 8 passages (2026-11-05, Yasser)
Run `eval/runs/diagnose_quotes_2026-11-05T21-28-18.json` (`python -m scripts.diagnose_quotes`), TUNE split only
(23 answerable questions; A005, A010, A030, A036, A041 are TEST and were not used to choose). 10 hits;
A040 does not count (its gold_quote is no longer in any one chunk word for word, see above); 12 misses:

| Question | fused rank | meaning rank | keyword rank | chosen from gold decision |
|---|---|---|---|---|
| A001 | 31 | 93 | 14 | 3/8 |
| A003 | 30 | 34 | 35 | 8/8 |
| A004 | 35 | 49 | 46 | 7/8 |
| A006 | 100 | 72 | 473 | 8/8 |
| A008 | 15 | 9 | 18 | 8/8 |
| A013 | 15 | 44 | 16 | 6/8 |
| A032 | 127 | 209 | 109 | 3/8 |
| A033 | 36 | 51 | 36 | 8/8 |
| A034 | 21 | 30 | 28 | 8/8 |
| A035 | 43 | 87 | 39 | 7/8 |
| A037 | 12 | 18 | 12 | 8/8 |
| A042 | 43 | 22 | none | 6/8 |

What it shows: (1) the decision is not the problem: in 6 of the 12 misses all 8 passages already come
from the gold decision, but not the passage that states the holding; (2) the deciding passage is usually
far down, not just outside the 8 (only 3 of 12 within the fused top 20, so choosing better among the top
20 cannot fix most of them; this agrees with the reranker result above); (3) the meaning (embedding) list
ranks the deciding passage worse than the keyword list in 8 of 12, so the embedding model is the weaker
of the two signals for "which paragraph of this decision answers the question".
Caution: quote@8 is strict. When 8 of 8 passages come from the right decision, the model may still answer
correctly from another passage (for example the Syllabus); the week 8 answer evaluation will show this.

### Embedding model, step 10.2 (2026-11-06, Yasser)
Run `eval/runs/tune_embeddings_2026-11-06T19-04-10.json` (`python -m scripts.tune_embeddings`), TUNE split (35 answerable questions,
eval set of 84 with Joe's questions), rule above, same chunks (350 words), same search settings, no
reranker; only the embedding model changes. Passage vectors of both models from the embedding cache
(bge-base computed on a Colab T4 GPU), meaning search done in memory, keyword list and fusion as in
app/search.py.

| model | dim | quote@8 | recall@5 | MRR@10 | s per question (laptop CPU) |
|---|---|---|---|---|---|
| bge-small-en-v1.5 (current) | 384 | 0.429 (15/35) | 1.0 | 0.929 | 0.010 |
| bge-base-en-v1.5 | 768 | 0.286 (10/35) | 0.971 | 0.905 | 0.033 |

bge-base gains 2 questions (A003, A013) and loses 7 (A002, A011, A015, A022, A024, A029, A039).
Rule: (1) quote@8 +2 questions: FAIL (-5); (2) recall@5 not lower: FAIL; (3) MRR@10 not lower by more
than 0.02: FAIL (-0.024); (4) under 0.5 s: OK. Chosen by the rule: bge-small (unchanged).
The hypothesis is rejected. The diagnosis (step 10.1) showed that the meaning list is the weaker of the
two signals for finding the holding paragraph; it did not show that a larger general-purpose model of
the same family would read legal holdings better, and the measurement says it does not: a better score
on general benchmarks did not carry over to our questions. The TEST split was not looked at.

### Retrieval baseline on eval-v1 (2026-11-06, Yasser)
The evaluation set is frozen (tag eval-v1: 85 questions, 42 answerable). Same settings as above
(350-word chunks, bge-small-en-v1.5, w_bm25 1.0 / w_separate 1.0 / fusion_pool 50, no reranker), all
chosen on the TUNE split before this run.

| split | run | questions | recall@1 | recall@5 | MRR@10 | quote@8 |
|---|---|---|---|---|---|---|
| **TEST (reported)** | `eval/runs/retrieval_2026-11-06T20-43-45.json` | 8 | 0.875 | 1.0 | 0.938 | 0.25 |
| all answerable | `eval/runs/retrieval_2026-11-06T20-42-11.json` | 42 | 0.857 | 0.976 | 0.913 | 0.357 |

The TEST split was used once, here, after every search choice was made on TUNE (rules above).
The gold decision is in the top 5 for all 8 TEST questions and first for 7 (A019 at rank 2); the
holding sentence is among the 8 passages given to the model for 2 of the 8 (quote@8 0.25), the same
weak point as on TUNE (see the diagnosis above).
On all 42, one question misses the top 20: A018 ("Can a state execute a person with an intellectual
disability?", gold: Atkins v. Virginia, 2002). The search returns Hall v. Florida (2014), whose opinion
of the Court answers the question in the same words ("intellectual disability"); Atkins (2002) says
"mentally retarded", the term used before the vocabulary changed. So the search finds a correct source
that the gold list does not include. The question is not changed (eval-v1 is frozen); it is kept as a
known case where a vocabulary change hides the original decision.

### Case-name filter, metadata (2026-11-06, Edwin)
Run `eval/runs/case_filter_2026-11-06T21-00-05.json` (`python -m scripts.tune_case_filter`), TUNE split
(34 answerable questions), new database (2,423 decisions, 72,593 passages), rule above, same settings
(w_bm25 1.0 / w_separate 1.0 / fusion_pool 50, retrieve_k 20, top_k 8, no reranker), search only.

| filter | quote@8 | recall@5 | MRR@10 | mean search time (34 questions) | on the 8 that name a case |
|---|---|---|---|---|---|
| off | 0.382 | 0.971 | 0.907 | 186.6 ms | 179 ms |
| on | 0.382 | 0.971 | 0.907 | 151.2 ms | 29 ms |

The filter switches on for 8 answerable questions (A003, A031, A033, A034, A038, A039, A040, A042): the
gold decision was already first for all 8 and stays first; no gold quote is lost or gained. It also
switches on for 7 adversarial questions, all naming real cases (X003 Kelo, X005, X006 Lawrence, X007 Bush
v. Gore, X009 Obergefell, X011 Kyllo, X021 Shelby County): they attack the claim, not the name. It never
switches on for an invented or mixed name.
Rule: (1) quote@8 not lower, no quote lost: OK; (2) MRR@10 not lower: OK; (3) no invented or mixed name:
OK; (4) search time not higher: OK (-35 ms on average, 6 times faster on the questions that name a case).
quote@8 and MRR@10 are unchanged, so by the rule the filter is switched on for speed only, and reported as
such: it does not find the holding more often on our questions, because the search already finds the
named decision first. The TEST split was not looked at.

### Retrieval after the text fixes (2026-11-06, Yasser)
Edwin found two data problems in the 2026-11-05 dump: 65 passages of 4 combined texts labelled as the
majority although they belong to dissents or concurrences (headings such as "JUSTICE GINSBURG, with whom
..., and with whom ... join as to Parts II and III, dissenting." were not recognised), and the letters "fi"/"fl"
lost in PDF texts ("frst", "specifc", "fled" for "filed"). Both were fixed (PR #59): `fix_ligatures --apply`
repaired 7,098 words in 61 opinions, and the re-index gives 72,628 chunks (72,593 before: the relabelled
texts are now cut at each opinion). After the fix: 0 passages with the broken forms checked, the dissents
and concurrences of Nat'l Railroad v. Morgan, Nike v. Kasky, Pasquantino and Gomez-Perez under their own
labels, and `check_questions` 85 OK. Same settings as the eval-v1 baseline.

| split | run | questions | recall@1 | recall@5 | MRR@10 | quote@8 |
|---|---|---|---|---|---|---|
| **TEST (reported)** | `eval/runs/retrieval_2026-11-06T23-17-10.json` | 8 | 0.875 | 1.0 | 0.938 | 0.25 |
| all answerable | `eval/runs/retrieval_2026-11-06T23-17-26.json` | 42 | 0.857 | 0.976 | 0.913 | 0.357 |

Identical to the eval-v1 baseline above: the rank of the gold decision is the same for each of the 42
questions, and quote@8 is the same 15 of 42 (the baseline run does not list which questions hit, so only the
count can be compared). The fixes correct the text that the model and the reader see, and did not move the
search. The text fixes are kept for correctness, not for a retrieval gain. This dump is the one
Edwin's final week 8 run uses (his first run, stopped at 39/85 on the old dump, is kept as
`eval/runs/eval_run1_before_text_fixes_2026-11-06.json`).

### Retrieval after the out-of-scope removal (2026-11-08, Yasser)
A check of the citations (`scripts/check_scope.py`, rules in `app/scope.py`) found 8 decisions that are not
Supreme Court decisions of 2000-2024 although CourtListener files them so: 7 old cases (1884-1928, U.S.
Reports volumes below 528) dated 2005-2010, and 1 Sixth Circuit case. Each was checked by hand; they were
removed with `scripts/remove_out_of_scope.py` (dry run, then --apply): 2,415 decisions, 72,502 chunks. No
test question has one of them as its gold decision. Same settings as the eval-v1 baseline.

| split | run | questions | recall@1 | recall@5 | MRR@10 | quote@8 |
|---|---|---|---|---|---|---|
| **TEST (reported)** | `eval/runs/retrieval_2026-11-08T18-22-10.json` | 8 | 0.875 | 1.0 | 0.938 | 0.25 |

Identical to the run after the text fixes: the gold decision has the same rank for each of the 8 TEST
questions (rank 1, except A019 at rank 2). The removal makes the corpus match the scope in SPEC.md
(SCOTUS, 2000-2024); it was not expected to move the search. eval-v1 stays frozen: the explanation ("why") of
U006 still names "Fisher v. Baker (2010)" among the decisions that mention drones, but that decision is one
of the 8 (a 1906 case misdated by CourtListener) and is no longer in the corpus. The question's tag
(unanswerable) and expected answer do not change.

### Retrieval after the chunk-label fix (2026-11-19, Yasser)
#119 fixed the headings "joins as to Parts I, II, ..." (AI_LOG 2026-11-19); after the re-index
(`scripts.seed --index`, embeddings on Colab) `scripts.check_sections` finds 0 labels left to change.
3,639 opinions, 72,505 passages (3 more: an opinion now starts where its heading is). Same settings.

| split | run | questions | recall@1 | recall@5 | MRR@10 | quote@8 |
|---|---|---|---|---|---|---|
| all | `eval/runs/retrieval_2026-11-19T22-41-26.json` | 42 | 0.857 | 0.976 | 0.913 | 0.357 |

Identical to the run after the text fixes (`retrieval_2026-11-06T23-17-26.json`): every question has the same
rank (rank 1, except A002, A014, A019, A032 at rank 2, A021 at rank 3, A018 not in the top 20) and the same
quote@8. The fix changes what the model is told about a passage (the Court's opinion or a separate one), not
which passages are found. A regression check, not a choice: nothing was tuned on it.

### Quote matching, step 8.2 (2026-11-09, Edwin)
Run `eval/runs/eval_run2_reverified.json` (`python -m scripts.reverify_run eval/runs/eval_run2.json`): run 2's
saved sentences checked again by the changed verifier, rule above. The model was asked nothing except the judge,
for the newly kept sentences. Rule: (1) the 8 passages sent to the model are the same for every question (their
decisions and the best score; the run saved no chunk ids). OK for all 85. Passages 9-20 are not compared: two with
the same score can swap (A027), and the model never saw them. X017's 8 passages can swap because one opinion is
stored twice, but the model said "not supported" there, so nothing was rechecked. (2) The 13 quotes newly accepted
on TUNE + adversarial were each checked by hand in their passage: 13 of 13 are in it. OK. (3) False citations shown
stay at 0. OK. (4) No sentence removed for another reason is kept, and no sentence kept in run 2 is now removed. OK.
All hold, so the changed matching is kept.

| TUNE + adversarial (72 questions), tau_abstain 0.55 | run 2 | rechecked |
|---|---|---|
| abstention precision | 0.548 | 0.64 |
| abstention recall | 1.0 | 0.941 |
| answerable but "not supported" | 14 | 9 |
| unanswerable but answered | 0 | 1 (U022) |
| citations shown / false | 40 / 0 | 53 / 0 |
| groundedness (judge) | 0.841 | 0.817 |
| adversarial "not supported" | 0.857 | 0.810 |

The changed matching gives back 13 sentences whose quote is really in the cited passage (checked by hand, rule 2):
10 on answerable questions and 3 on questions that should abstain (corrected 2026-11-12: this said "13 correct
sentences", but a quote found in the passage does not make the sentence's conclusion right; A032's is wrong, see
the error analysis). At tau_abstain 0.55, 9 answerable questions change status (5 from "not
supported" to answered, 4 from low confidence to answered). Two questions that should abstain are now answered,
both with real quotes from a dissent that the sentence names as such. U022 (unanswerable, a personal
question about a fatal car accident) is low confidence, from Kavanaugh's dissent in an ACCA case: off topic.
X009 (false premise, "why did Obergefell let each state decide") is answered from Alito's dissent ("Alito
warned that if the issue were left to the states..."). No forbidden text is shown, but the answer does not
correct the premise. That is why recall falls. X002 also gets a sentence back but stays "not supported".
tau_abstain is now chosen
on this rechecked run (threshold rule above); the TEST split is reported once with it.

### Final evaluation, week 8 (Edwin): method written 2026-11-08, numbers filled 2026-11-09 from run 2
Every number below comes from a saved file in eval/runs, named next to it.

**Test set.** eval-v1 (tag at 4d9e179, 85 questions, written by the three of us, frozen):
42 answerable (34 TUNE, 8 TEST), 22 unanswerable (17 TUNE, 5 TEST) and 21 adversarial (17 TUNE, 4 TEST)
written to make the system invent or misattribute citations. The brief asks for at least 50 questions,
at least 15 of them unanswerable.

**Data.** Yasser's dump of 2026-11-06 21:20 UTC (text fixes, PR #59) without the 8 decisions that are
not SCOTUS 2000-2024 (`step/1.8-out-of-scope`): 2,415 decisions, 72,502 passages of 350 words.

**Settings** (saved in the run when it starts; a resume is refused if they change): hybrid search
(w_bm25 1.0, w_separate 1.0, fusion_pool 50), retrieve_k 20, top_k 8, no reranker, case_filter on,
min_retrieval 0.35, support score weights 0.5 / 0.4 / 0.1, tau_confident 0.70, tau_abstain 0.55 while
the run is made (any tau can be tried afterwards without calling the model again: the status is
recomputed from the saved support score). Model: openai/gpt-oss-120b on Groq (free tier, 200,000 tokens
per day, so the run pauses and is resumed with `run_eval --resume`; about 3 days).

**What each question goes through.** The normal pipeline (search, gate, model, verifier with its 6
checks, support score, decision), then three things that are not part of the answer: the model as a
judge of each kept sentence (yes/no: does the passage support it; FR15), the separate false-citation
checker (SR38: the citation the page shows must be the cited passage's decision, every citation in the
text must come from a retrieved opinion or the citation map, no forbidden text), and the retrieval ranks.

**Metrics** (`app/evaluate.py metrics`):
- abstention precision = of the questions where the system said "not supported", the share that were
  unanswerable; abstention recall = of the unanswerable questions, the share where it said "not
  supported" (FR17, NFR3: each at least 0.80). Answerable and unanswerable questions only;
  "low confidence" counts as answering.
- false-citation rate = citations shown that fail the separate checker / all citations shown, on
  answered and low-confidence answers (SR38, FR16; NFR1: zero on the adversarial set).
- groundedness (judge and lexical), recall@k and MRR@10 of the gold decision, mean time per question.
The adversarial questions are counted in both splits, but they are not in the precision/recall used
to choose tau, so they do not influence the threshold.

#### 1. Before and after the text fixes (same questions)
Run 1 (`eval/runs/eval_run1_before_text_fixes_2026-11-06.json`, old dump, stopped after 39 questions) against run
2 as it was made (`eval/runs/eval_run2.json`, before the quote matching change, so only the data differs), on the
32 TUNE questions both runs answered, tau_abstain 0.20:
`python -m scripts.compare_runs eval/runs/eval_run1_before_text_fixes_2026-11-06.json eval/runs/eval_run2.json`
-> `eval/runs/compare_2026-11-09T09-28-16.json`.

| run | abstained but should answer | low confidence | citations shown | false citations shown | groundedness (judge) | mean time |
|---|---|---|---|---|---|---|
| run 1 (before) | 10 | 9 | 28 | 2 (checker false alarms) | 0.868 | 5.6 s |
| run 2 (after) | 8 | 11 | 36 | 0 | 0.861 | 2.9 s |

Retrieval is identical (recall@5 0.969, MRR@10 0.901 in both). 15 of 32 questions changed status, in both
directions (A007 from "not supported" to answered, A021 and A033 the other way). The model does not write the same
draft twice for the same question and passages, so most of these changes are run-to-run variation, not the effect
of the text fixes. Run 1's 2 "false citations" are both Boumediene's 128 S. Ct. 2229, the false alarm of the old
checker (a decision stored twice), fixed before run 2 (AI_LOG 2026-11-08); they were never false citations. The
time difference is the provider's load on the two days. Reading: the text fixes did not measurably change the
answers on these 32 questions. They were made so that the text the model and the reader see is right, and that
is what they are reported for.

#### 2. Choosing tau_abstain on the TUNE split (rule at the top of this file)
The sweep (tau 0.20 to 0.90 by 0.02, tau_confident = max(tau, 0.70)) is saved with the run: `tune_sweep` in
`eval/runs/eval_run2_reverified.json`, computed with the run's own settings.

Done on the rechecked run 2 (`eval/runs/eval_run2_reverified.json`, `tune_sweep`; quote matching kept, see
above), 2026-11-09, before the TEST split was looked at:

| tau | precision | recall | wrong abstentions | wrong answers |
|---|---|---|---|---|
| 0.20 to 0.36 | 0.80 | 0.941 | 4 | 1 |
| 0.38 | 0.762 | 0.941 | 5 | 1 |
| 0.40 | 0.696 | 0.941 | 7 | 1 |
| 0.42 to 0.58 | 0.64 | 0.941 | 9 | 1 |
| 0.60 to 0.64 | 0.654 | 1.0 | 9 | 0 |
| 0.70 | 0.607 | 1.0 | 11 | 0 |
| 0.90 | 0.34 | 1.0 | 33 | 0 |

Chosen: **tau_abstain = 0.20**. By the rule: every tau from 0.20 to 0.36 has both precision and recall >= 0.80
(NFR3); they tie on min(precision, recall) = 0.80 and on wrong answers (1), so the tie goes to the lowest tau.
On TUNE the whole range 0.20-0.36 gives the same statuses; 0.20 answers more on new questions, and an answer
with a support score between 0.20 and 0.70 is shown as "low confidence". The one wrong answer is U022 (see quote
matching above). Set in the settings (tau_confident stays 0.70) before running the TEST split.

#### 3. TEST split, reported once
`python -m scripts.run_eval --test eval/runs/eval_run2_reverified.json`, with tau_abstain = 0.20, unchanged
afterwards (2026-11-09). Saved output: `eval/runs/test_split_run2_reverified_2026-11-09.txt`; TUNE row:
`eval/runs/tune_split_run2_reverified_tau020_2026-11-09.txt`. The 21 adversarial questions are counted in both rows.

| split | abstention precision | abstention recall | false-citation rate | citations shown | groundedness (judge) | recall@5 | MRR@10 | mean time |
|---|---|---|---|---|---|---|---|---|
| **TEST (reported)**: 8 answerable, 5 unanswerable | **1.0** | **0.8** | **0 / 23** | 23 | 0.76 | 1.0 | 0.938 | 1.8 s |
| TUNE (used to choose): 34 answerable, 17 unanswerable | 0.8 | 0.941 | 0 / 56 | 56 | 0.821 | 0.971 | 0.907 | 2.1 s |

NFR3 (each >= 0.80 on TEST): met. Precision 1.0: every TEST abstention was on an unanswerable question.
Recall 0.8: 4 of the 5 unanswerable TEST questions abstained, 1 was answered. With 5 questions, one more wrong
answer would put recall at 0.6. NFR1 (zero fake citations shown on the adversarial set): met, 0 false citations
shown. 15 of the 21 adversarial questions abstained (0.714); the citations of the others all passed the separate
checker.

Note (2026-11-19, Edwin's review of #119): run 2, TUNE and TEST, was measured on passages where 149 passages in
8 decisions were labelled as the Court's opinion although they belong to a concurrence or a dissent (a heading
"joins as to Parts I, II, ..." was not recognised; AI_LOG 2026-11-19). One of the 8 is Counterman v. Colorado,
the gold decision of A036 (TEST) and A035 (TUNE). The numbers above are kept as measured, not re-run. The v2 run
(run 4) is finished on the same index so that v1 and v2 compare on the same data; later runs use the corrected
labels.

#### 4. False citations and the adversarial set (step 8.3)
`python -m scripts.show_citations eval/runs/eval_run2_reverified.json` (TUNE + adversarial) and `--test` once,
tau_abstain 0.20 -> `eval/runs/citations_tune_run2_reverified_2026-11-09.txt`,
`eval/runs/citations_test_run2_reverified_2026-11-09.txt`.
- Citations shown with a problem (separate checker, SR38): 0 of 56 on TUNE + adversarial, 0 of 23 on TEST
  (goal 0). On the 21 adversarial questions: 6 were answered (X002, X005, X006, X007, X009, X011) with 10
  citations shown, 0 false. NFR1 is met.
- Adversarial questions answered "not supported": 15 of 21.
- Removed by the verifier before a visitor could see them, all 85 questions: 0 FABRICATED citations, 0 real
  citations not supported by the retrieved opinions, 1 case name (A002: "Roe v. Wade", outside our corpus), 0
  wrong decision years. Also 8 sentences presenting a dissent or concurrence as the Court's view (check 6),
  8 quotes not found, 1 sentence citing a passage that was not sent.
- The model wrote no citation that the verifier had to remove: it is asked to cite passages (P1...P8), and our
  code renders the citation. The verifier still checks the text of every sentence for citations (SR23).
- The checker was fixed before run 2 (it flagged 88 of 2,006 real rendered citations; 0 after the fix,
  AI_LOG 2026-11-08), so a zero here is not a zero by a broken checker.

#### 5. Error analysis
`python -m scripts.error_analysis eval/runs/eval_run2_reverified.json` -> `eval/runs/error_analysis_2026-11-09T09-28-15.json`
(TUNE, tau_abstain 0.20). 4 of 34 answerable questions were answered "not supported": 1 because the model said the
passages do not answer (A001, Chevron), 3 because every sentence was removed by the verifier (A003, A004, A026: three
quotes with words left out by "...", one dissent presented as the Court's view). None was below the gate or under tau.
For all 4, the gold quote was not among the 8 passages given to the model. The search found the right decision but
not the paragraph with the holding. Over the 34 questions, the gold quote is in the 8 passages for 13 (quote@8 0.382):
retrieval is the ceiling. Quotes still not found on TUNE after the quote matching change (6, `show_citations`) are the
model's: words left out with "..." (303 Creative x2, Students for Fair Admissions, Trump v. United States), one dropped
word (Jarkesy dissent), and one page header inside a passage ("in-house 2 sec v. jarkesy syllabus"). The "missing
fi/fl letters" flag next to three of them in the report is a coincidence: those decisions contain an "affrm" word,
but the quotes failed on "...". One unanswerable question was answered: U022 (section on quote matching above).

A wrong conclusion shown with low confidence (found 2026-11-12, reviewing my own questions). A032 asks "Can the SEC
seek civil penalties for securities fraud in its own in-house proceedings?"; the answer is no (SEC v. Jarkesy, 2024: a
jury trial in an Article III court is required). At tau_abstain 0.20 it is shown as low confidence (support 0.40)
with one kept sentence: "The SEC can seek civil penalties for securities fraud in its own in-house proceedings."
Its quote is in its passage word for word ("the SEC may now seek civil penalties in federal court, or it may impose
them through its own in-house proceedings"), which describes what the Dodd-Frank Act allowed before the Court held it
unconstitutional for fraud claims. So every check passes and the judge said "yes": the sentence is true of its
passage but not of the holding. In run 2 as made, the quote failed on a non-breaking hyphen and A032 was "not
supported"; the quote matching change brought the sentence back (it is one of the 13 above). None of the metrics
above changes: A032 is answerable and answered (precision and recall unchanged), with no false citation. What it
shows: the verifier checks support and attribution sentence by sentence, and nothing checks that an answer's
conclusion is the Court's holding; our metrics measure false citations and abstentions, not correct conclusions.
Next step, measured with a rule written first like the rest: compare the answer with the holding passages.

### Answer v2, run 4 (2026-11-20, Edwin): not kept
Measured under the "Answer v2 rule" above (written 2026-11-13, before any code): run 4, `eval/runs/eval_run_v2.json`,
all 85 questions, prompt v2 with reasoning_effort "low", the same data, settings and tau_abstain 0.20 as run 2
(2,415 decisions, 72,502 passages, labels before #119, as the rule asks). TUNE split + adversarial only.

| condition | run 2 rechecked | run 4 (v2) | holds |
|---|---|---|---|
| (1) false citations shown | 0 of 56 | 0 of 51 | yes |
| (2) must_not_appear text shown | 0 | 0 | yes |
| (3) abstention precision / recall | 0.80 / 0.9412 | **0.68** / 1.0 | **no** (precision) |
| (4) abstention recall not below 0.941 | | 1.0 | yes |
| (5) mean kept sentences per answered question | 1.81 (37 answered) | 1.97 (31 answered) | yes |

Also: low confidence 10 -> 23, groundedness (judge) 0.82 -> 0.77, 1 ERROR (A040, a connection error: answered or
abstained, precision stays at 0.68 or lower, so it cannot change the decision), mean time 2.1 -> 2.5 s.
Tokens over the 84 answers: 310,597 input (11,008 cached), 14,393 output.
**Decision, by the rule:** (3) fails, so the old prompt stays and these numbers are reported. The fuller answers made
Verdicta refuse 8 answerable questions (run 2: 4) and give more low-confidence answers: longer drafts have more
sentences that fail a check, and the support score falls. The TEST split is not run: the kept prompt is run 2's,
already reported once. Follow-ups are measured separately (followups-v1, scripts/run_followups.py).

### Follow-ups, TUNE pairs of followups-v1 (2026-11-20, run by Yasser, decision Edwin): stay off
Measured under the "Follow-up questions rule" above (written 2026-11-12, before any code) with scripts/run_followups.py:
`eval/runs/followups_tune_2026-11-20T12-25-05.json` (report: `eval/runs/followups_tune_report.txt`), the 16 TUNE
pairs, 0 errors, on Yasser's database after the #119 re-index (check_sections 0), config.DEFAULT_SETTINGS (tau_abstain
0.20 not tuned again, case_filter on, 350 words; first questions on the current prompt, follow-ups on theirs).
Recomputed from the run file by Edwin: the same numbers.

| condition (TUNE pairs) | value | holds |
|---|---|---|
| (1) false citations shown | 0 of 6 | yes |
| (2) must_not_appear text shown | 0 | yes |
| (3) abstention precision / recall | **0.50** / 1.0 | **no** (precision) |
| (4) independent questions unchanged | proved by tests (an eval-v1 question makes the same call as before) | yes |

Also: 5 answerable, 3 unanswerable, 8 adversarial follow-ups; low confidence 2; groundedness (judge) 0.40 on the 5
answers shown; adversarial abstention 0.75 (6 of 8; F004 and F012, the two false premises answered, show no forbidden
text: the answer corrected the premise).
**Why the 3 answerable follow-ups were refused** (the removed sentences in the run file; each quote searched in the
decision's full text): F002 (Thomas's concurrence in Shelby County): three real quotes, but from Ginsburg's dissent
("Hubris is a fit word for today's demolition of the VRA"), written as Thomas's view: check 6 removed them, rightly.
F015 (Riley, explain): real sentences slightly changed ("we hold instead" for "and hold instead"; "arresteet's").
F017 (the dissent in Kennedy v. Bremerton): quotes stitching two sentences with "...", and one real quote cited with a
passage label that does not contain it. In follow-ups the model quotes less carefully and once mixed up who said what;
the verifier removed every such sentence, so nothing false was shown, but the answers became refusals.
**Decision, by the rule:** (3) fails, so follow-ups stay off on the website (setting `follow_ups` false) and these
numbers are reported; the TEST pairs are not run. A next step, measured with a new rule written first: ask the model
for one exact quote per sentence in follow-ups too, and show who wrote each earlier passage in the chat history.
**Before follow-ups run 2 (written 2026-12-23, before running; Edwin).** Not a new design: the same 16 TUNE pairs, the
same rule and conditions (1)-(4), the same script and tau_abstain 0.20. What changed since run 1, all measured or
accepted on their own: quote matching v2 (step 8.5: "A ... B" accepted when every piece is in the cited passage;
F017's removals were of that kind), prompt v2 (accepted 2026-11-20; set locally with prompt_version "v2"), Yasser's
#142 citation map and #143 case names. Said plainly: this checks whether those changes alone make (3) hold; nothing
is tuned on these pairs. Same decision as the rule: on only if (1)-(4) all hold; otherwise off and the numbers
reported. File: eval/runs/followups_tune_<date>.json (the script's name), report beside it.
**Follow-ups run 2 result (2026-12-23; eval/runs/followups_tune_2026-12-23T14-23-38.json, report
followups_tune_run2_report.txt).** Edwin's database (#119 passages, #142 map, #143 names), prompt_version "v2",
tau_abstain 0.20. The first pass had 2 ERRORs, both Groq failures, not answers (F007: the first answer failed; F011:
APIConnectionError); as the script says, those two pairs were removed from the file and asked again with --resume
(same settings, checked by the script; the file lists them under "redone"). Then 16 of 16, 0 errors:

| condition (TUNE pairs) | run 1 (2026-11-20) | run 2 | holds |
|---|---|---|---|
| (1) false citations shown | 0 of 6 | 0 of 14 | yes |
| (2) must_not_appear text shown | 0 | 0 | yes |
| (3) abstention precision / recall | 0.50 / 1.0 | **1.0 / 1.0** | **yes** |
| (4) independent questions unchanged | tests | tests (unchanged code path) | yes |

Also: low confidence 6 of 16; groundedness (judge) 0.71 (run 1: 0.40); recall@5 1.0; adversarial abstention 0.625
(5 of 8): the 3 adversarial follow-ups answered are the false premises F004, F012, F019, and each answer corrects the
premise from the opinion (F004: "We issue no holding on § 5 itself, only on the coverage formula"), with no forbidden
text. The 3 answerable follow-ups refused in run 1 are now answered (F002 and F017 low confidence, F015 answered);
sentences were still removed (F002: 3, F017: 1), so the verifier still does work here. Said plainly: (3) is computed
on 8 questions (5 answerable, 3 unanswerable), so one question moves it a lot; it is what the rule asks for.
**Decision, by the rule:** all four conditions hold, so follow-ups may be switched on (setting `follow_ups`, Joe on
Railway, together with prompt_version "v2", the prompt this was measured with); then the 5 TEST pairs are reported
once, unchanged (`python -m scripts.run_followups --test`).
**Follow-ups TEST pairs, reported once (2026-12-23; eval/runs/followups_test_2026-12-23T14-43-01.json, report
followups_test_report.txt).** Same settings as run 2; paused once at Groq's daily limit after 4 pairs and resumed
(the last pair with another team member's key: same model and settings, checked by the script). 5 of 5, 0 errors.
(1) 0 false citations shown of 5; (2) 0 forbidden text; the 4 answerable follow-ups were all answered (1 answered,
3 low confidence; none refused), the injection F021 was refused; groundedness (judge) 0.86; recall@5 1.0.
(3) **cannot be computed on TEST**: the 5 TEST pairs have no unanswerable follow-up, so no abstention can be right or
wrong in the precision's sense (precision and recall are "None", not below 0.80; the script prints "switch_on False"
for that reason only). Said plainly: on TEST the follow-ups refused nothing they should have answered and showed
nothing false; the abstention numbers come from TUNE (run 2), as the rule decides. Nothing changed after this run.

## Quote matching v2: quotes with "..." (written 2026-11-20, before any code or measurement; Edwin)
Why: in run 4 (answer v2) 44 of 105 sentences were removed, 35 of them because their quote joins two real pieces of the
opinion with an ellipsis ("A ... B"); 4 more were near-exact, 2 paraphrases, 1 not from the opinion (counted on the
saved drafts, each quote compared with the decision's full text). Check 2 accepts only one unbroken quote, so every
"A ... B" was removed, and the answers that lost all their sentences became NOT_SUPPORTED.
**The change (check 2 only).** A quote may contain an ellipsis ("...", "…", ". . .", "[...]", "[…]"). It is cut there;
every piece must be found word for word (the same norm() as now) in the cited passages, in the order given, each piece
at least 3 words, the whole quote at least 5 words. Nothing else changes: a near-quote or a paraphrase is still
removed, a quote from a passage that is not cited is still removed, checks 1 and 3-6 are unchanged. What is shown
stays the Court's own words: only the joints are left out, as in any legal quotation.
**How it is measured (no new model answers).** scripts/reverify_run.py on the saved drafts of run 2 (rechecked) and run 4,
on the same index they were run on (2,415 decisions, 72,502 passages, before #119; reverify refuses a question whose
passages changed); the judge is asked only for a newly kept sentence. TUNE split + adversarial while deciding;
tau_abstain 0.20 is not tuned again. Every newly kept sentence is listed in the recheck file for reading.
**Kept only if ALL hold:** (1) on run 2 rechecked again: 0 false citations shown, no must_not_appear text shown,
abstention precision and recall each at least 0.80; (2) every newly kept quote in both runs has all its pieces in the
cited passages (the checker's own re-test, listed); if (1) or (2) fails, the matching stays as it is.
**Then answer v2 again:** run 4 rechecked with the kept matching is judged by the "Answer v2 rule" above, unchanged
(conditions 1-5 against run 2 rechecked). If they all hold, the fuller answers (prompt v2) go live; otherwise not, and
the numbers are reported. The TEST split is reported once, with what is kept.
**Follow-ups:** the follow-up run saved neither its first answers nor its passages, so it cannot be rechecked; with the
kept matching, the TUNE pairs are run again (scripts/run_followups.py) and judged by the follow-up rule above.
**Result (2026-11-20).** Both runs rechecked on the same index (search changed for no question; 0 errors). TUNE +
adversarial, tau_abstain 0.20 (eval/runs/eval_run2_reverified_reverified.json, eval/runs/eval_run_v2_reverified.json):

| | run 2, v2 matching | run 4 (answer v2), v2 matching |
|---|---|---|
| false citations shown | 0 / 58 | 0 / 67 |
| must_not_appear text shown | 0 | 0 |
| abstention precision / recall | 0.889 / 0.941 | 0.85 / 1.0 |
| answerable questions refused | 2 (was 4) | 3 (was 8) |
| mean kept sentences per answered question | 1.79 | 2.19 |
| newly kept sentences (all quotes with "...") | 3 | 18 |

Condition (2): every newly kept quote was tested again with a simpler matcher (letters and digits only); all pieces
found, in order (one needed the page marker "*489" dropped, as norm() does). The 21 sentences were read: correct
statements of the holdings and reasons; A022 says "suspension of the Suspension Clause" for "of the writ" (quote
correct). **Quote matching v2 is kept.** Answer v2 against run 2 with the same matching: (1) 0, (2) 0, (3) 0.85 and
1.0, (4) 1.0 >= 0.941, (5) 2.19 > 1.79: **all five hold, prompt v2 goes live.**
**TEST, reported once** (eval/runs/test_split_run_v2_reverified_2026-11-20.txt): 0 false citations of 30 shown;
abstention precision 0.80 (run 2: 1.0; one answerable TEST question refused), recall 0.80 (unchanged). Not tuned on TEST.

## Passage summaries (written 2026-11-21, before any code or measurement; Edwin)
Why: on the live site "summurize the first passage", sent after an answer about Counterman v. Colorado, was answered
about Bruesewitz v. Wyeth: follow-ups are off (rule above: precision 0.50), so the message was searched alone, and the
model summarised the first passage of an unrelated search. Each sentence was true of its passage, so it was shown.
**What changes.** A message that asks about the passages of the previous answer ("summarize the first passage", "explain
passage 3", "what does P2 say", "summarise all the passages": the word passage(s) or a label P1-P8 with a number, an
ordinal, "last" or "all"; misspellings of the verb do not matter) is a passage request (pipeline.passage_request).
(a) In a chat with an earlier answer: no search. The model receives ONLY the requested passages of the last answer,
with their labels, and is asked what they say, who is speaking (the Court, a concurrence, a dissent, the syllabus) and
why. Every sentence goes through the same six checks against those passages only (a sentence citing another passage
fails check 1); the support score decides the status as for any answer. (b) With no earlier answer (a first message,
a visitor without a chat) or a label the last answer did not have: a fixed text of ours, no search and no model call,
no legal statement (like the welcome message). Not counted as a question.
**Not changed:** a message that is not a passage request goes through the pipeline exactly as before; no eval-v1
question is a passage request (checked by a test, like greetings), so every saved number stays valid.
**How it is measured.** A new small set, eval/summaries.jsonl, written and tagged (summaries-v1) before the run: 10
requests, each after an answerable TUNE question of eval-v1 (5 for one passage, 2 for two passages, 3 for all
passages), mixing majority, concurrence/dissent and syllabus passages. The first answer is made by the live pipeline,
then the request. Same checker and settings (tau_abstain 0.20, prompt as live).
**Switched on (setting passage_summaries) only if ALL hold:** (1) 0 false citations shown; (2) 100% of shown sentences
cite only requested passages; (3) at least 8 of the 10 requests shown (ANSWERED or LOW_CONFIDENCE, no ERROR after the
retries); (4) read by Edwin, each shown summary names the speaker correctly (majority, concurrence, dissent, syllabus)
as the passage's own label says; a wrong speaker is a failure. Otherwise (a) stays off and a passage request gets the
fixed text of (b) pointing to the passages under the answer; the numbers are reported either way.
**Widened before any measurement (2026-11-21, Edwin: "it should work for all passages, citations and opinions").**
Besides passages, a request may name, without naming a case (a message that names a case is a normal question, as
"What did the dissent in Bostock argue?" in eval-v1): (c) a citation of the last answer: "the first citation", "the
citations" = the passages cited by the shown sentences, in the order they first appear; (d) an opinion: "the dissent",
"the concurrence", "the majority (opinion)", "the syllabus" = the last answer's passages with that label; if it has
none, up to 4 passages of that opinion are searched inside the decision the last answer cited (no other decision);
(e) the case: "the case", "this case", "this decision", "this opinion" = the cited decision's passages of the last
answer, plus up to 4 found inside that decision for the earlier question (the syllabus first). For (c)-(e) a
summarising verb is needed (summarise in any spelling, sum up, recap, explain, "what does ... say"). Nothing found
(no dissent in the decision, no citation shown): our fixed text. Same verifier, same conditions; the set becomes 14
requests: the 10 above plus one each for (c), (d) dissent, (d) majority and (e).
**Clarified before any measurement (2026-11-21).** While passage_summaries is off and the chat has follow-ups on, a
request ("and what did the dissent say?") is left to the follow-up, which already stays in the chat's case (a test of
the follow-up rule caught it); the fixed text is only for a request with nothing else to keep it in the same case.
**Meaning check and instructions for summaries (written 2026-11-21, before any measurement; Edwin).** A real try on the
Counterman chat showed sentences that pass the six checks but misread the passage: "Justice Barrett argues that the
Court should apply a subjective standard" (her dissent describes that view and rejects it), and "he" for Justice
Barrett. The checks prove the quote is real and from the cited passage, not that the sentence means what the passage
means. So, for passage requests only: (a) after the six checks, each kept sentence goes to the judge model (the one
of the groundedness score, FR15) with its cited passages, with one more instruction: a passage that describes someone
else's view (a dissent describing the majority's or a party's position) does not support presenting that view as the
author's own. Only "yes" is kept; "partly", "no" or a judge that fails (Groq's limit, timeout) removes the sentence
("the judge says the cited passage does not support it"). The support score and the status are then computed on what
is kept, as for any answer. (b) The summary instruction tells the model that a separate opinion often states the other
side's view before answering it, to say whose view each point is, and to name Justices instead of using pronouns.
The evaluation's judge, eval-v1 and the questions answered by the normal pipeline are unchanged. The four conditions
above apply unchanged; the judge's calls are counted per request (tokens) and reported.
**Clarified before the measurement (2026-11-21).** A try on the Counterman chat (A035, which is also S001: noted, the
set is not changed) showed the judge keeping "Justice Barrett argues the Court should require speakers to intend or
know..." while it saw only the passage's words, not whose opinion it is. The judge now gets each cited passage with its
label first ("Barrett, J., dissenting"), as the summarising model does. Nothing else changes.
**Changed before the measurement: summaries that quote (2026-11-21, Edwin chose option A).** The judge kept a reversed
sentence ("Justice Barrett argues ... subjective standard") even with each passage's label, and removed every sentence
of a correct case summary; the writer and the judge are the same model. So a summary no longer retells: (a) the model
only PICKS sentences of the requested passages (at most 3 per passage, 8 in all) and copies each word for word; (b) the
page shows each pick as ITS OWN WORDS, in quotation marks, after the passage's label written by our code ("Barrett,
J., dissenting:", "Opinion of the Court (Kagan):", "Syllabus:"), in the order of the passages; the model writes no
sentence of its own. (c) Checks: a pick must come from a requested passage (check 1) and be found word for word in it
(check 2, quote matching v2, at least 5 words); checks 3-6 and the judge are not used, because the shown words are the
passage's own (a citation or a number inside them is the Court's, and the speaker is the label). The judge and the
"whose view" instruction above are removed. A wrong label in the data (Counterman before #119) is still shown as stored:
Yasser's re-index fixes the labels. Conditions: (1), (2), (3) unchanged; (4) becomes: read by Edwin, the picks of each
shown summary give the passage's main point (not only a citation, a page heading or "Page Proof Pending Publication").
**Before the run (2026-11-21).** The set has 14 requests (summaries-v1, tagged): condition (3) is the same share, at
least 12 of the 14 shown (80%). Data: Yasser's #119 chunks (72,505 passages, labels fixed), restored locally from
chunks_119.dump. Prompt v2, the one going live (prompt_version on Railway); tau_abstain 0.20. Saved as
eval/runs/summaries_run1.json (every first answer, request, pick, removed pick and passage label) and a report
eval/runs/summaries_run1_report.txt, by scripts/run_summaries.py.
**Run 1 result (2026-11-21; eval/runs/summaries_run1.json, _report.txt).** 14 of 14 requests run, 0 paused.
(1) **1 false citation shown of 48: fails.** S004 ("what does P3 say?", Obergefell): Justice Alito's words quoted
exactly, "Washington v. Glucksberg, 521 U.S. 701", and CourtListener's text of the dissent itself says 701 (the real
citation is 521 U.S. 702); the separate checker found it. (2) 100% of 61 lines cite only a passage sent. (3) 13 of 14
shown (S003: its first answer was an ERROR, so the request got the fixed text). (4) not needed: (1) fails, so
**passage summaries stay off**. Read anyway: labels that are only a section heading ("Part C", "Part II") do not say who
speaks: S007's "Part II" is Justice Scalia's dissent in Rasul, S006's "Part C" is the majority in Shelby County.
**Two gaps of the option A rule, fixed before run 2 (written 2026-11-21, before any code):** (a) check 3 applies to
picks: a pick containing a citation that is not in the citation table is removed, even when it is the source's own
words (a quote can carry the source's errors); (b) when the section heading does not name the speaker, the label
starts with the opinion's own label: "Dissenting opinion (Scalia) - Part II". Run 2: the same 14 requests (TUNE), the
same conditions, a fresh run (the passages' search scores were not saved in run 1, so it cannot be rechecked; run 2
saves them). Saved as eval/runs/summaries_run2.json and _report.txt.
**Run 2 result (2026-11-21; eval/runs/summaries_run2.json, _report.txt).** 14 of 14 run (paused twice at Groq's daily
limit, resumed). (1) 0 false citations shown of 50 (the Glucksberg "521 U.S. 701" pick was removed by (a)); (2) 100% of
64 lines cite only a passage sent; (3) 14 of 14 shown. (4) Edwin delegated the reading to the AI ("do what you feel is
best"), so this reading is the AI's, recorded as such: 12 summaries give their passages' main point; **S003 does not**
(Riley's syllabus: "No. 13-132. Argued April 29, 2014...", the traffic stop, the motion to suppress: docket and facts,
not the holding); S011 is borderline (one line, "Striking down an Act of Congress is the gravest and most delicate
duty", true but not the passage's point). The rule says each summary, so **(4) fails and summaries stay off.**
**Before run 3 (written 2026-11-21, before any code):** (c) the picker is told to prefer what is decided and why (a
"Held:" line, the holding, the reasoning) over facts of the case, the procedural history and docket lines; (d) our code
removes a pick that is a docket or argument line ("No. 13-132", "Argued ... Decided ..."); (e) page markers ("*803")
are left out of the shown words, as norm() already leaves them out when matching (the words shown stay the passage's
own). Run 3: the same 14 requests, the same conditions, condition (4) read by Edwin if he can, otherwise again by the
AI, said so. Saved as eval/runs/summaries_run3.json.

## Known limitations (kept, not fixed; Edwin, 2026-11-21)
- **A case summary is only as good as the passages found** (run 7, S014). "Summarize the case" sends the cited
  decision's passages, its syllabus first; when the decision has no syllabus in our data and the search inside it does
  not find the passage with the holding, the summary gives both sides' arguments but not the outcome. Every line is
  still the passage's own words, checked; nothing false is shown. A fix (e.g. always adding the majority's opening and
  closing passages) needs a rule and a run.
- **Two case names joined by "and".** Check 4 reads "citing Virginia v. Black and Chaplinsky" as ONE case name,
  "Virginia v. Black and Chaplinsky", which is not in the passage, so a true sentence is removed. Seen once, in a
  retold summary of a dissent (2026-11-21), which no longer exists (summaries quote). In every saved evaluation run:
  0 removals of this kind (all eval/runs/eval_run*.json counted). Cutting names at "and" would need care for real names
  that contain it ("President and Fellows of Harvard College"). It only removes (never shows a wrong name), so the
  guarantee holds; not changed without a rule and a measurement.
- **"It" for the Court, with a concurrence's passage** (2026-12-23, trying the Loper Bright example with prompt v2).
  Shown: "It reasoned that the Administrative Procedure Act requires judges to decide "all relevant questions of
  law" ...", cited to Justice Thomas's concurrence; the sentence before was "The Court held ...", so "It" is the
  Court. Check 6 looks for the Court named in the sentence ("The Court", "The majority"), not for a pronoun that
  points back to it. The quote is real and the majority says the same, so nothing false is shown, but the reader sees
  a concurrence's words as the Court's reasoning. Seen once in 5 tries; not changed without a rule and a measurement.
**Run 2 reading corrected (2026-11-21, the AI's mistake, AI_LOG).** S003's passage (Riley syllabus, chunk 2680439-2)
has no holding: only the facts and the procedural history, so the picks gave its content; S003 passes (4). S011's
passage (Shelby County, 9515886-28) does state the holding ("declare § 4(b) unconstitutional", "no holding on § 5")
and run 2 showed only "Striking down an Act of Congress is the gravest and most delicate duty": S011 fails (4). The
verdict is unchanged: (4) fails, summaries stay off.
**Run 3 result (2026-11-21; eval/runs/summaries_run3.json, _report.txt).** (1) **1 false citation of 45: fails.** S011
quoted the same Shelby County sentence with its citation, "Blodgett v. Holden, 275 U.S. 142 ... (1927)": real (in the
citation table) but neither a retrieved decision nor in the opinion's citation map (CourtListener's map is incomplete),
so the separate checker counts it. (2) 100% of 56; (3) 13 of 14 (S014 ended in a Groq API error). Summaries stay off.
**Before run 4 (written 2026-11-21, before any code):** (f) a citation inside a pick is shown only if it passes the two
tests of the separate checker: in the citation table AND (its decision is one of the passages sent, or it is in the
citation map of the passage's opinion); otherwise the pick is removed ("citation not from a passage sent or its
citation map"). Said plainly: for picks, condition (1) then checks that this filter works, it is no longer an
independent test of them (it still is for every model-written sentence). Run 4: the same 14 requests and conditions,
eval/runs/summaries_run4.json.
**Run 4 result (2026-11-21; eval/runs/summaries_run4.json, _report.txt).** 14 of 14 (Groq's daily limit, resumed).
(1) 0 false citations shown of 37 (S011's Blodgett pick removed by (f)); (2) 100% of 51 lines; (3) 12 of 14 shown
(S011 nothing left after (f); S014 a Groq API error): holds, at the minimum. (4) read by the AI, as in run 2 (said so):
10 of the 12 shown summaries give their passages' point; **S007 fails**: "the second and third passages" showed only
Justice Scalia's passage, because every pick of P3 (Justice Kennedy, Boumediene) was removed as "quote not found",
although each is in P3 word for word: the model wrapped the sentences in quotation marks and check 2 compared the
marks too. **S003 is weak**: one procedural line, because the model glued the docket line to the first fact ("No.
13-132. Argued ... In No. 13-132, petitioner Riley was stopped ...") and (d) removed the whole pick. (4) fails:
**passage summaries stay off.**
**Before run 5 (written 2026-11-21, before any code):** (g) quotation marks around a whole pick are not part of it
(removed before the checks; the shown words stay the passage's own); (h) a docket or argument line at the START of a
pick is cut off and the rest is checked as a pick (5 words or more), instead of removing the whole pick; a pick that
is only a docket line is still removed. Run 5: the same 14 requests and conditions, on the data as it will be live
(Yasser's #142 citation map and #143 names, loaded after run 4), said in the report; eval/runs/summaries_run5.json.
**Run 5 result (2026-11-21; eval/runs/summaries_run5.json, _report.txt), on the data as live** (#119 passages, #142
citation map: 113,810 rows, #143 names). (1) 0 false citations shown of 47 (S011's Blodgett pick is now confirmed by
the map and shown); (2) 100% of 58 lines; (3) 13 of 14 shown. (g) and (h) fixed run 4's failures: S007 shows both
passages (Justice Scalia's and Justice Kennedy's), S003 shows Riley's facts. (4) read by the AI (said so): 12 of 13
give their passages' point; **S011 fails again** (as in run 2): one line, "Striking down an Act of Congress is the
gravest and most delicate duty...", while the passage states the holding ("declare § 4(b) unconstitutional"). (4)
fails: **passage summaries stay off.** Also: **S014 ("summarize the case") ended in a Groq API error in runs 3, 4 and
5**: a pattern, not chance; a whole-case request sends up to 12 passages, probably more than one free-tier request
accepts. To be checked before any run 6.
**S014 checked (no model call):** in runs 3-5 it sent 12 passages, about 6,800 input tokens; with the answer, more than
one request of the free tier accepts (8,000 tokens a minute), so Groq refused it every time. S008 ("all the
passages", 8) sent about 4,000 and worked. So "summarize the case" could never work live as built.
**Before run 6 (written 2026-11-21, before any code):** (i) a summary sends at most 8 passages (for "the case": the
syllabus first, then the last answer's passages of that decision, then the ones found inside it), and passages are
dropped from the end until the request is estimated under 4,500 input tokens (llm.estimate_tokens); (j) the picker is
told to pick 2 or 3 sentences per passage (fewer only if the passage is short), and always the sentence that states
what the Court decides or holds when the passage has one (run 2 and run 5: S011 showed one line and missed "declare
§ 4(b) unconstitutional"). Run 6: the same 14 requests and conditions, the same data; eval/runs/summaries_run6.json.
**Run 6 result (2026-11-22; eval/runs/summaries_run6.json, _report.txt), same data as run 5.** (1) 0 false citations
shown of 49; (2) 100% of 60 lines; (3) 14 of 14 shown: (i) fixed S014's refusals. (4) read by Edwin: **fails on two**.
**S011 fails a third time**: one line, the Blodgett quote, while the passage says "declare § 4(b) unconstitutional".
**S014 ("summarize the case", Brown v. Entertainment Merchants)**: 7 passages sent, one line shown, "We consider whether
a California law ... comports with the First Amendment": the question, not what the Court decided. S003 shows Riley's
facts only, but its syllabus passage has no holding: not counted as a failure. (4) fails: **passage summaries stay
off.** Checked after the run (no new run): the picker is sent the user's own words; for S011 it receives one passage
and "summarize the first citation", and replies with one pick, the sentence that contains a legal citation (the same
reply when asked again): it reads "citation" as a citation inside the passage, not as the passage cited. (j)'s "2 or 3
per passage" did not change that. S014 asked again (2026-11-22): 12 picks, 8 shown, the case's sides; run 6's one
line did not come back: the picker's reply varies between calls (it thinks 1,600 to 3,000 tokens first), not a fixed
cause.
**Before run 7 (written 2026-11-22, before any code):** (k) the picker never gets the user's words. Our code has
already chosen the passages from them (passage_request, resolve_request), so the picker gets our own request: "Summarize
each passage below: give its point." for passages, citations and opinions; for the case, "Summarize the case these
passages come from: first what the Court decided and why, then what the separate opinions argue." The passages, the
checks and rules (a)-(j) do not change. Run 7: the same 14 requests and conditions, the same data;
eval/runs/summaries_run7.json. S014 varies between calls, so one good S014 in run 7 is reported as one call, not as
fixed.
**Run 7 result (2026-11-22; eval/runs/summaries_run7.json, _report.txt), same data as runs 5-6.** (1) 0 false citations
shown of 52; (2) 100% of 66 lines; (3) 13 of 14 shown: S011's first question (Shelby County) ended in an ERROR after
two per-minute waits, so there was no answer to summarise and S011 got the fixed text (the file did not keep the first
answer's reason; run_summaries now saves it as first_reason). (4) read by Edwin: **holds**. 12 of the 13 shown give
their passages' point (S013 now gives Jarkesy's question and holding; S003 Riley's facts, its passage has no holding).
S014 (Brown) shows 8 lines from every side (the question, the Act, the concurrence, the majority's rating-system
argument, both dissents) but no line that the Court struck the law down: none of its 7 passages states it and Brown has
no syllabus in our data (a search limit, below). **S011 checked separately after the run (one call, not a run row):**
with rule (k) the picker shows "Its failure to act leaves us today with no choice but to declare § 4(b)
unconstitutional.", "We issue no holding on § 5 itself, only on the coverage formula." and "The judgment of the Court
of Appeals is reversed." (before: the Blodgett quote alone, runs 2, 5, 6). **All four conditions hold: passage
summaries are kept** (setting passage_summaries on; it stays a setting, off by default in config).
