"""Provider-agnostic factories for the chat model and embeddings.

Switching provider is a one-line change in .env (LLM_PROVIDER=gemini | openai); the rest of
the RAG pipeline only sees LangChain's common ChatModel / Embeddings interfaces.
"""
from backend.config import settings


def get_chat_model():
    if settings.llm_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        # Temperature and output cap are left at Google's defaults on purpose: newer Gemini
        # models "think" before answering, and that reasoning counts toward the output-token
        # cap, so a small cap can truncate answers; Google also advises against lowering
        # temperature on these models. Grounding is enforced by the system prompt instead.
        return ChatGoogleGenerativeAI(
            model=settings.chat_model,
            google_api_key=settings.google_api_key,
        )

    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.openai_api_key,
        temperature=settings.temperature,
        max_tokens=settings.max_tokens,
    )


def get_embeddings():
    if settings.llm_provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model,
            google_api_key=settings.google_api_key,
            output_dimensionality=settings.embedding_dimension,
        )

    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)
