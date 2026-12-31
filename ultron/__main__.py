from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent import Agent, AgentConfig, AgentError


def _print_episodes(agent: Agent) -> None:
    episodes = agent.episode_status()["episodes"]
    if not episodes:
        print("No episodes found.")
        return
    for ep in episodes:
        print(f"  {ep['id']:<24} {ep['mode']:<10} {ep['words']:>4}w  {ep['recorded_lines']}/{ep['lines']} voice  {ep['next_step']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ultron: permissioned local repository and studio agent")
    parser.add_argument("prompt", nargs="?", help="Task for Ultron; omit to start an interactive session")
    parser.add_argument("--root", default=".", help="Repository root (default: current directory)")
    parser.add_argument("--provider", choices=["ollama", "gemini", "custom"], help="Model provider override")
    parser.add_argument("--episode", help="Episode folder name to attach persistent chat memory (e.g. 001-big-four)")
    args = parser.parse_args()
    try:
        config = AgentConfig.for_provider(args.provider) if args.provider else AgentConfig.from_env()
        session_id = f"ep-{args.episode}" if args.episode else "cli"
        agent = Agent(Path(args.root), config, session_id=session_id)
    except AgentError as exc:
        print(f"Ultron error: {exc}")
        return 1
    try:
        if args.prompt:
            print(agent.run(args.prompt))
            return 0
        print(f"Ultron 0.4 | provider={agent.config.provider} | model={agent.config.model} | session={agent.session_id}")
        print("Commands: /help, /episodes, /episode <id>, /insights <id>, /provider <ollama|gemini>, /history, /reset, /exit.")
        while True:
            try:
                prompt = input("\nYou > ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            cmd = prompt.lower()
            if cmd in {"/exit", "/quit"}:
                break
            if cmd == "/help":
                print(
                    "Commands:\n"
                    "  /episodes                  List documentary episodes, performance, and next steps\n"
                    "  /episode <id>              Switch persistent chat session to an episode\n"
                    "  /insights <id>             Print story, voice, shot, SEO, feedback, and checklist insights\n"
                    "  /provider <ollama|gemini>  Switch model provider\n"
                    "  /history                   Show conversation turn/message count\n"
                    "  /reset                     Clear and delete active session memory\n"
                    "  /exit                      Quit"
                )
                continue
            if cmd == "/episodes":
                _print_episodes(agent)
                continue
            if cmd.startswith("/episode "):
                ep_id = prompt.split(None, 1)[1].strip()
                try:
                    agent._episode_dir(ep_id)
                    turns = agent.load_session(f"ep-{ep_id}")
                    print(f"Switched session to ep-{ep_id} ({turns} saved turn(s)).")
                except AgentError as exc:
                    print(f"Ultron error: {exc}")
                continue
            if cmd.startswith("/insights "):
                ep_id = prompt.split(None, 1)[1].strip()
                try:
                    print(json.dumps(agent.episode_insights(ep_id), indent=2, ensure_ascii=False))
                except AgentError as exc:
                    print(f"Ultron error: {exc}")
                continue
            if cmd.startswith("/provider "):
                prov = prompt.split(None, 1)[1].strip().lower()
                try:
                    agent.config = AgentConfig.for_provider(prov)
                    print(f"Switched to provider={agent.config.provider} model={agent.config.model}")
                except AgentError as exc:
                    print(f"Ultron error: {exc}")
                continue
            if cmd == "/history":
                turns = sum(1 for m in agent.history if m.get("role") == "user")
                print(f"{turns} turn(s), {len(agent.history)} message(s) in session {agent.session_id}.")
                continue
            if cmd == "/reset":
                agent.clear_session()
                print("Session memory cleared.")
                continue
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
