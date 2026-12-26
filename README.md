# Fraud First Aid

A web app that helps people in Pakistan in the first minutes and weeks after
money is stolen from their bank account.

> This is a learning project. It gives general information, not legal advice,
> and it never promises that money will be returned. All people and cases in it
> are made up.

## Progress

| Stage | What it adds | Status |
|---|---|---|
| 1 | Project structure, health check, first call to Qwen | Done |
| 2 | Official rules in ChromaDB, with search | Done |
| 3 | LangGraph agent and its tools | Planned |
| 4 | Screens connected to the agent | Planned |
| 5 | Approval, complaint letter and case page | Planned |
| 6 | 20 test cases and a score table | Planned |
| 7 | Docker Compose and architecture diagram | Planned |

## How it fits together

```mermaid
flowchart LR
    Browser --> Next["Next.js server"]
    Next --> API["FastAPI (Python)"]
    API --> Ollama["Ollama (Qwen, on this PC)"]
    Search["Rule search (command line for now)"] --> Chroma[("ChromaDB")]
    Search --> Ollama
```

The browser only talks to Next.js. The AI model runs on your own computer, so
what a victim types is not sent to an outside AI company.

| Folder | What is in it |
|---|---|
| `ai/` | Python service: settings, model connection, health check, rules and search |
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

The commands say `npm.cmd` because Windows PowerShell blocks plain `npm` by
default. On other systems, use `npm`.

- http://localhost:3000 shows the emergency steps. They work without any AI.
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
```

`pytest` runs without Ollama and without the rules file. `try_qwen` calls the
real model in English and Urdu, then checks JSON output and tool choice.
`try_search` asks 176 questions and checks that the right rule is found.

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
  tonight. Where is a vet?" does. The agent in Stage 3 must notice this.
- One real question got no rule: "I paid a deposit for a flat that does not
  exist." The agent should search again in other words before it gives up.
- ATM claims follow separate SBP instructions that are not collected yet.
