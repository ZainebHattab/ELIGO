# Tech choices (Sprint 3, A2), Dec 14 2026
- Embeddings: Gemini `gemini-embedding-001`, 768 dimensions. Multilingual (FR/EN), free tier, no heavy local install (a local torch model filled the disk).
- LLM: Gemini `gemini-3.5-flash-lite`. Free tier, enough requests per day for the evaluation set.
- Vector store: pgvector (already in the Docker image). Test: cosine distance on two vectors worked.
- Limit: free-tier prompts may be used by Google, so only public documents and test questions are sent, never student profiles.