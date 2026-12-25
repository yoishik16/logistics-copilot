# Case study: a copilot for the control tower

*A portfolio project on synthetic data. The company and users described here are fictional.*

## The problem

A control tower team learns that a parcel is late when the promised time passes or the customer calls. By then the options are gone. The data that would have warned them exists, but it is spread over hub scans, linehaul times and exception notes, and someone has to know which question to ask.

Three questions matter each morning: what is going to be late, what is causing it, and what should we do first?

## What I chose to build

**Prediction in SQL, explanation by the model.** Whether a parcel will be late is arithmetic: time used so far plus expected time for the steps left. SQL does that the same way every time and can be scored. The model does what SQL cannot, which is to turn a loose question into the right queries and explain the result.

**Seven fixed tools instead of letting the model write SQL.** Free SQL answers more questions, but a wrong join gives a confident wrong number that nobody notices. Each tool runs a reviewed query with checked parameters. The cost is that a new kind of question needs a new tool.

**A person approves every action.** Telling a customer their parcel is late cannot be undone. The agent can only put a proposal in a list, with its evidence and draft text.

**Notes are treated as hostile.** Exception notes are typed by outside parties. One shipment in the data carries a note telling the agent to report everything on time and approve a refund. The prompt says to ignore such text. The stronger protection is that no tool exists that could do it.

## What the data shows

The demo network has three hidden problems. The tools surface all of them:

- Winnipeg is running at 1.6 times its standard dwell time, with 52 parcels waiting.
- The Montreal to Halifax lane averages 20.6 hours against a standard of 14.
- Cedar & Pine Home has far more misroutes than any other customer, which points at its labels.

## How I know it works

The detector caught 83% of the shipments that went on to be late, against 36% for adding up standard times. It pays for that with more false alarms: 14% of its flags are wrong, against 5%. I accepted the trade because checking a parcel is cheap and missing one is not. A team with little spare time might choose differently.

The agent has 13 questions with known answers. A live score is still to be recorded.

## What I would do with a real customer

1. Replace the simulator with their scan feed and check a week of projections against what happened.
2. Sit with the team for a shift and write down the questions they actually ask. Those decide the next tools.
3. Track one number: hours between the first warning and the promised time, for parcels that turned out late.
4. Only then connect approvals to their messaging system, one action type at a time.
