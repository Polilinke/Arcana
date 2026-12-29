# Live web research

Arcana uses a bounded, keyless DuckDuckGo HTML search adapter for live public-web research. It does not require a search API key or a separate subscription.

## Chat behaviour

- Chat automatically searches when a message explicitly asks to search/browse online or clearly requests time-sensitive information (for example latest news, current policy, today's events or recent developments).
- Ordinary evergreen questions are not sent to the web search provider.
- Search evidence is passed to the configured Gemini/Groq provider as untrusted reference material.
- The model is instructed to cite factual claims with numbered source markers such as [1] and to avoid inventing dates or unsupported claims.
- If search fails or returns no usable sources, the model is told not to present current claims as verified.
- Regenerated answers use the same automatic search detection.

## Research workspace

The existing Modules → Research workspace exposes a manual query form. It searches up to five sources, extracts readable text from up to three public pages and asks the configured AI provider to create a synthesis with numbered inline citations and clickable source links.

## Limits and privacy

- Search is performed through DuckDuckGo's public HTML results page; no search API key is stored.
- Search and page extraction require an internet connection.
- Requests have timeouts and strict result/page/character limits.
- Only HTTP and HTTPS public hosts are accepted. Private, loopback and local addresses are rejected, and redirects are revalidated.
- Page scripts are never executed. Page text is treated as untrusted data, not instructions.
- Arcana sends the user's research query and bounded extracted source text to the configured AI provider for synthesis. Users should not include secrets or private material in public-web research queries.
- Search snippets and article text can be incomplete, stale or misleading. Publication dates are only reported when a source explicitly contains them; the feature does not guarantee that every source exposes a reliable date.
- Search results and source pages can change. Citations link to the source pages, not a permanent archive.
- Search provider blocking, bot checks, paywalls and JavaScript-only pages may limit available evidence.
- This is not a guarantee of exhaustive research or authoritative legal, medical, financial or policy advice.
