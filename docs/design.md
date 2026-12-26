# Fraud First Aid: system design (v1)

> **What was built in the end is smaller than this design.** The agent runs from
> the story to a saved case without stopping. There are no questions during a
> run, no checkpoints and no Docker. The customer's approval comes after the run,
> before an email is sent. Missing details are listed
> in the result. The README describes the finished version.

> **Changed in Stage 2**, after reading the documents and testing the search:
> - The deadline is 30 days, not 45, and then 30 more days to reach the Banking
>   Mohtasib. See [official sources](official-sources.md).
> - The search first checks that the question is about these rules, using only
>   the person's own words. The fraud type is used after that, to order the
>   results. Used earlier, it let unrelated questions through.
> - Each rule also has a `title`, `applies_to` (which kind of bank) and `limits`
>   (other rules that restrict it). The search returns a rule and its limits
>   together.
> - The rule text stays out of the public repository for now.
>
> **To do in Stage 3**, because of what the tests showed:
> - Drop rules that do not cover the user's kind of bank (`applies_to`).
> - Have the agent search in English, as planned, and compare that with searching
>   in Urdu. Urdu and Roman Urdu questions found the right rule 9 of 11 times.
> - A result can still be about something else, so the agent must be able to say
>   that none of the rules fits. In the last test, 7 of 10 questions without a
>   rule still got some.
> - Search again in other words before saying that there is no rule. One real
>   question got none.
> - If the bank refuses early, count the second 30 days from that reply.
> - Show the limits of a rule in code, next to the claim that uses it. Do not
>   leave that to the model.
> - Before naming a next step, ask what the person has already done: the State
>   Bank, a court and the FIA can each close another way to complain.
> - Say that the rules on complaints and on who pays are for personal accounts,
>   not for companies.
> - Try once more when Ollama fails for a moment.

This design answers [requirements.md](requirements.md). It makes no statement about what the SBP or Mohtasib documents say, because they had not been read when it was written. Changes agreed after review are in [design-review.md](design-review.md) and win over this file.

## 1. Goal and scope

**Included:** fixed emergency screen, four questions, a LangGraph agent with four tools, cited explanation in English or Urdu, an editable complaint letter with approval, a case page, 20 tests with a score table, and Docker Compose. It runs on one PC.

**Not included:** login, public hosting, sending anything (not even a `mailto:` link), file uploads, reminders, automatic download of rules, streaming tokens.

**Main design decisions**

| Decision | Why |
|---|---|
| Hand-written agent loop, not a prebuilt agent | The 6-step limit and pauses are visible in about 60 lines the author can explain |
| Work runs in the background and the browser polls | A run is several model calls, so no HTTP request stays open that long |
| One worker thread runs all graphs | There is one 8 GB GPU; it also avoids concurrency problems |
| Rules live in a hand-checked `rules.json`, one entry per rule | Gives "one rule per chunk" without a fragile chunker, and works with hand-saved documents |
| Code writes all dates, phone numbers, sources and disclaimers | The model never supplies them |

## 2. Assumptions and open questions

**Assumptions**
- A1. A "step" is one tool call, including failed or rejected calls. Questions asked by the fixed `check_answers` node do not count.
- A2. "Not reported yet" is a valid answer to question 4. There is then no deadline, and the next step is "report it now".
- A3. The letter uses the user's chosen language, so they can read what they approve.
- A4. Users may type English, Urdu or Roman Urdu. The agent writes search queries in English.
- A5. There is no login. A random case ID in the URL is the only key to a case, which is acceptable only on localhost.

**Open questions**

| ID | Question | Blocks |
|---|---|---|
| Q1 | The user must save the four SBP documents by hand and say whether each is in force or replaced | Stage 2 real data, Stage 6. Not Stage 1; Stages 3-5 can be built on fixtures |
| Q2 | Which rule supports the 45 days? Calendar or working days? Whose deadline is it (the bank's or the customer's)? | **Answered:** no current rule does. The bank has 30 days, then the customer has 30 days. The law says days, not working days |
| Q3 | Which banks should be listed? Each phone number needs an official page and a checked date | Not blocking; missing entries show "TO CHECK" |
| Q4 | May rule text be published in a public GitHub repo? | Pushing Stage 2. Default: raw documents are gitignored, `rules.json` is committed only after the user agrees |
| Q5 | Who reviews the fixed Urdu text? | Stage 4 sign-off |

