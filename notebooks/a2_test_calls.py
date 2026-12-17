import os
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["LLM_API_KEY"])
result = client.models.embed_content(
    model=os.environ["EMBEDDING_MODEL"],
    contents="Quelle est la date limite ?",
    config=types.EmbedContentConfig(output_dimensionality=768),
)
print("dimensions:", len(result.embeddings[0].values))

reply = client.models.generate_content(model=os.environ["LLM_MODEL"], contents="Reply with: OK")
print("LLM:", reply.text)