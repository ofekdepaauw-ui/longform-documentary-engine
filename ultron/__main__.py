from __future__ import annotations

import argparse
from pathlib import Path

from .agent import Agent, AgentConfig, AgentError


def main() -> int:
    parser = argparse.ArgumentParser(description="Ultron: permissioned local repository agent")
    parser.add_argument("prompt", nargs="?", help="Task for Ultron; omit to start an interactive session")
    parser.add_argument("--root", default=".", help="Repository root (default: current directory)")
    args = parser.parse_args()
    agent = Agent(Path(args.root), AgentConfig.from_env())
    try:
        if args.prompt:
            print(agent.run(args.prompt))
            return 0
        print(f"Ultron 0.1 | model={agent.config.model} | endpoint={agent.config.base_url}")
        print("Type /exit to quit. Writes and tests ask for approval.")
        while True:
            try:
                prompt = input("\nYou > ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if prompt.lower() in {"/exit", "/quit"}:
                break
            if not prompt:
                continue
            try:
                print("\nUltron > " + agent.run(prompt))
            except AgentError as exc:
                print(f"Ultron error: {exc}")
        return 0
    except AgentError as exc:
        print(f"Ultron error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