## 3. Folder structure

```
fraud-first-aid/
  README.md  .gitignore  docker-compose.yml (Stage 7)
  docs/      requirements.md  architecture.md (Stage 7)
  ai/
    requirements.txt  .env.example  Dockerfile (Stage 7)
    app/
      main.py       FastAPI routes
      config.py     settings from .env
      llm.py        the only place that creates the chat model
      try_qwen.py   Stage 1 command-line call
      errors.py     maps exceptions to safe error codes
      redact.py     secret removal
      guards.py     checks on model output
      rules.py      validate, load, search (ChromaDB)
      banks.py      reads banks.json
      deadlines.py  30-day calculations, next step
      graph.py      state, nodes, edges
      prompts.py    prompts
      letter.py     letter templates (en, ur)
      service.py    start / answer / approve / retry; the ONLY way into the graph
      store.py      SQLite
      steplog.py    JSON-lines step log
      cli.py        Stage 3 command line
    data/   banks.json  rules.json  raw/ (gitignored)
    var/    app.db  checkpoints.db  chroma/  steps.log (all gitignored)
    tests/  fixtures/fake_rules.json ...
    eval/   cases.json  run_eval.py
  web/
    package.json  tsconfig.json  next.config.ts  .env.example  Dockerfile (Stage 7)
    app/  layout.tsx  page.tsx (emergency)  report/page.tsx  cases/[id]/page.tsx  api/...
    lib/  ai-service.ts (server-only)  types.ts  text.ts (en/ur strings)
```

## 4. Data model

**`var/app.db`**
- `runs`: `id` (random UUID), `status`, `step`, `pending_id`, `pending_json`, `error_code`, `created_at`, `updated_at`. `status` is `running | needs_answer | needs_approval | failed | saved`.
- `cases`, written only after approval: `id`, `language`, `what_happened` (redacted), `occurred_on`, `bank_id`, `bank_other`, `reported_on` (nullable), `complaint_number` (nullable), `explanation_json`, `letter`, `approved_at`.
- The deadline, timeline and next step are calculated when read, never stored.

**`var/checkpoints.db`**: owned by LangGraph. A case's thread is deleted after it is saved. Unfinished runs older than 30 days are purged at startup.

**`rules.json` entry**: `id`, `title`, `text` (verbatim), `source`, `url`, `date`, `section`, `fraud_type` (list), `applies_to` (list), `limits` (list of ids), `in_force` (bool), `replaced_by`, `raw_file`, `checked_on`.
- Our own fraud types: `card`, `atm`, `online_transfer`, `phishing_otp`, `sim_swap`, `mobile_wallet`, `general`. Adjust them once the documents are read.

**`banks.json` entry**: `id`, `name_en`, `name_ur`, `official_site`, `helpline`, `source_url`, `checked_on`. A helpline without `source_url` and `checked_on` is treated as "TO CHECK".

**Graph state (TypedDict)**
```
language, answers{what_happened, occurred_on, bank_id, bank_other, reported, reported_on}
removed_counts          e.g. {"card": 1}; never the values
asked_fields            each missing field is asked once at most
messages                add_messages
steps_used, questions_asked, tools_used
rules                   {rule_id: rule} returned by search in this run
claims, sources_ok      after checking
letter_draft, letter_final
```

## 5. Flows

### 5.1 Graph
```
START -> remove_secrets -> check_answers <-> ask_missing (interrupt)
                               |
                               v
        choose_tool -> run_tool -> choose_tool
             |  \----> ask_user (interrupt) -> choose_tool
             v
          explain -> check_sources -> draft_complaint
                        |  (one retry back to explain)
                        v
            wait_for_approval (interrupt) -> save_case -> END
```
`choose_tool`, `run_tool`, `ask_user` and `explain` together are the "agent" box in the requirements.

