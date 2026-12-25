"""Command line: `python -m copilot "Why are Halifax parcels late?"`, `serve` or `export`."""

from __future__ import annotations

import argparse
import json


def show(event: dict) -> None:
    if event["type"] == "tool":
        print(f"  [{event['name']}] {json.dumps(event['input'])}" + ("  failed" if event["error"] else ""))
    elif event["type"] == "answer":
        print(f"\n{event['text']}\n")
    else:
        print(f"\nNo answer: {event['reason']}\n")


def chat(first: str | None) -> None:
    from .agent import Agent
    from .database import build
    from .tools import Toolbox

    agent = Agent(Toolbox(build()))
    question = first
    while True:
        try:
            question = question or input("Ask> ").strip()
        except EOFError:
            break
        if not question:
            break
        for event in agent.ask(question):
            show(event)
        question = None
        if first:
            break
    for p in agent.toolbox.proposals:
        print(f"Waiting for approval: {p['action']} for {', '.join(p['shipment_ids'])}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="copilot")
    parser.add_argument("question", nargs="?",
                        help="a question, 'serve' for the web page, or 'export' to rebuild web/data.json. "
                             "Leave out to chat")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.question == "serve":
        import uvicorn

        uvicorn.run("copilot.server:app", host="127.0.0.1", port=args.port)
    elif args.question == "export":
        from .export import write

        print(f"wrote {write()}")
    else:
        chat(args.question)


if __name__ == "__main__":
    main()
