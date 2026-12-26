# Fraud First Aid

A web app that helps people in Pakistan in the first minutes and weeks after
money is stolen from their bank account.

> This is a learning project. It gives general information, not legal advice,
> and it never promises that money will be returned. All people and cases in it
> are made up.

## What it does

You tell it what happened. An agent then works through the case by itself: it
searches the official rules, looks up the bank, works out the deadline, drafts a
complaint letter and saves the case.

Nothing is sent without the customer's yes. They can then email the letter, for
now only to a fake bank inbox on this PC, or open WhatsApp with a short message
already written and press Send themselves.

After that a second agent keeps working on the case. It reads the bank's reply,
updates the case and drafts the next message, which again waits for a yes. A
daily summary shows where every complaint stands.

## How it fits together

```mermaid
flowchart LR
    Browser --> Next["Next.js server"]
    Next --> API["FastAPI (Python)"]
    API --> Agent["LangGraph agent"]
    Agent --> Ollama["Ollama (Qwen, on this PC)"]
    Agent --> Chroma[("ChromaDB: rules")]
    Agent --> SQLite[("SQLite: cases")]
```

The browser only talks to Next.js. The AI model runs on your own computer, so
what a victim types is not sent to an outside AI company.

### The agent

```mermaid
flowchart LR
    S["remove_secrets"] --> C{"choose_tool (Qwen)"}
    C -->|"up to 6 times"| T["run_tool"] --> C
    C -->|"done"| E["explain (Qwen)"] --> K["check_sources"] --> F["finish: letter, save"]
```

- **Qwen decides** which tool to use next, what to search for, when it has
  enough, and which of the found rules fit.
- **Code decides** everything that must be right: secrets are removed first,
  dates come from the form, invented rules are dropped, and in English each rule
  is shown in checked wording that the model cannot change.

| Folder | What is in it |
|---|---|
| `ai/` | Python service: settings, rules, search, agent and case storage |
| `web/` | Next.js website and its server routes |
| `docs/` | [Requirements](docs/requirements.md), [design](docs/design.md), [design review](docs/design-review.md) and [official sources](docs/official-sources.md) |

## Run it (Windows PowerShell)