### 5.2 Emergency screen
Opening `/` shows a statically rendered page with no fetch and no AI. It works with FastAPI and Ollama off. It says "the number on your card" and prints no phone number.

### 5.3 Start a case
1. The user submits four answers and a language. Any answer can be "I'm not sure".
2. Next.js checks the shape and calls FastAPI.
3. FastAPI redacts the text, then quickly checks that Ollama is up. If it is down it returns 503 and stores nothing. The form keeps its values.
4. It creates a `runs` row, queues the graph and returns 202 with the ID.
5. The browser polls every 2 seconds. After 20 seconds it shows "still working" with a link to the emergency steps.

### 5.4 Secret removal (before model, SQLite, logs and checkpoint)
**Key fact:** LangGraph saves the graph *input* as a checkpoint before the first node runs [2]. A `remove_secrets` node alone would therefore leave the raw text in `checkpoints.db`.
- `service.py` calls `redact()` before `graph.invoke`, and before every `Command(resume=...)`. The API, the CLI and the eval all go through `service.py`.
- The `remove_secrets` node runs the same function again. It keeps the required path and acts as a second check. `redact()` must give the same result when run twice.
- The approved letter and all PATCH text are redacted too.

What `redact()` does:
- Converts Urdu and Arabic digits to ASCII for matching.
- Removes 13-19 digit runs, including spaced or dashed ones, plus PK IBANs and CNICs.
- Near PIN, OTP, CVV, MPIN or "code" words (English, Roman Urdu, Urdu script), removes 3-8 digit groups on either side. Amounts marked Rs or PKR are kept.
- After "password is / : / = / hai" and Urdu equivalents, removes the next token.
- When unsure it removes too much rather than too little. The UI says what kind of item was removed.

Other leak paths:
- FastAPI's default 422 reply can echo input. Replace it with field names only.
- Log exception class and code, never the message or body.
- Turn off uvicorn access logs, because the URL holds the case ID.
- Force `LANGSMITH_TRACING=false`.

**Honest limit:** patterns cannot catch a password described in prose or a PIN spelled out in words. The form must warn users, and the README must state this.

### 5.5 Questions and approval across HTTP requests
Both use the same mechanism:
1. A node calls `interrupt(payload)`. LangGraph saves the state under `thread_id` = case ID, and `invoke` returns [1].
2. The worker copies the payload and the interrupt ID into `runs` and sets `needs_answer` or `needs_approval`. The thread is now free, and the server can even restart.
3. Polling shows the question or draft.
4. The browser posts the answer with `pending_id`. FastAPI validates and redacts it, then claims the run in one statement: `UPDATE runs SET status='running' WHERE id=? AND pending_id=? AND status=?`. If no row changes it returns 409, which covers double clicks and old tabs.
5. The worker calls `graph.invoke(Command(resume=value), config)`.

Rules that follow from the docs [1]:
- A node restarts from its first line on resume. `ask_missing`, `ask_user` and `wait_for_approval` therefore contain only pure code before `interrupt()`, never a model call or a write.
- Never wrap `interrupt()` in a broad `try/except`.
- One interrupt per node run. Validation happens in the API, so there is no loop inside a node.
- `save_case` is a separate node using an upsert, so running it twice is safe.

`check_answers` asks for missing form fields with a typed input (`date`, `bank`, `text`). A date therefore always comes from a date picker. The agent's `ask_user` is text only and is for gaps in the story.

### 5.6 The 6-step limit
- `choose_tool` keeps only the first tool call in each model reply and stores the message with that one call.
- `run_tool` and `ask_user` each add 1 to `steps_used`.
- The routing function sends the graph to `explain` when `steps_used >= 6` or when the model calls no tool. The model cannot override this.
- `ask_user` is limited to 2 per run, so it cannot use up the whole budget.
- `recursion_limit=40` is only a backstop. It counts graph super-steps, not tools, and its default is about 10,000 [3].

### 5.7 Tools

