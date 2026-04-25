import os
from dotenv import load_dotenv

load_dotenv()

LLM_PROVIDER       = os.getenv("LLM_PROVIDER", "groq").lower()       # openai | groq | ollama
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local").lower() # openai | local


def get_llm(temperature: float = 0.7):
    """Return a LangChain chat-model instance based on LLM_PROVIDER."""

    if LLM_PROVIDER == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=temperature,
            api_key=os.getenv("OPENAI_API_KEY"),
        )

    elif LLM_PROVIDER == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(
            model="llama-3.1-8b-instant",   # free-tier model on Groq
            temperature=temperature,
            api_key=os.getenv("GROQ_API_KEY"),
        )

    elif LLM_PROVIDER == "ollama":
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(
            model="llama3",
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=temperature,
        )

    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}. "
                         "Set to 'openai', 'groq', or 'ollama'.")


def get_embeddings():
    """Return a LangChain embeddings instance based on EMBEDDING_PROVIDER."""

    if EMBEDDING_PROVIDER == "openai":
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(api_key=os.getenv("OPENAI_API_KEY"))

    else:
        # Local sentence-transformers – no API key required
        from langchain_community.embeddings import HuggingFaceEmbeddings
        return HuggingFaceEmbeddings(
            model_name="all-MiniLM-L6-v2",
            model_kwargs={"device": "cpu"},
        )

