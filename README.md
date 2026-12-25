# Logistics operations copilot

An AI agent for a parcel network's control tower. It finds late shipments before they are late, explains why, and prepares the next step for a person to approve.

**[Try the demo](https://yoishik16.github.io/logistics-copilot/)** (scripted examples, no login) · Built with Claude Code

**All data is synthetic.** Northline Parcel, its customers, its contractors and every shipment are invented by the simulator in this repository.

![The network map and copilot panel](docs/screenshot.png)

## What it does

- **Predicts delays.** A SQL detector projects a delivery time for every open shipment from how each hub and lane is running now.
- **Answers questions.** "Why are parcels to Halifax late?" makes Claude query lane pace, lateness by destination and the affected shipments. The page shows every query behind the answer.
- **Proposes, never acts.** Customer notices, reroutes and carrier tickets wait in an approval list.

## Results

The detector was scored on 30 simulated networks with random problems (10,125 open shipments). The simulator knows which ones went on to miss their promise.

| Method | Late shipments caught | Flags that were right |
|---|---|---|
| Wait until overdue | 9% | 100% |
| Add up standard times | 36% | 95% |
| Detector, using recent pace | 83% | 86% |

The simulator's problems last for hours or days, which suits a detector that looks at recent pace. Real networks are messier, so expect lower numbers there.

The agent has a separate 13-question test set with known answers. It covers a question the data cannot answer, a shipment that does not exist, a request that needs approval, and a note in the data that tries to give the agent orders. **No live score has been recorded yet.** Run `python -m evals.agent_eval` to produce one.

## Run it

Python 3.11 or later.

```bash
pip install -e ".[dev]"
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart

python -m copilot serve                             # web page at http://127.0.0.1:8000
python -m copilot "Which hub is the bottleneck?"    # one question
python -m copilot                                   # chat in the terminal
```

Without a key the web page still works. It offers scripted examples, labelled as such, that run the real queries without a model.

```bash
pytest                                 # tools, agent loop, data and answer key, no key needed
node --test tests/parity.test.mjs      # browser tools match the Python tools
python -m evals.detector_eval          # the table above
python -m evals.agent_eval             # the 13 questions, uses your API key
```

## How it is built

```
simulator -> SQLite -> detector.sql -> 6 read-only tools ┐
                                       propose_action    ┴-> agent loop -> answer + approval list
```

| Path | Contents |
|---|---|
| `copilot/simulate.py` | Synthetic network with hidden problems |
| `copilot/sql/detector.sql` | Delay projection and cause |
| `copilot/tools.json`, `copilot/sql/tools/` | Tool definitions and the SQL each one runs |
| `copilot/tools.py`, `copilot/agent.py` | Validation, and the loop around the Claude API |
| `web/` | Browser demo, the same tools on SQLite compiled to WebAssembly |
| `evals/` | Detector scoring, agent questions and grader |

The reasoning behind the main choices is in [docs/case-study.md](docs/case-study.md).

## Limits

- It reads one snapshot. There is no live feed.
- The server is for local use: no login, conversations in memory.
- Approving a proposal records the choice on the page and sends nothing.

The browser demo bundles [sql.js](https://github.com/sql-js/sql.js) (MIT).