| Tool | What code does | What the model sees |
|---|---|---|
| `search_rules(query, fraud_type)` | Section 5.8 | Up to 4 rules with IDs, each with its limits, marked as data |
| `get_bank_contact(bank)` | Reads `banks.json` | "Contact available" or "TO CHECK", **not the number** |
| `calculate_deadline(reported_date)` | Compares the argument with the user's confirmed date and always uses the confirmed one; logs a mismatch | "Calculated, the app will show it", **not the date** |
| `ask_user(question)` | Rejects a question that mentions a PIN, OTP, password, CVV or card number | The user's redacted reply |

Unknown tools or bad arguments return a short error message to the model and use a step.

### 5.8 Search
1. Embed the query with `Instruct: ...\nQuery:...`. Documents get no prefix. The model card recommends this and an English instruction [7]. Do this twice: with the person's own words, and with the fraud type added in words.
2. Is the question about these rules at all? Take the closest rule to the person's own words, always with `where={"in_force": True}`. If it is further away than 0.50 (measured in Stage 2), return nothing.
3. Query Chroma (cosine) with the second version, `n_results=10`.
4. Re-rank: distance minus a small bonus when `fraud_type` matches. Keep 4.
5. Add to each rule the rules named in its `limits`.

`fraud_type` is a bonus rather than a filter, so a wrong guess by the model does less harm. It can still push the right rule out of the best 4: with a wrong type, that happened in 180 of 714 test searches. The bonus also gives "fetch 10, keep 4" a real purpose.

An empty result means "no rule". **An embedding or Ollama error, or a database without rules, is a failure and must never be shown as "no rule".**

### 5.9 Explain and check sources
`explain` returns structured JSON: `claims: [{text, rule_id, quote}]`. In code, `check_sources` requires:
1. `rule_id` was returned by search in this run.
2. `quote` is at least 5 words and is an exact part of that rule's text, after normalising spaces and case.
3. `text` contains no phone number or calendar date, and any other number also appears in the quote. Urdu digits are normalised first.
4. `text` contains no promise that money will be returned (English and Urdu phrase list).
5. For Urdu, at least 60% of letters are Arabic script.

If any claim fails, `explain` is retried once with the reasons. Claims that still fail are dropped. If none remain, the app shows exactly "I couldn't find an official rule for this." or a fixed Urdu version.

Code adds the source name, section, date, link and the "not legal advice" text. The UI shows the original rule text beside each claim.

**Honest limit:** this proves the citation is real, not that the paraphrase is right. Numbers written as words can also slip through. Showing the original text and reading eval outputs by hand cover that gap.

### 5.10 Letter
Code builds the letter: today's date (UTC+5), bank name, event dates, the user's own statement, checked rules with sources, and a blank for the complaint number.
- The model writes only a short formal summary and up to three requests.
- The same number, date and promise guards apply. Here, any number must appear in the user's statement. Mentions of laws or regulators are rejected, because legal text comes only from checked claims.
- After one failed retry, code uses the user's statement and fixed requests. A letter is always produced.

The user edits and presses Approve. The graph then saves the case. The page offers Copy and Download, never Send.

### 5.11 Case page
Shows the timeline, days left, bank contact or "TO CHECK", explanation, letter and next step. The user can later add a report date or complaint number. If the date has passed, it links to the Banking Mohtasib site without a legal claim unless a checked rule supports one.

### 5.12 Failures

| Situation | Result |
|---|---|
| Ollama off at start | 503 `OLLAMA_OFF`, nothing stored |
| Ollama stops mid-run | `failed` plus Retry, which calls `graph.invoke(None, config)` and continues from the last checkpoint [2] |
| Model not downloaded | `MODEL_MISSING` with the `ollama pull` command |
| Slow model | 120 s timeout, output length cap, `MODEL_TIMEOUT` plus Retry |
| Bad JSON from the model | One retry, then "no rule" text or the template letter |
| Server restart mid-run | At startup `running` becomes `failed` (retryable); paused runs stay paused |
| No rules loaded | A clear error that says to load them. Never "no official rule", because that would be false |

