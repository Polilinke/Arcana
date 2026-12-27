import { useEffect, useState } from "react";
import { Check, KeyRound, X } from "lucide-react";
import { API, errorText, readJson } from "./service";

type Props = { open: boolean; onClose: () => void; onSaved?: () => void };

export default function SetupWizard({ open, onClose, onSaved }: Props) {
  const [gemini, setGemini] = useState("");
  const [groq, setGroq] = useState("");
  const [youtube, setYoutube] = useState("");
  const [lastfmKey, setLastfmKey] = useState("");
  const [lastfmSecret, setLastfmSecret] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<any>(null);

  useEffect(() => {
    if (!open) return;
    void readJson(fetch(`${API}/setup/status`, { cache: "no-store" }).then(response => response))
      .then(setStatus).catch(error => setMessage(errorText(error)));
  }, [open]);

  async function save(name: string, value: string) {
    if (!value.trim()) return;
    await readJson(await fetch(`${API}/keys/save`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ name, value: value.trim() }),
    }));
  }

  async function submit() {
    if (!gemini.trim() && !groq.trim() && !status?.keys?.gemini?.configured && !status?.keys?.groq?.configured) {
      setMessage("Enter a Gemini or Groq API key to enable Arcana's AI features.");
      return;
    }
    if (!!lastfmKey.trim() !== !!lastfmSecret.trim()) {
      setMessage("Last.fm needs both its API key and shared secret.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await save("GEMINI_API_KEY", gemini);
      await save("GROQ_API_KEY", groq);
      await save("YOUTUBE_API_KEY", youtube);
      if (lastfmKey.trim() && lastfmSecret.trim()) {
        await save("LASTFM_API_KEY", lastfmKey);
        await save("LASTFM_SHARED_SECRET", lastfmSecret);
      }
      setGemini(""); setGroq(""); setYoutube(""); setLastfmKey(""); setLastfmSecret("");
      const data = await readJson(await fetch(`${API}/setup/status`, { cache: "no-store" }));
      setStatus(data);
      if (data.ai_ready) {
        setMessage("Credentials saved securely. Arcana is ready.");
        onSaved?.();
        window.setTimeout(onClose, 500);
      } else {
        setMessage("The credentials were saved, but no AI provider started. Check the key and try again.");
      }
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  if (!open) return null;
  return (
    <div className="credential-backdrop" role="dialog" aria-modal="true" aria-labelledby="credential-title">
      <div className="credential-card">
        <div className="credential-heading">
          <span className="credential-icon"><KeyRound size={19}/></span>
          <div><h2 id="credential-title">Set up Arcana</h2>
            <p>Enter at least one AI provider key. Arcana encrypts credentials for your Windows account and stores them locally. It does not write them to .env.</p>
          </div>
          <button className="icon-button" onClick={onClose} disabled={busy} aria-label="Close setup"><X size={16}/></button>
        </div>
        <label className="credential-field">Gemini API key
          <input type="password" autoComplete="off" spellCheck={false} value={gemini}
            onChange={event => setGemini(event.target.value)} placeholder="Paste your Gemini API key"/>
          <small>Primary AI provider. Create a key in Google AI Studio.</small>
        </label>
        <label className="credential-field">Groq API key <span>(optional fallback/provider)</span>
          <input type="password" autoComplete="off" spellCheck={false} value={groq}
            onChange={event => setGroq(event.target.value)} placeholder="Paste your Groq API key"/>
        </label>
        <label className="credential-field">YouTube Data API key <span>(optional, Music search)</span>
          <input type="password" autoComplete="off" spellCheck={false} value={youtube}
            onChange={event => setYoutube(event.target.value)} placeholder="Paste your YouTube API key"/>
        </label>
        <details className="credential-optional">
          <summary>Last.fm credentials (optional)</summary>
          <label className="credential-field">Last.fm API key
            <input type="password" autoComplete="off" spellCheck={false} value={lastfmKey}
              onChange={event => setLastfmKey(event.target.value)} placeholder="Last.fm API key"/>
          </label>
          <label className="credential-field">Last.fm shared secret
            <input type="password" autoComplete="off" spellCheck={false} value={lastfmSecret}
              onChange={event => setLastfmSecret(event.target.value)} placeholder="Last.fm shared secret"/>
          </label>
        </details>
        {message && <p className="credential-message" role="status">{message}</p>}
        <div className="credential-actions">
          <button className="secondary-button" onClick={onClose} disabled={busy}>Skip for now</button>
          <button className="primary-button" onClick={() => void submit()} disabled={busy}>
            <Check size={15}/>{busy ? "Encrypting…" : "Save and start"}
          </button>
        </div>
      </div>
    </div>
  );
}
