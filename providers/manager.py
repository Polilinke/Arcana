"""Safe runtime configuration for Gemini/Groq routing."""
import os
def build_provider_router(primary="gemini",fallback=True,gemini_model=None,groq_model=None):
 from providers.gemini import GeminiProvider
 from providers.groq import GroqProvider
 from providers.router import ProviderRouter
 keys={"gemini":os.getenv("GEMINI_API_KEY","").strip(),"groq":os.getenv("GROQ_API_KEY","").strip()}
 models={"gemini":gemini_model or os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite"),"groq":groq_model or os.getenv("GROQ_MODEL","llama-3.3-70b-versatile")}
 if primary not in keys:raise ValueError("Unknown AI provider.")
 if not keys[primary]:raise ValueError(f"{primary.title()} API key is not configured.")
 def create(name):return GeminiProvider(keys[name],models[name]) if name=="gemini" else GroqProvider(keys[name],models[name])
 second="groq" if primary=="gemini" else "gemini"
 router=ProviderRouter(create(primary),create(second) if fallback and keys[second] else None)
 router.primary_name=primary;router.fallback_name=second if router.fallback else None;router.models=models
 return router