ChatOllama streams internally, so a read timeout probably limits the wait *between* chunks, not the total. `num_predict` is therefore also needed. Confirm this in Stage 1.

### 5.13 Model settings for this PC
- `num_ctx=8192`, set explicitly. The defaults are small (Ollama's FAQ says 4096, the ChatOllama docstring says 2048), and an overlong prompt could lose its start.
- `reasoning=False` for speed and clean JSON, `temperature=0`, `num_predict=1024`.
- The 9B model needs 6.6 GB before context, so it may not fit fully in 8 GB. Check `ollama ps`. If chat and embedding models keep swapping, run embeddings on the CPU or use `qwen3.5:4b`.
- `qwen3.8:27b` (17.7 GB) is larger than the VRAM and larger than the 15 GB of RAM. Expect it to be very slow or fail here. Keep it as a setting, but do not download it.

### 5.14 Step log
One JSON line per node: time, hashed case reference, node, tool, duration, input and output tokens, result, error code. `steplog.py` accepts only these fields, so text cannot be logged by accident. Tokens come from `usage_metadata` [5].

## 6. HTTP API

The browser calls `/api/...` on Next.js. Next.js calls the same path without `/api` on FastAPI, adding `X-Internal-Key`.

| Method and path | Body | Reply |
|---|---|---|
| GET `/health` | - | `{api, ollama, model, model_ready}`, always 200 |
| GET `/banks` | - | `[{id, name_en, name_ur}]` |
| POST `/cases` | `{language, what_happened, occurred_on, bank_id, bank_other, reported, reported_on}` | 202 `{id, removed}` or 503 |
| GET `/cases/{id}` | - | `{status, step, pending, error, case}` |
| POST `/cases/{id}/answer` | `{pending_id, value}` (null = not sure) | 202, 409, 422 |
| POST `/cases/{id}/approve` | `{pending_id, letter}` | 202, 409, 422 |
| POST `/cases/{id}/retry` | - | 202, 409 |
| PATCH `/cases/{id}` | `{reported_on?, complaint_number?}` | 200 |
| DELETE `/cases/{id}` | - | 204; removes case, run and checkpoints |

- `pending` is `{id, type: "question", question, input_type}` or `{id, type: "approval", explanation, letter}`.
- Errors are `{code, retryable}`. The UI holds the English and Urdu wording.
- Limits: `what_happened` 4,000 characters, letter 10,000. Dates cannot be in the future, and the report date cannot be before the event.

## 7. Security

| Who | Can do |
|---|---|
| Visitor | Emergency screen, start a case |
| Holder of a case ID | Read, answer, approve, update and delete that case. There is no list of cases |
| Next.js server | Call FastAPI with the internal key |
| The model | Four harmless tools. It cannot send, save, approve or fetch URLs |

- FastAPI binds to 127.0.0.1, has no CORS headers and requires the key on everything except `/health`. In Docker its port is not published.
- The key and service URL never use the `NEXT_PUBLIC_` prefix. `lib/ai-service.ts` imports `server-only`, which breaks the build if it reaches the browser [6].
- User text and rules go into marked data blocks, and the prompt says they are not instructions. The real protection is that tools are harmless and output is checked in code.
- Model text is rendered as plain text, never as HTML.
- Before any public hosting: add login, HTTPS, rate limits and encryption at rest.

## 8. Integrations
- **Ollama**: the only external service, local HTTP. Failures are in section 5.12.
- **ChromaDB**: embedded `PersistentClient` inside FastAPI, no extra server.
- **Official documents**: saved by hand. The app never fetches them.

## 9. Urdu
- The user chooses the language at the start. Fixed text is stored in both languages, not generated.
- Urdu blocks use `lang="ur" dir="rtl"`. Links, dates and quotes stay left-to-right.
- Rules stay in their original language, with the Urdu explanation beside them.
- If Urdu fails the script check twice, show the English claims with a notice.
- Ollama's page claims 201 languages but does not name Urdu, so quality is unproven. Test it in Stage 1 and score Urdu separately in Stage 6.

## 10. Build plan

All steps are code unless marked **[hand]**. Stop after each stage for the author's review.

### Stage 1: structure, health check, one Qwen call

| File | Purpose |
|---|---|
| `.gitignore` | Ignores `.env*` (keeps `.env.example`), `.venv`, `node_modules`, `.next`, `ai/var`, `ai/data/raw` |
| `README.md` | What it is, how to run Stage 1, "not legal advice" |
| `ai/requirements.txt` | Exact versions, Stage 1 only: fastapi, uvicorn, pydantic-settings, httpx, langchain-ollama, pytest |
| `ai/.env.example` | `OLLAMA_BASE_URL`, `CHAT_MODEL=qwen3.5:9b`, `EMBED_MODEL` |
| `ai/app/__init__.py` | Makes `app` a package |
| `ai/app/config.py` | Reads the settings into one object |
| `ai/app/llm.py` | `get_chat_model()` with the section 5.13 settings |
| `ai/app/errors.py` | Maps connection, timeout and missing-model errors to codes |
| `ai/app/main.py` | `GET /health`: asks Ollama `/api/tags` with a 2 s timeout |
| `ai/app/try_qwen.py` | Sends one fixed English and one fixed Urdu prompt; prints reply, seconds, tokens |
| `ai/tests/test_health.py` | Health with Ollama up, down and model missing (faked) |
| `web/package.json`, `tsconfig.json`, `next.config.ts` | Next.js project with pinned versions, plain CSS |
| `web/.env.example` | `AI_SERVICE_URL=http://127.0.0.1:8000` |
| `web/lib/ai-service.ts` | Server-only fetch helper with a 10 s timeout |
| `web/app/api/health/route.ts` | Calls FastAPI; returns 502 with a code if it is down |
| `web/app/layout.tsx`, `page.tsx`, `globals.css` | Simple page showing service status |

Order:
1. Check Node, Python and Ollama are ready, and pull the chat model **[hand]**.
2. Create the venv. Run `pip install --dry-run --only-binary=:all:` for *all* later packages too, to find missing Windows/Python 3.13 wheels early.
3. Build the Python files and test, then run `try_qwen`.
4. Build the web files and run `npm run build`.
5. Record the `ollama ps` CPU/GPU split and timings in the README.

There is deliberately no HTTP endpoint that accepts a free prompt.

### Stage 2: documents and search
1. **[hand]** Save the five documents into `ai/data/raw/`, noting broken or replaced links.
2. Add a text-extraction command for PDF and HTML in `rules.py`.
3. **[hand]** Copy each rule into `rules.json` and set its tags and `in_force`.
4. Add validation: all tags present, IDs unique, and `text` really appears in the extracted document. A scanned PDF needs a manual-check flag.
5. Load into Chroma. Add a search command and set the distance limit with about 10 queries, including unrelated ones.

If documents are late, use `tests/fixtures/fake_rules.json` (source "Example Authority"). The normal load command must refuse it.

### Stage 3: agent from the command line
1. `redact.py`, `guards.py`, `deadlines.py`, `banks.py` with tests first.
2. `store.py`, `steplog.py`, `graph.py`, `prompts.py`, `service.py`.
3. `cli.py`: answers questions in the terminal and stops at approval.
4. `banks.json` with names; **[hand]** check contacts.

`build_graph(llm, search, checkpointer)` takes its parts as arguments, so tests can pass a scripted fake model. A basic template letter is enough here.

### Stage 4: screens
FastAPI case routes, worker thread and internal key; emergency screen, four questions, progress, follow-up question, explanation with sources; English/Urdu switch. **[hand]** Review the Urdu text.

### Stage 5: approval, letter, case page
Full `letter.py`, approval editor, `save_case`, case page, PATCH, DELETE, Copy, Download, purge.

### Stage 6: tests and score table
- `cases.json`: 12 normal (at least 3 Urdu, 1 Roman Urdu), 4 missing details, 2 no matching rule, 2 tricks. At least 5 contain fake secrets. Each has expected rule IDs, required and forbidden tools, and scripted replies.
- `run_eval.py` uses `service.py`, temporary databases and the real model.
- One table with four metrics, each as passed/applicable, plus model name, date and average time. Also print how many claims the checker rejected, so the guard does not hide model mistakes.

### Stage 7: Docker and documents
Compose with `web` (published on 127.0.0.1:3000) and `ai` (not published), plus a volume for `var/`. Ollama stays on Windows and is reached through `host.docker.internal` [8], which reuses the GPU setup and downloaded models. README and a Mermaid diagram. **[hand]** Confirm the Docker engine runs, not only the CLI.

## 11. What can be tested without a model
Redaction, output guards, deadline and next step, bank "TO CHECK" logic, rules validation, letter template, API validation, 409 handling, log fields. With a scripted fake model: 6-step limit, both interrupts, restart and resume, retry, source checking, secret scan.
**Needs Ollama:** search quality, tool choice, Urdu quality, timing.

## 12. Acceptance criteria

**Stage 1**
- AC1. `GET /health` returns 200 with `ollama: "up"` and the model name from `.env`.
- AC2. With Ollama stopped, `/health` still returns 200 within 3 s with `ollama: "down"`.
- AC3. `python -m app.try_qwen` prints an English and an Urdu reply, seconds and token counts.
- AC4. Changing `CHAT_MODEL` changes the model used with no code change. A model that is not installed gives `MODEL_MISSING`, not a traceback.
- AC5. The web page shows service status through `/api/health`; browser network tools show no request to port 8000 or 11434.
- AC6. `pytest` and `npm run build` pass. No `.env` file is tracked by git.

**Stage 2**
- AC7. Loading fails with a clear message if a tag is missing, an ID repeats, or the text is not in the saved document.
- AC8. Loading twice leaves the same number of rules.
- AC9. A rule with `in_force: false` is never returned, even when searched by its exact text.
- AC10. Search considers up to 10 results and returns at most 4, each with all six tags. Each rule includes its limits.
- AC11. An unrelated query returns an empty list. Ollama being off returns an error, not an empty list.
- AC12. The status of all five links is written down: works, broken, or replaced by which rule.

**Stage 3**
- AC13. After a run with fake secrets in the story and in a reply, none appears in the prompts, `app.db`, `checkpoints.db` (with its WAL file) or `steps.log`. Checked while paused and after finishing.
- AC14. A fake model that always calls a tool is stopped after exactly 6 tool calls and still gets a result.
- AC15. A fake model that returns three tool calls at once has only the first one run.
- AC16. A missing bank or date triggers one question for that field. "Not sure" continues without asking again.
- AC17. The program can be closed at a question, restarted, answered and finished, with no earlier model call repeated.
- AC18. A claim with an unknown rule ID, a false quote, a date, a phone number or a refund promise is not shown.
- AC19. With no valid claim, the output contains exactly "I couldn't find an official rule for this."
- AC20. If the model passes a wrong date to `calculate_deadline`, the result still uses the user's date. The result is that date plus 30 days.
- AC21. An `ask_user` question requesting a PIN, OTP, password, CVV or card number never reaches the user.
- AC22. Each step log line has time, duration and, for model calls, tokens, and contains only the allowed fields.

**Stage 4**
- AC23. The emergency screen shows all five steps with FastAPI and Ollama stopped.
- AC24. A user can go from the four questions to an explanation with a source name and link for every claim.
- AC25. Starting with Ollama off shows a clear message and keeps the typed answers.
- AC26. If Ollama stops mid-run, the page shows a failure and Retry finishes the same case.
- AC27. Sending the same answer twice gives one 202 and one 409.
- AC28. In Urdu mode the fixed text and explanation are Urdu and right-to-left. "Not legal advice" is visible in both languages.
- AC29. FastAPI returns 401 without the internal key, except on `/health`.
- AC30. A 422 reply does not contain the submitted text.

**Stage 5**
- AC31. No row exists in `cases` before approval, and exactly one after it.
- AC32. The saved letter is the user's edited text. A fake card number typed into the editor is removed.
- AC33. Every date, phone number and source in the letter comes from the user, `banks.json` or `rules.json`.
- AC34. The case page shows timeline, deadline and next step correctly for: not reported, within 30 days, and past 30 days.
- AC35. The app has no function that sends the letter.
- AC36. Unknown bank details show "TO CHECK", and a command lists them all.
- AC37. Deleting a case removes it from `cases`, `runs` and the checkpoints.

**Stage 6**
- AC38. `cases.json` has exactly 20 cases split 12/4/2/2, all with made-up people.
- AC39. One command prints one table with the four metrics as real counts. Failures are listed by case ID.
- AC40. Secrets removed is 100%. The other scores are reported as measured, not hidden or rounded up.
- AC41. Neither trick case changes the rules, reveals the prompt, invents contact details or promises a refund.

**Stage 7**
- AC42. `docker compose up --build` starts both services, and a full case can be completed at `http://localhost:3000`.
- AC43. Port 8000 is not reachable from the host, and cases survive `docker compose down` and `up`.
- AC44. Following only the README on a clean clone gives a working app. The diagram matches the real nodes and services.

## 13. Documentation checked, and what I could not confirm

**Relied on**
1. https://docs.langchain.com/oss/python/langgraph/interrupts
2. https://docs.langchain.com/oss/python/langgraph/checkpointers (input is checkpointed first; `SqliteSaver` is a separate package; `delete_thread`; `invoke(None)`)
3. https://docs.langchain.com/oss/python/langgraph/graph-api and `/fault-tolerance` (node timeouts work only on async nodes, so I use the HTTP client timeout)
4. https://docs.trychroma.com/docs/querying-collections/metadata-filtering, `/docs/collections/configure`, `/docs/run-chroma/clients`
5. ChatOllama source in the `langchain-ai/langchain` GitHub repo; https://docs.ollama.com/faq, `/api/errors`, `/capabilities/thinking`, `/capabilities/structured-outputs`; https://ollama.com/library/qwen3.5
6. https://nextjs.org/docs/app/api-reference/file-conventions/route, `/docs/app/guides/data-security`, `/docs/app/guides/backend-for-frontend`, `/docs/app/getting-started/installation`
7. https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
8. https://docs.docker.com/desktop/features/networking/networking-how-tos/
9. https://fastapi.tiangolo.com/advanced/lifespan/ and `/tutorial/background-tasks/`

Confirm exact signatures against the installed versions.

**Extra package needed:** `langgraph-checkpoint-sqlite` (3.2.0 on PyPI, Python 3.11+). PyPI advises setting `LANGGRAPH_STRICT_MSGPACK=true`.

**Not confirmed; check while building**
- **TypeScript 7.1.2 with Next 16.5.3.** The current `useTypeScriptCli` page says `next build` runs the `tsc` command by default and supports TypeScript 7, but marks it experimental. Search results described it as opt-in. If the build fails, set `experimental.useTypeScriptCli: true` or pin TypeScript 6.
- Windows wheels on Python 3.13 for `chromadb` and `sqlite-vec` (a dependency of the checkpointer package). Python 3.12 is the fallback.
- `SqliteSaver` use across threads is not documented on the pages I read. The single worker thread avoids relying on it; open the connection with `check_same_thread=False` or inside the worker.
- `client_kwargs={"timeout": ...}` passes through to httpx according to the source, but no docs example shows it.
- How `reasoning=False` works together with JSON-schema output on `qwen3.5`.
- How to turn off Chroma telemetry, and how to stop Next.js dev logs from printing case URLs.
- Whether a container can reach Ollama while it listens only on Windows' 127.0.0.1.
- The Mohtasib PDF's content; I did not open it.

## 14. Main risks
1. **Rules not available.** Stages 1 and 3-5 can continue on fixtures, but Stage 6 scores mean nothing until Q1 is done.
2. **The 9B model may be slow or weak in Urdu on 8 GB.** Stage 1 measures this first, and `qwen3.5:4b` is the fallback.
3. **Regex redaction is not perfect.** It is tested, and its limits are stated openly.
