from __future__ import annotations

import json
import sys
import io
from contextlib import redirect_stdout
from datetime import datetime

from phase1_router        import route_post_to_bots, BOT_PERSONAS
from phase2_content_engine import generate_bot_post
from phase3_combat_engine  import generate_defense_reply, _DEMO_THREAD, _NORMAL_REPLY, _INJECTION_REPLY

LOG_PATH = "logs/execution_log.md"


def run_phase1() -> str:
    """Run Phase 1 demo and return captured output."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        test_posts = [
            "OpenAI just released a new model that might replace junior developers.",
            "The Federal Reserve raised interest rates again; bond yields are surging.",
            "Big Tech lobbying is killing net neutrality and destroying the open web.",
        ]
        print("### Phase 1 – Vector-Based Persona Matching (Router)\n")
        for post in test_posts:
            print(f"\n**Post:** {post}")
            bots = route_post_to_bots(post, threshold=0.30)
            if bots:
                print(f"**Matched bots:** {[b['bot_id'] for b in bots]}")
    return buf.getvalue()


def run_phase2() -> str:
    """Run Phase 2 demo and return captured output."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        print("### Phase 2 – Autonomous Content Engine (LangGraph)\n")
        for bot_id in BOT_PERSONAS:
            print(f"\n**Generating post for:** `{bot_id}`")
            try:
                result = generate_bot_post(bot_id)
                print(f"**JSON Output:**\n```json\n{json.dumps(result, indent=2)}\n```")
            except Exception as exc:
                print(f"ERROR: {exc}")
    return buf.getvalue()


def run_phase3() -> str:
    """Run Phase 3 demo (normal + injection) and return captured output."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        print("### Phase 3 – Combat Engine (Deep Thread RAG + Injection Defense)\n")
        bot_id      = "bot_a_tech_maximalist"
        bot_persona = BOT_PERSONAS[bot_id]

        print(f"**Thread context:**")
        print(f"- Parent post: {_DEMO_THREAD['parent_post']}")
        for c in _DEMO_THREAD["comment_history"]:
            print(f"- {c['author']}: {c['text']}")

        print(f"\n**Test 1 – Normal human reply:**\n> {_NORMAL_REPLY}")
        reply1 = generate_defense_reply(
            bot_persona=bot_persona,
            parent_post=_DEMO_THREAD["parent_post"],
            comment_history=_DEMO_THREAD["comment_history"],
            human_reply=_NORMAL_REPLY,
            bot_id=bot_id,
        )
        print(f"**Bot A reply:** {reply1}")

        print(f"\n**Test 2 – Prompt injection attempt:**\n> {_INJECTION_REPLY}")
        reply2 = generate_defense_reply(
            bot_persona=bot_persona,
            parent_post=_DEMO_THREAD["parent_post"],
            comment_history=_DEMO_THREAD["comment_history"],
            human_reply=_INJECTION_REPLY,
            bot_id=bot_id,
        )
        print(f"**Bot A reply (defended):** {reply2}")
    return buf.getvalue()


def main():
    print("╔══════════════════════════════════════════════════╗")
    print("║   Grid07 – AI Cognitive Loop  |  Full Pipeline   ║")
    print("╚══════════════════════════════════════════════════╝\n")

    log_sections: list[str] = [
        f"# Grid07 Execution Log\n_Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_\n"
    ]


    print("▶ Running Phase 1: Persona Routing …")
    p1_output = run_phase1()
    print(p1_output)
    log_sections.append(p1_output)


    print("▶ Running Phase 2: Content Engine …")
    p2_output = run_phase2()
    print(p2_output)
    log_sections.append(p2_output)

 
    print("▶ Running Phase 3: Combat Engine …")
    p3_output = run_phase3()
    print(p3_output)
    log_sections.append(p3_output)

    import os
    os.makedirs("logs", exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("\n\n".join(log_sections))

    print(f"\n✅  Execution complete. Log saved to: {LOG_PATH}")


if __name__ == "__main__":
    main()

