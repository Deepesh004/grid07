from __future__ import annotations

import numpy as np
import chromadb
from chromadb.config import Settings

from config import get_embeddings

BOT_PERSONAS: dict[str, str] = {
    "bot_a_tech_maximalist": (
        "I believe AI and crypto will solve all human problems. "
        "I am highly optimistic about technology, Elon Musk, and space exploration. "
        "I dismiss regulatory concerns."
    ),
    "bot_b_doomer_skeptic": (
        "I believe late-stage capitalism and tech monopolies are destroying society. "
        "I am highly critical of AI, social media, and billionaires. "
        "I value privacy and nature."
    ),
    "bot_c_finance_bro": (
        "I strictly care about markets, interest rates, trading algorithms, "
        "and making money. I speak in finance jargon and view everything "
        "through the lens of ROI."
    ),
}


_chroma_client = chromadb.Client(Settings(anonymized_telemetry=False))
_collection    = _chroma_client.get_or_create_collection(
    name="bot_personas",
    metadata={"hnsw:space": "cosine"},   # cosine distance in ChromaDB
)

_embedder = get_embeddings()
_store_built = False   # lazy-build flag so we only index once


def _build_persona_store() -> None:
    """Embed all bot personas and upsert them into the ChromaDB collection."""
    global _store_built
    if _store_built:
        return

    print("[Phase 1] Building persona vector store …")
    ids        = list(BOT_PERSONAS.keys())
    documents  = list(BOT_PERSONAS.values())
    embeddings = _embedder.embed_documents(documents)

    _collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
    )
    _store_built = True
    print(f"[Phase 1] Indexed {len(ids)} bot personas.\n")


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two embedding vectors."""
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-10))


def route_post_to_bots(post_content: str, threshold: float = 0.85) -> list[dict]:
    """
    Embed *post_content*, query the persona vector store, and return the
    list of bots whose similarity to the post exceeds *threshold*.

    Each returned dict has keys: bot_id, persona, similarity_score.

    NOTE: ChromaDB returns *distance* (1 – cosine_similarity) when the
    collection metric is 'cosine', so we convert:
        similarity = 1 – distance
    We also double-check with our own numpy calculation for transparency.

    Parameters
    ----------
    post_content : str   The incoming social-media post text.
    threshold    : float Minimum cosine similarity to include a bot (default 0.85).
    """
    _build_persona_store()

    print(f"[Phase 1] Routing post: \"{post_content}\"")

    # Embed the incoming post
    post_embedding = _embedder.embed_query(post_content)

    # Query all personas (n_results = total bots)
    results = _collection.query(
        query_embeddings=[post_embedding],
        n_results=len(BOT_PERSONAS),
        include=["documents", "distances", "embeddings"],
    )

    matched_bots: list[dict] = []

    for bot_id, doc, chroma_distance, persona_emb in zip(
        results["ids"][0],
        results["documents"][0],
        results["distances"][0],
        results["embeddings"][0],
    ):
        # ChromaDB cosine distance → similarity
        chroma_similarity = 1.0 - chroma_distance

        # Independent numpy verification
        numpy_similarity = _cosine_similarity(post_embedding, persona_emb)

        # Use the numpy value (more transparent); they should be ~equal
        similarity = numpy_similarity

        print(
            f"  {bot_id:<35} "
            f"chroma_sim={chroma_similarity:.4f}  "
            f"numpy_sim={numpy_similarity:.4f}"
        )

        if similarity >= threshold:
            matched_bots.append(
                {
                    "bot_id": bot_id,
                    "persona": doc,
                    "similarity_score": round(similarity, 4),
                }
            )

    if matched_bots:
        print(
            f"\n[Phase 1] ✅  {len(matched_bots)} bot(s) matched "
            f"(threshold={threshold}):\n"
            + "\n".join(f"  • {b['bot_id']} ({b['similarity_score']})" for b in matched_bots)
        )
    else:
        print(
            f"\n[Phase 1] ⚠️  No bots matched at threshold={threshold}. "
            "Try lowering the threshold."
        )

    return matched_bots


# ── Standalone demo ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_posts = [
        "OpenAI just released a new model that might replace junior developers.",
        "The Federal Reserve raised interest rates again; bond yields are surging.",
        "Big Tech lobbying is killing net neutrality and destroying the open web.",
    ]

    for post in test_posts:
        print("\n" + "=" * 70)
        bots = route_post_to_bots(post, threshold=0.30)   # lower threshold for demo
        print()
