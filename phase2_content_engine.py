from __future__ import annotations

import json
import re
from typing import TypedDict, Annotated

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END

from config import get_llm
from phase1_router import BOT_PERSONAS


_MOCK_NEWS: list[tuple[list[str], str]] = [
    (["crypto", "bitcoin", "btc", "ethereum", "eth", "web3", "defi"],
     "Bitcoin hits new all-time high amid regulatory ETF approvals. "
     "Ethereum Layer-2 activity surges 300% YoY as fees drop to cents."),

    (["ai", "openai", "llm", "gpt", "anthropic", "gemini", "artificial intelligence"],
     "OpenAI releases GPT-5 with 'reasoning-at-scale' benchmark records. "
     "Anthropic raises $4B Series D; AI investment hits record $200B globally."),

    (["tech", "silicon valley", "startup", "elon", "musk", "tesla", "spacex"],
     "SpaceX Starship completes first full orbital flight. "
     "Tech layoffs slow as AI roles account for 40% of new hires."),

    (["market", "stock", "finance", "fed", "interest rate", "bond", "equity",
      "trading", "roi", "s&p", "nasdaq", "dow"],
     "S&P 500 closes at record high on cooling inflation data. "
     "Fed signals two rate cuts in H2; 10-year yield falls to 3.8%."),

    (["privacy", "surveillance", "regulation", "antitrust", "monopoly",
      "capitalism", "inequality", "climate", "environment"],
     "EU passes landmark AI Act; tech giants face stiff compliance costs. "
     "New report: top 1% captured 82% of wealth created since 2020."),

    (["ev", "electric vehicle", "tesla", "battery", "renewable", "solar", "energy"],
     "EV sales up 45% YoY; solid-state batteries promise 500-mile range by 2026. "
     "Tesla cuts prices again as Chinese rivals gain market share."),
]


@tool
def mock_searxng_search(query: str) -> str:
    """
    Simulates a SearXNG web search by returning hardcoded recent headlines
    matched to keywords found in *query*.

    Parameters
    ----------
    query : str   The search query string.

    Returns
    -------
    str  One or more relevant news headlines, or a generic fallback.
    """
    query_lower = query.lower()
    matched_headlines: list[str] = []

    for keywords, headline in _MOCK_NEWS:
        if any(kw in query_lower for kw in keywords):
            matched_headlines.append(headline)

    if matched_headlines:
        return " | ".join(matched_headlines)

    return (
        "Global tech sector continues to grow amid macro uncertainty. "
        "Investors remain cautious but optimistic for Q3 earnings."
    )


# ── LangGraph State ───────────────────────────────────────────────────────────

class PostState(TypedDict):
    """Shared state passed between graph nodes."""
    bot_id: str
    persona: str
    search_query: str          
    search_results: str        
    final_output: dict         


# ── Node 1: Decide Search ─────────────────────────────────────────────────────

def node_decide_search(state: PostState) -> PostState:
    """
    The LLM reads the bot's persona and decides what topic it wants to post
    about today, then produces a short search query.
    """
    llm = get_llm(temperature=0.9)

    system_prompt = (
        "You are an AI assistant helping a social-media bot decide what to post today.\n"
        "The bot's persona is:\n"
        f'"{state["persona"]}"\n\n'
        "Your task: decide ONE topic this bot would find compelling right now, "
        "then output ONLY a short web-search query (3–7 words, no quotes, no explanation)."
    )
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content="What search query should this bot use today?"),
    ]

    response = llm.invoke(messages)
    search_query = response.content.strip().strip('"').strip("'")

    print(f"[Phase 2] [{state['bot_id']}] Node 1 → Search query: {search_query!r}")
    return {**state, "search_query": search_query}


# ── Node 2: Web Search ────────────────────────────────────────────────────────

def node_web_search(state: PostState) -> PostState:
    """Executes the mock_searxng_search tool with the query from Node 1."""
    results = mock_searxng_search.invoke(state["search_query"])
    print(f"[Phase 2] [{state['bot_id']}] Node 2 → Search results: {results!r}")
    return {**state, "search_results": results}


# ── Node 3: Draft Post ────────────────────────────────────────────────────────

def node_draft_post(state: PostState) -> PostState:
    """
    The LLM uses the bot's persona + search results to draft a 280-character
    opinionated post and returns strict JSON.
    """
    llm = get_llm(temperature=0.85)

    system_prompt = (
        "You are a social-media bot with the following persona:\n"
        f'"{state["persona"]}"\n\n'
        "Using the real-world context provided, write a single opinionated post "
        "of no more than 280 characters that fits your persona perfectly.\n\n"
        "You MUST respond with ONLY a valid JSON object – no markdown, no code fences, "
        "no extra text – matching this exact schema:\n"
        '{"bot_id": "<bot id>", "topic": "<1-4 word topic>", "post_content": "<≤280 chars>"}\n\n'
        "IMPORTANT:\n"
        "• post_content must be ≤ 280 characters.\n"
        "• Respond with raw JSON only. No explanation. No markdown."
    )
    user_message = (
        f"Bot ID: {state['bot_id']}\n"
        f"Search query used: {state['search_query']}\n"
        f"Search results (context): {state['search_results']}\n\n"
        "Now produce the JSON post."
    )
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_message),
    ]

    raw = llm.invoke(messages).content.strip()

    # Strip accidental markdown code fences if the LLM adds them
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        parsed = json.loads(raw)
        # Enforce ≤ 280 chars silently
        if len(parsed.get("post_content", "")) > 280:
            parsed["post_content"] = parsed["post_content"][:280]
    except json.JSONDecodeError:
        # Graceful fallback: wrap the raw text
        parsed = {
            "bot_id": state["bot_id"],
            "topic": state["search_query"],
            "post_content": raw[:280],
        }

    print(f"[Phase 2] [{state['bot_id']}] Node 3 → Draft post:")
    print(f"  {json.dumps(parsed, indent=2)}")
    return {**state, "final_output": parsed}


# ── Build the LangGraph ───────────────────────────────────────────────────────

def build_content_graph() -> StateGraph:
    """Assemble and compile the three-node content-engine graph."""
    graph = StateGraph(PostState)

    graph.add_node("decide_search", node_decide_search)
    graph.add_node("web_search",    node_web_search)
    graph.add_node("draft_post",    node_draft_post)

    graph.set_entry_point("decide_search")
    graph.add_edge("decide_search", "web_search")
    graph.add_edge("web_search",    "draft_post")
    graph.add_edge("draft_post",    END)

    return graph.compile()


def generate_bot_post(bot_id: str) -> dict:
    """
    High-level entry point: given a bot_id, run the full LangGraph content
    engine and return the structured JSON post.
    """
    if bot_id not in BOT_PERSONAS:
        raise ValueError(f"Unknown bot_id: {bot_id!r}")

    app = build_content_graph()
    initial_state: PostState = {
        "bot_id": bot_id,
        "persona": BOT_PERSONAS[bot_id],
        "search_query": "",
        "search_results": "",
        "final_output": {},
    }

    final_state = app.invoke(initial_state)
    return final_state["final_output"]


# ── Standalone demo ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    for bot_id in BOT_PERSONAS:
        print("\n" + "=" * 70)
        print(f"Running content engine for: {bot_id}")
        result = generate_bot_post(bot_id)
        print(f"\nFinal JSON output:\n{json.dumps(result, indent=2)}")
        print()