You need Node.js 26, Python 3.13 and [Ollama](https://ollama.com) 0.31.2 or newer.

**1. Download the models**

```powershell
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
```

If your graphics card has less than 8 GB, try `qwen3.5:4b`.

**2. Start the AI service**

```powershell
cd ai
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --port 8000 --no-access-log
```

To use another model, change `CHAT_MODEL` in `ai/.env` and restart.

**3. Start the website** in a second terminal

```powershell
cd web
npm.cmd install
copy .env.example .env.local
npm.cmd run dev
```

**4. Start the fake bank inbox** in a third terminal, to try the email button

```powershell
cd ai
.venv\Scripts\python -m app.fake_inbox
```

Emails arrive as files in `ai/var/inbox`. After you have sent a letter, let the
fake bank answer, and watch the case page change by itself:

```powershell
cd ai
.venv\Scripts\python -m app.fake_bank refusal
```

Other answers: `received`, `documents`, `accepted`, `scam`, or your own text in
quotes.

The commands say `npm.cmd` because Windows PowerShell blocks plain `npm` by
default. On other systems, use `npm`.

- http://localhost:3000 shows the emergency steps. They work without any AI.
- http://localhost:3000/report starts the agent. It needs the rules, see below.
- http://localhost:3000/status shows whether the AI service and model are ready.

## Search the official rules

This needs `ai/data/rules.json` and the saved documents. They are not in the
repository: [official sources](docs/official-sources.md) explains why and how to
make them. From the `ai` folder:

```powershell
.venv\Scripts\python -m app.rules
.venv\Scripts\python -m app.search load
.venv\Scripts\python -m app.search "my card was stolen" card
```

1. `app.rules` checks that every rule's words are really in its document.
2. `load` turns each rule into numbers. The old rules stay until the new ones
   are complete. If a load is cut off, the search uses the old rules or says that
   the rules are not loaded. Then run `load` again.
3. A search only looks at rules in force. If even the closest rule is too far
   from the question, it says "I couldn't find an official rule for this."
4. Otherwise it fetches 10, moves up the rules for the same kind of fraud, and
   keeps the best 4.
5. Each rule brings its limits along. A rule about going to the Banking Mohtasib,
   for example, always comes with "not if the State Bank has already closed the
   complaint".

To start clean, delete `ai/var/chroma` and run `load` again.

## Checks

From the `ai` folder:

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m app.try_qwen
.venv\Scripts\python -m app.try_search
.venv\Scripts\python -m app.try_agent
```

`pytest` runs without Ollama and without the rules file. `try_qwen` calls the
real model in English and Urdu, then checks JSON output and tool choice.
`try_search` asks 176 questions and checks that the right rule is found.
`try_agent` runs the whole agent on eight made-up cases, and `try_replies` reads
nine made-up bank replies.

From the `web` folder:

```powershell
npm.cmd run build
```

## Measured results (Stage 1)

`try_qwen` with `qwen3.5:9b` on a laptop with an RTX 5060 (8 GB) and 15 GB RAM:

| Check | Result |
|---|---|
| Where the model runs | 87% graphics card, 13% processor |
| First answer, including loading the model | 10.9 s |
| Later short answers | 0.7 to 1.3 s |
| JSON output and tool choice | Both work |

**Known problem:** Urdu needs care. Asked in Urdu what a bank complaint number
is, `qwen3.5:9b` described a phone number for making complaints, and
`qwen3.5:4b` described a number that comes with the account or card. Both read
well but miss the meaning: a reference number for tracking a complaint. Urdu
answers will be tested separately.

## Measured results (Stage 2)

`try_search` with `qwen3-embedding:0.6b` and 48 rules (45 in force). A question
loses its value as a test once it has been used to improve the search, so there
are four sets. **The first row is the fair score.** Its questions and right
answers were fixed before the first search. After it, five rules were added and
four corrected, which did not change this row.

| Questions | Right rule in the best 4 | Right rule in first place | No rule when none fits |
|---|---|---|---|
| `fresh` (50) | 33 of 40 | 18 of 40 | 3 of 10 |
| `independent` (70), seen in an earlier review | 46 of 54 | 29 of 54 | 9 of 16 |
| `new` (28), seen in an earlier review | 21 of 22 | 16 of 22 | 4 of 6 |
| `used_while_building` (28) | 19 of 21 | 18 of 21 | 7 of 7 |

**Known problems**

- Questions that no rule answers often still get rules. Even "My cat is ill
  tonight. Where is a vet?" does. The agent has to notice this.
- One real question got no rule: "I paid a deposit for a flat that does not
  exist." The agent can search again in other words.
- ATM claims follow separate SBP instructions that are not collected yet.

### Sending

- The model has no send tool and cannot choose a recipient. Only the customer's
  final button sends, and only the exact text they saw.
- A letter with blanks, a PIN or a card number is refused. A double click cannot
  send twice.
- The WhatsApp message leaves out the story. Without a checked bank number, the
  customer picks the chat.

### Reading replies

`read_reply -> (refusal: search the rules again) -> next_message`

- The service looks in the inbox every 3 seconds. It accepts only an email from
  the bank's address that answers an email the app sent.
- Qwen sorts the reply into one of six kinds and must copy the exact words that
  prove it. If those words are not in the reply, it counts as "unclear".
- Code chooses the next step, dates and recipient. After a refusal it drafts a
  complaint to the Banking Mohtasib, or to the State Bank for microfinance.
- A message that asks for a PIN or OTP gives a warning and no draft.

### Daily summary

`/summary` shows each sent complaint: no response, refused, documents needed and
so on, with the days left. A copy for each day is saved from 18:00 on
(`SUMMARY_HOUR` in `ai/.env`), if the app is running. It uses no model.

## Measured results (replies)

`try_replies` with `qwen3.5:9b`: **9 of 9 made-up replies understood**, among them
an Urdu refusal, a scam that asks for an OTP and a text that tries to trick the
model. This is a small test, and it checks the kind of reply, not whether the
best rules were found. On battery, a refusal took about 80 seconds.

## Measured results (agent)

`try_agent` with `qwen3.5:9b` on eight made-up cases: **7 of 8 passed**, in 2 to
21 seconds each. It took 70 to 136 seconds for most cases with the laptop on
battery, before some long model answers were cut.

- **Missed:** a victim who shared an OTP only got the rule about registered
  devices, not the rules on blocking the money quickly.
- `qwen3.5:4b` was tried and is not good enough: it repeated the same search.
- The model once wrote in a letter that the bank had failed, which the victim
  never said. Letters now use the victim's own words.

## Not included

- Bank helplines: none is checked yet, so the app shows "TO CHECK".
- Email to real banks. It needs checked addresses and a real mail account.
- Follow-up questions, Docker and login. Run it on one PC only.
- Secret removal uses patterns. It cannot catch a PIN written out in words.
- Urdu explanations are written by the model, so the checked English is shown
  with them. No lawyer or Urdu editor has checked this project.
