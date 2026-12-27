import { useEffect, useMemo, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { Clock3, Download, ExternalLink, Heart, Link2, ListMusic, ListPlus, Music, Pause, Play, Plus, Radio, Search, SkipForward, Sparkles, ThumbsDown, ThumbsUp, Trash2, Unlink, Upload, X } from "lucide-react";
import { API, errorText, readJson } from "./service";
import { Equalizer, EQ_FREQUENCIES, EQ_MAX_DB, EQ_MIN_DB, EQ_PRESETS } from "./audio/equalizer";

type Source = "youtube" | "audius";
type Track = { id: string; title: string; artist: string; thumbnail: string; source: Source; stream_url?: string; permalink?: string; duration?: number; is_downloadable?: boolean; download_url?: string; recommendation_reason?: string; recommendation_score?: number };
type Playlist = { id: number; name: string; count: number };
type Tab = "discover" | "queue" | "library" | "history";

const BAND_LABELS = ["32", "64", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"];
const keyOf = (track: Track) => `${track.source}:${track.id}`;

export default function MusicPanel() {
  const [source, setSource] = useState<Source>("youtube");
  const [tab, setTab] = useState<Tab>("discover");
  const [query, setQuery] = useState("");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [heading, setHeading] = useState("Popular in India");
  const [status, setStatus] = useState("");
  const [capabilityEnabled, setCapabilityEnabled] = useState(true);
  const [loading, setLoading] = useState(false);
  const [youtubeId, setYoutubeId] = useState<string | null>(null);
  const [now, setNow] = useState<Track | null>(null);
  const [localName, setLocalName] = useState<string | null>(null);
  const [localPlaying, setLocalPlaying] = useState(false);
  const [gains, setGains] = useState<number[]>([]);
  const [queue, setQueue] = useState<Track[]>([]);
  const [radioActive, setRadioActive] = useState(false);
  const radioLoadingRef = useRef(false);
  const [saved, setSaved] = useState<Track[]>([]);
  const [history, setHistory] = useState<(Track & { played_at?: string })[]>([]);
  const [trackFeedback, setTrackFeedback] = useState<Record<string, number>>({});
  const [lastFm, setLastFm] = useState<{ configured: boolean; connected: boolean; username?: string | null }>({ configured: false, connected: false });
  const [lastFmToken, setLastFmToken] = useState("");
  const [lastFmAuthUrl, setLastFmAuthUrl] = useState("");
  const scrobbledTrackRef = useRef<string | null>(null);
  const playbackStartedAtRef = useRef<number>(0);
  const [playlists, setPlaylists] = useState<Playlist[]>([]);
  const [openPlaylist, setOpenPlaylist] = useState<{ id: number; name: string; tracks: (Track & { item_id: number })[] } | null>(null);
  const [newPlaylist, setNewPlaylist] = useState("");

  const equalizer = useMemo(() => new Equalizer(), []);
  const audiusAudio = useRef<HTMLAudioElement | null>(null);
  const youtubeFrameRef = useRef<HTMLIFrameElement | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const visualizerRef = useRef<HTMLCanvasElement | null>(null);
  const [audiusPlaying,setAudiusPlaying] = useState(false);
  const nowRef = useRef<Track | null>(null);
  const lastFmRef = useRef(lastFm);
  nowRef.current = now;
  lastFmRef.current = lastFm;
  // Refs let the audio "ended" listener and the queue see the latest values without re-subscribing.
  const queueRef = useRef<Track[]>([]);
  const playNextRef = useRef<() => void>(() => undefined);
  queueRef.current = queue;

  function youtubeCommand(command:string) {
    youtubeFrameRef.current?.contentWindow?.postMessage(JSON.stringify({event:"command",func:command,args:[]}),"*");
  }

  useEffect(() => {
    if (!("mediaSession" in navigator)) return;
    if (typeof MediaMetadata !== "undefined") {
      navigator.mediaSession.metadata = now
        ? new MediaMetadata({title:now.title,artist:now.artist,album:"Arcana Music",artwork:now.thumbnail?[{src:now.thumbnail,sizes:"96x96",type:"image/jpeg"}]:[]})
        : localName ? new MediaMetadata({title:localName,artist:"Local audio",album:"Arcana Music"}) : null;
    }
    try {
      navigator.mediaSession.setActionHandler("nexttrack", () => playNextRef.current());
      navigator.mediaSession.setActionHandler("pause", () => {
        audiusAudio.current?.pause();setAudiusPlaying(false);equalizer.pause();setLocalPlaying(false);
        if(now?.source==="youtube")youtubeCommand("pauseVideo");
      });
      navigator.mediaSession.setActionHandler("play", () => {
        if(now?.source==="audius")void audiusAudio.current?.play().then(()=>setAudiusPlaying(true));
        else if(now?.source==="youtube")youtubeCommand("playVideo");
        else if(localName)void equalizer.element.play().then(()=>setLocalPlaying(true)).catch(()=>undefined);
      });
      navigator.mediaSession.setActionHandler("seekto", (details) => {
        if(details.seekTime===undefined)return;
        if(now?.source==="audius"&&audiusAudio.current)audiusAudio.current.currentTime=details.seekTime;
        else if(localName)equalizer.element.currentTime=details.seekTime;
      });
    } catch { /* Media Session actions vary by WebView version. */ }
    return () => { try { navigator.mediaSession.metadata = null; } catch { /* optional API */ } };
  }, [now,localName,equalizer]);

  useEffect(() => {
    setGains([...equalizer.gains]);
    const audio = new Audio();
    audio.crossOrigin = "anonymous";
    audiusAudio.current = audio;
    const onEnded = () => playNextRef.current();
    const onTimeUpdate = () => {
      const track = nowRef.current;
      if (!lastFmRef.current.connected || track?.source !== "audius" || !playbackStartedAtRef.current) return;
      const duration = Number(track.duration || audio.duration || 0);
      if (!Number.isFinite(duration) || duration < 30) return;
      if (audio.currentTime >= Math.min(duration / 2, 240) && scrobbledTrackRef.current !== keyOf(track)) {
        const trackKey = keyOf(track);
        scrobbledTrackRef.current = trackKey;
        void fetch(`${API}/music/lastfm/scrobble`, {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ ...track, duration: Math.round(duration), timestamp: playbackStartedAtRef.current }),
        }).then(response => { if (!response.ok) scrobbledTrackRef.current = null; }).catch(() => { scrobbledTrackRef.current = null; });
      }
    };
    audio.addEventListener("ended", onEnded);
    audio.addEventListener("timeupdate", onTimeUpdate);
    const onLocalEnd = () => setLocalPlaying(false);
    equalizer.element.addEventListener("ended", onLocalEnd);
    void loadLibrary();
    return () => {
      audio.pause();
      audio.removeEventListener("ended", onEnded);
      audio.removeEventListener("timeupdate", onTimeUpdate);
      void audioContextRef.current?.close();
      audioContextRef.current = null;
      analyserRef.current = null;
      equalizer.element.removeEventListener("ended", onLocalEnd);
      // Pause only. A media element can join an audio graph once, so the equalizer is kept for remounts.
      equalizer.pause();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [equalizer]);

  async function refreshLastFm() {
    try {
      const data = await readJson(await fetch(`${API}/music/lastfm/status`));
      setLastFm(data);
    } catch { setLastFm({ configured: false, connected: false }); }
  }

  async function beginLastFmAuth() {
    try {
      const data = await readJson(await fetch(`${API}/music/lastfm/auth/start`, { method: "POST" }));
      setLastFmToken(data.token);
      setLastFmAuthUrl(data.url);
      setStatus("Open Last.fm, approve Arcana, then return here and finish connecting.");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function openLastFmAuth() {
    if (!lastFmAuthUrl) return;
    try { await invoke("open_lastfm_auth", { url: lastFmAuthUrl }); }
    catch { window.open(lastFmAuthUrl, "_blank", "noopener,noreferrer"); }
  }

  async function finishLastFmAuth() {
    if (!lastFmToken) return;
    try {
      const data = await readJson(await fetch(`${API}/music/lastfm/auth/complete`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ token: lastFmToken }),
      }));
      setLastFm(current => ({ ...current, configured: true, connected: true, username: data.username }));
      setLastFmToken(""); setLastFmAuthUrl("");
      setStatus(`Connected Last.fm as ${data.username}. Audius playback will now update Now Playing and scrobble eligible tracks.`);
    } catch (error) { setStatus(errorText(error)); }
  }

  async function disconnectLastFm() {
    try {
      await readJson(await fetch(`${API}/music/lastfm/disconnect`, { method: "DELETE" }));
      setLastFm(current => ({ ...current, connected: false, username: null }));
      setLastFmToken(""); setLastFmAuthUrl("");
      setStatus("Last.fm disconnected.");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function loadLibrary() {
    try {
      const plugins = await readJson(await fetch(`${API}/productivity/plugins`));
      const musicPlugin = (plugins.items || []).find((item: any) => item.id === "music.arcana");
      if (musicPlugin) setCapabilityEnabled(Boolean(musicPlugin.enabled));
      if (musicPlugin && !musicPlugin.enabled) return;
      const data = await readJson(await fetch(`${API}/music/library`));
      setSaved(data.saved);
      setPlaylists(data.playlists);
      const recent = await readJson(await fetch(`${API}/music/history`));
      setHistory(recent.items || []);
      const feedbackData = await readJson(await fetch(`${API}/music/feedback`));
      setTrackFeedback(Object.fromEntries((feedbackData.items || []).map((item: any) => [`${item.source}:${item.id}`, item.vote])));
      await refreshLastFm();
    } catch { /* the library is optional while the service starts */ }
  }

  async function loadTrending(next: Source) {
    setLoading(true);
    setStatus("");
    try {
      const data = await readJson(await fetch(`${API}/music/trending?source=${next}`));
      setTracks(data.items);
      setHeading(next === "youtube" ? "Popular in India" : "Trending on Audius");
    } catch (error) {
      setTracks([]);
      setStatus(errorText(error));
    } finally { setLoading(false); }
  }

  useEffect(() => { void loadTrending(source); }, [source]);
  useEffect(() => {
    const handler = (event: Event) => {
      const detail = (event as CustomEvent<{action:string;query?:string}>).detail;
      if (detail.action === "pause") { audiusAudio.current?.pause(); setLocalPlaying(false); setYoutubeId(null); return; }
      if (detail.action === "next") { playNextRef.current(); return; }
      if (!detail.query) return;
      const term = detail.query;
      setQuery(term); setTab("discover"); setLoading(true);
      void fetch(`${API}/music/search?source=${source}&q=${encodeURIComponent(term)}`)
        .then(response => readJson(response))
        .then(data => { setTracks(data.items || []); setHeading(`Results for “${term}”`); if(detail.action==="play"&&data.items?.[0]) playTrack(data.items[0]); })
        .catch(error => setStatus(errorText(error))).finally(() => setLoading(false));
    };
    window.addEventListener("arcana:music", handler);
    return () => window.removeEventListener("arcana:music", handler);
  }, [source]);

  async function search() {
    const term = query.trim();
    if (term.length < 3) { setStatus("Type at least 3 characters to search."); return; }
    setLoading(true);
    setStatus("");
    try {
      const data = await readJson(await fetch(`${API}/music/search?source=${source}&q=${encodeURIComponent(term)}`));
      setTracks(data.items);
      setHeading(`Results for "${term}"`);
      if (data.items.length === 0) setStatus("No results found.");
    } catch (error) {
      setTracks([]);
      setStatus(errorText(error));
    } finally { setLoading(false); }
  }

  function stopAll() {
    setAudiusPlaying(false);
    audiusAudio.current?.pause();
    equalizer.pause();
    setYoutubeId(null);
    setLocalPlaying(false);
  }

  function playTrack(track: Track) {
    stopAll();
    scrobbledTrackRef.current = null;
    playbackStartedAtRef.current = 0;
    setNow(track);
    void fetch(`${API}/music/history`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(track) }).then(async response => { if (response.ok) { const data = await readJson(await fetch(`${API}/music/history`)); setHistory(data.items || []); } }).catch(() => undefined);
    if (track.source === "youtube") {
      setYoutubeId(track.id);
      return;
    }
    if (!track.stream_url || !audiusAudio.current) { setStatus("This track can't be played."); return; }
    try {
      const audio=audiusAudio.current;
      const AudioContextClass=window.AudioContext;
      if(!audioContextRef.current&&AudioContextClass){
        const context=new AudioContextClass();
        const sourceNode=context.createMediaElementSource(audio);
        const analyser=context.createAnalyser();
        analyser.fftSize=256;
        analyser.smoothingTimeConstant=0.82;
        sourceNode.connect(analyser);
        analyser.connect(context.destination);
        audioContextRef.current=context;
        analyserRef.current=analyser;
      }
      void audioContextRef.current?.resume();
    } catch {
      setStatus("Spectrum analysis is unavailable for this audio stream; playback can still continue.");
    }
    audiusAudio.current.src = track.stream_url;
    audiusAudio.current.play().then(()=>{
      setAudiusPlaying(true);
      playbackStartedAtRef.current = Math.floor(Date.now() / 1000);
      if (lastFmRef.current.connected) {
        void fetch(`${API}/music/lastfm/now-playing`, {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ ...track, duration: track.duration || 0 }),
        }).catch(() => undefined);
      }
    }).catch(() => setStatus("Playback was blocked. Try again."));
  }

  useEffect(() => {
    if(!audiusPlaying||now?.source!=="audius")return;
    const canvas=visualizerRef.current;
    const analyser=analyserRef.current;
    const context=canvas?.getContext("2d");
    if(!canvas||!context||!analyser)return;
    const values=new Uint8Array(analyser.frequencyBinCount);
    let frame=0;
    const draw=()=>{
      const width=canvas.clientWidth,height=canvas.clientHeight;
      const ratio=window.devicePixelRatio||1;
      if(canvas.width!==Math.round(width*ratio)||canvas.height!==Math.round(height*ratio)){
        canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
      }
      context.setTransform(ratio,0,0,ratio,0,0);
      context.clearRect(0,0,width,height);
      analyser.getByteFrequencyData(values);
      const cx=width/2,cy=height/2,base=Math.min(width,height)*0.27;
      const bars=64;
      for(let i=0;i<bars;i++){
        const index=Math.floor(i/bars*values.length);
        const magnitude=values[index]/255;
        const angle=i/bars*Math.PI*2-Math.PI/2;
        const inner=base+4,outer=inner+8+magnitude*34;
        context.beginPath();
        context.moveTo(cx+Math.cos(angle)*inner,cy+Math.sin(angle)*inner);
        context.lineTo(cx+Math.cos(angle)*outer,cy+Math.sin(angle)*outer);
        context.strokeStyle=getComputedStyle(document.documentElement).getPropertyValue("--accent").trim()||"#b49aff";
        context.lineWidth=3;
        context.lineCap="round";
        context.globalAlpha=0.35+magnitude*0.65;
        context.stroke();
      }
      context.globalAlpha=1;
      frame=requestAnimationFrame(draw);
    };
    frame=requestAnimationFrame(draw);
    return ()=>cancelAnimationFrame(frame);
  },[audiusPlaying,now]);

  async function findSimilar() {
    if (!now) return;
    const term = [now.artist, now.title].filter(Boolean).join(" ");
    setQuery(term); setTab("discover"); setLoading(true); setStatus("");
    try { const data = await readJson(await fetch(`${API}/music/search?source=${now.source}&q=${encodeURIComponent(term)}`)); setTracks(data.items || []); setHeading(`More like ${now.title}`); }
    catch (error) { setStatus(errorText(error)); }
    finally { setLoading(false); }
  }

  async function recommendFromHistory() {
    setTab("discover"); setLoading(true); setStatus("");
    try {
      const data = await readJson(await fetch(`${API}/music/recommendations?limit=30`));
      setTracks(data.items || []);
      setHeading("Picked for you");
      setStatus(data.message || `Personalised using ${data.signals || 0} listening and saved-track signals · ${data.model || "hybrid model"}.`);
    } catch (error) { setStatus(errorText(error)); }
    finally { setLoading(false); }
  }

  async function loadRadioBatch(autoPlay = false, seedOverride?: Track | null) {
    if (!radioActive || radioLoadingRef.current) return;
    radioLoadingRef.current = true;
    try {
      const seed = seedOverride || now;
      let data: any;
      if (seed?.source === "audius") {
        data = await readJson(await fetch(`${API}/music/related?source=audius&track_id=${encodeURIComponent(seed.id)}&limit=40`));
      } else {
        data = await readJson(await fetch(`${API}/music/recommendations?limit=30`));
      }
      const existing = new Set([...queueRef.current, ...(now ? [now] : []), ...history.slice(0, 25), ...saved].map(keyOf));
      let fresh = (data.items || []).filter((track: Track) => !existing.has(keyOf(track)));
      if (!fresh.length && seed?.source === "audius") {
        const fallback = await readJson(await fetch(`${API}/music/recommendations?limit=30`));
        fresh = (fallback.items || []).filter((track: Track) => !existing.has(keyOf(track)));
      }
      const nextQueue = [...queueRef.current, ...fresh];
      queueRef.current = nextQueue;
      setQueue(nextQueue);
      if (autoPlay && nextQueue.length) {
        const [first, ...rest] = nextQueue;
        queueRef.current = rest;
        setQueue(rest);
        playTrack(first);
      } else if (autoPlay && !fresh.length) {
        setRadioActive(false);
        setStatus("Radio couldn't find more new tracks. Keep listening and saving music to improve your recommendations.");
      }
    } catch (error) {
      setStatus(errorText(error));
      if (autoPlay) setRadioActive(false);
    } finally { radioLoadingRef.current = false; }
  }

  async function startRadio() {
    setLoading(true);
    setStatus("Building a radio from your listening history…");
    try {
      const seed = now;
      let data: any;
      if (seed?.source === "audius") {
        data = await readJson(await fetch(`${API}/music/related?source=audius&track_id=${encodeURIComponent(seed.id)}&limit=40`));
      } else {
        data = await readJson(await fetch(`${API}/music/recommendations?limit=30`));
      }
      let items = (data.items || []) as Track[];
      if (!items.length && seed?.source === "audius") {
        const fallback = await readJson(await fetch(`${API}/music/recommendations?limit=30`));
        items = (fallback.items || []) as Track[];
      }
      if (!items.length) {
        setStatus(data.message || "Play or save a few tracks before starting a personalised radio.");
        return;
      }
      setRadioActive(true);
      queueRef.current = items.slice(1);
      setQueue(items.slice(1));
      playTrack(items[0]);
      setTab("queue");
      setStatus("Personalised radio started. Related tracks and your local taste profile will keep the queue going.");
    } catch (error) {
      setRadioActive(false);
      setStatus(errorText(error));
    } finally { setLoading(false); }
  }

  // Plays the next queued track; radio mode fetches another provider batch at the end.
  function playNext() {
    const [next, ...rest] = queueRef.current;
    if (!next) {
      if (radioActive) { void loadRadioBatch(true); return; }
      stopAll();
      setNow(null);
      return;
    }
    queueRef.current = rest;
    setQueue(rest);
    playTrack(next);
  }
  playNextRef.current = playNext;

  function chooseFile(file: File | undefined) {
    if (!file) return;
    stopAll();
    setNow(null);
    try {
      equalizer.loadFile(file);
      setLocalName(file.name);
      setStatus("");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function togglePlayLocal() {
    if (!localName) return;
    if (localPlaying) { equalizer.pause(); setLocalPlaying(false); return; }
    try {
      await equalizer.play();
      setLocalPlaying(true);
    } catch (error) { setStatus(errorText(error)); }
  }

  function setBand(index: number, value: number) {
    equalizer.setBand(index, value);
    setGains([...equalizer.gains]);
  }

  function applyPreset(name: string) {
    equalizer.applyPreset(name);
    setGains([...equalizer.gains]);
  }

  // Queue -----------------------------------------------------------------
  function addToQueue(track: Track) {
    setQueue(current => [...current, track]);
    setStatus(`Added "${track.title}" to the queue`);
  }
  function removeFromQueue(index: number) {
    setQueue(current => current.filter((_, position) => position !== index));
  }

  // Learn explicit likes and dislikes locally.
  async function rateTrack(track: Track, vote: 1 | -1) {
    try {
      await readJson(await fetch(`${API}/music/feedback`, {
        method: "PUT", headers: { "content-type": "application/json" },
        body: JSON.stringify({ ...track, vote }),
      }));
      setTrackFeedback(current => ({ ...current, [keyOf(track)]: vote }));
      setStatus(vote === 1 ? "Got it — Arcana will look for more music like this." : "Got it — Arcana will avoid this track and reduce similar recommendations.");
    } catch (error) { setStatus(errorText(error)); }
  }

  // Saved tracks ----------------------------------------------------------
  const savedKeys = new Set(saved.map(keyOf));
  async function toggleSaved(track: Track) {
    try {
      if (savedKeys.has(keyOf(track))) {
        await readJson(await fetch(`${API}/music/saved/${track.source}/${encodeURIComponent(track.id)}`, { method: "DELETE" }));
        setSaved(current => current.filter(item => keyOf(item) !== keyOf(track)));
      } else {
        await readJson(await fetch(`${API}/music/saved`, {
          method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(track),
        }));
        setSaved(current => [track, ...current]);
      }
    } catch (error) { setStatus(errorText(error)); }
  }

  // Playlists -------------------------------------------------------------
  async function createPlaylist() {
    const name = newPlaylist.trim();
    if (!name) return;
    try {
      await readJson(await fetch(`${API}/music/playlists`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name }),
      }));
      setNewPlaylist("");
      await loadLibrary();
    } catch (error) { setStatus(errorText(error)); }
  }

  async function deletePlaylist(id: number) {
    try {
      await readJson(await fetch(`${API}/music/playlists/${id}`, { method: "DELETE" }));
      if (openPlaylist?.id === id) setOpenPlaylist(null);
      await loadLibrary();
    } catch (error) { setStatus(errorText(error)); }
  }

  async function openPlaylistView(id: number) {
    try {
      const data = await readJson(await fetch(`${API}/music/playlists/${id}`));
      const meta = playlists.find(item => item.id === id);
      setOpenPlaylist({ id, name: meta?.name ?? "Playlist", tracks: data.tracks });
    } catch (error) { setStatus(errorText(error)); }
  }

  async function addToPlaylist(playlistId: number, track: Track) {
    try {
      await readJson(await fetch(`${API}/music/playlists/${playlistId}/tracks`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(track),
      }));
      setStatus("Added to playlist");
      await loadLibrary();
      if (openPlaylist?.id === playlistId) await openPlaylistView(playlistId);
    } catch (error) { setStatus(errorText(error)); }
  }

  async function removeFromPlaylist(playlistId: number, itemId: number) {
    try {
      await readJson(await fetch(`${API}/music/playlists/${playlistId}/tracks/${itemId}`, { method: "DELETE" }));
      await openPlaylistView(playlistId);
      await loadLibrary();
    } catch (error) { setStatus(errorText(error)); }
  }

  function downloadTrack(track: Track) {
    if (track.source !== "audius" || !track.is_downloadable || !track.download_url) {
      setStatus("This track is not marked as downloadable by its creator.");
      return;
    }
    const link = document.createElement("a");
    link.href = track.download_url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.click();
    setStatus("Opening the creator-enabled Audius download for " + track.title + ".");
  }

  // A plain render function (not a component), so rows keep their identity between renders.
  function renderTrack(track: Track, index: number) {
    const isSaved = savedKeys.has(keyOf(track));
    const isPlaying = now !== null && keyOf(now) === keyOf(track);
    return (
      <li key={keyOf(track)} className={`track-row ${isPlaying ? "playing" : ""}`} style={{ animationDelay: `${Math.min(index, 12) * 30}ms` }}>
        {track.thumbnail && <img src={track.thumbnail} alt="" width={48} height={48}/>}
        <div className="track-meta">
          <strong>{track.title}</strong>
          <span className="muted">{track.artist}</span>
          {track.recommendation_reason && <small className="recommendation-reason">{track.recommendation_reason}</small>}
        </div>
        {isPlaying && <span className="eq-bars" aria-hidden="true"><i/><i/><i/></span>}
        <button className="icon-button" onClick={() => playTrack(track)} title="Play" aria-label={`Play ${track.title}`}><Play size={16}/></button>
        <button className="icon-button" onClick={() => addToQueue(track)} title="Add to queue" aria-label={`Add ${track.title} to queue`}><ListPlus size={16}/></button>
        {track.source === "audius" && track.is_downloadable && track.download_url && <button className="icon-button" onClick={() => void downloadTrack(track)} title="Download (creator enabled)" aria-label={`Download ${track.title}`}><Download size={16}/></button>}
        <button className={`icon-button ${isSaved ? "saved" : ""}`} onClick={() => void toggleSaved(track)} title={isSaved ? "Remove from saved" : "Save track"}
          aria-label={isSaved ? "Remove from saved" : "Save track"} aria-pressed={isSaved}>
          <Heart size={16} fill={isSaved ? "currentColor" : "none"}/>
        </button>
        <button className={`icon-button ${trackFeedback[keyOf(track)] === 1 ? "saved" : ""}`} onClick={() => void rateTrack(track, 1)}
          title="Recommend more like this" aria-label={`Recommend more like ${track.title}`} aria-pressed={trackFeedback[keyOf(track)] === 1}>
          <ThumbsUp size={15}/>
        </button>
        <button className={`icon-button ${trackFeedback[keyOf(track)] === -1 ? "saved" : ""}`} onClick={() => void rateTrack(track, -1)}
          title="Recommend less like this" aria-label={`Recommend less like ${track.title}`} aria-pressed={trackFeedback[keyOf(track)] === -1}>
          <ThumbsDown size={15}/>
        </button>
        {playlists.length > 0 && (
          <select className="playlist-pick" value="" aria-label="Add to playlist"
            onChange={event => { const id = Number(event.target.value); if (id) void addToPlaylist(id, track); }}>
            <option value="">Add to playlist…</option>
            {playlists.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        )}
      </li>
    );
  }

  if (!capabilityEnabled) return <section className="content-page music-page"><div className="page-title"><div><span className="eyebrow">CAPABILITY DISABLED</span><h1>Music</h1><p>Enable the Arcana Music plugin in Productivity → Plugins to use playback and playlists.</p></div></div></section>;

  return (
    <section className="content-page music-page">
      <header className="page-head">
        <h1><Music size={20}/> Music</h1>
        <p className="muted">Discover tracks, build a queue, keep favourites and playlists, or equalise a local audio file.</p>
      </header>

      <div className="music-toolbar">
        <div className="segmented" role="tablist" aria-label="Music source">
          <button className={source === "youtube" ? "active" : ""} onClick={() => { stopAll(); setSource("youtube"); }}>YouTube</button>
          <button className={source === "audius" ? "active" : ""} onClick={() => { stopAll(); setSource("audius"); }}>Audius</button>
        </div>
        <button className="secondary-button recommendation-button" onClick={() => void recommendFromHistory()} disabled={loading}><Sparkles size={14}/> For you</button>
        <button className="secondary-button recommendation-button" onClick={() => radioActive ? setRadioActive(false) : void startRadio()} disabled={loading}><Radio size={14}/> {radioActive ? "Stop radio" : "Start radio"}</button>
        <div className="segmented" role="tablist" aria-label="Music view">
          <button className={tab === "discover" ? "active" : ""} onClick={() => setTab("discover")}>Discover</button>
          <button className={tab === "queue" ? "active" : ""} onClick={() => setTab("queue")}>Queue {queue.length > 0 && <small>{queue.length}</small>}</button>
          <button className={tab === "library" ? "active" : ""} onClick={() => setTab("library")}>Library</button>
          <button className={tab === "history" ? "active" : ""} onClick={() => { setTab("history"); void loadLibrary(); }}><Clock3 size={13}/> Recently played</button>
        </div>
        {tab === "discover" && (
          <div className="music-search">
            <Search size={16}/>
            <input value={query} maxLength={100} placeholder="Search songs or artists"
              onChange={event => setQuery(event.target.value)}
              onKeyDown={event => { if (event.key === "Enter") void search(); }}/>
            <button onClick={() => void search()} disabled={loading}>Search</button>
          </div>
        )}
      </div>

      <section className="equalizer-card lastfm-card" aria-label="Last.fm integration">
        <div className="music-heading-row">
          <h2><Link2 size={17}/> Last.fm</h2>
          {lastFm.connected && <span className="muted small">Connected as {lastFm.username}</span>}
        </div>
        {!lastFm.configured && <p className="muted small">Add LASTFM_API_KEY and LASTFM_SHARED_SECRET to Arcana's private .env file, then restart. Arcana never asks for your Last.fm password.</p>}
        {lastFm.configured && !lastFm.connected && <p className="muted small">Connect using Last.fm's browser authorisation. Your session is protected with Windows encryption.</p>}
        {lastFm.connected && <p className="muted small">Arcana updates Now Playing and scrobbles eligible Audius tracks after the listening threshold. YouTube embeds are not automatically scrobbled.</p>}
        {!lastFm.connected && lastFm.configured && !lastFmToken && <button className="secondary-button" onClick={() => void beginLastFmAuth()}><Link2 size={14}/> Connect Last.fm</button>}
        {lastFmAuthUrl && <div className="playlist-create">
          <button className="secondary-button" onClick={() => void openLastFmAuth()}><ExternalLink size={14}/> Authorise Arcana on Last.fm</button>
          <button className="primary-button" onClick={() => void finishLastFmAuth()}>I've authorised — finish</button>
        </div>}
        {lastFm.connected && <button className="text-button" onClick={() => void disconnectLastFm()}><Unlink size={13}/> Disconnect</button>}
        <p className="muted small">Existing free API keys support scrobbling and Now Playing. Creating new keys and importing listening history require Last.fm Pro under its current policy.</p>
      </section>

      {now && now.source==="audius" && audiusPlaying && (
        <div className="music-spectrum"><canvas ref={visualizerRef} aria-label="Live audio spectrum visualisation"/>{now.thumbnail&&<img src={now.thumbnail} alt="" />}</div>
      )}

      {now && (
        <div className="now-bar">
          <div className="track-meta"><strong>{now.title}</strong><span className="muted">{now.artist}</span></div>
          <button className="icon-button" onClick={() => void findSimilar()} title="Find similar music" aria-label="Find similar music"><Search size={16}/></button>
          <button className="icon-button" onClick={() => playNext()} disabled={queue.length === 0} title="Next in queue" aria-label="Next in queue"><SkipForward size={16}/></button>
          <button className="icon-button" onClick={() => { stopAll(); setNow(null); }} title="Stop" aria-label="Stop"><X size={16}/></button>
        </div>
      )}

      {status && <p className="music-status" role="status">{status}</p>}

      {youtubeId && (
        <div className="music-embed">
          <iframe ref={youtubeFrameRef} title="YouTube player" src={`https://www.youtube-nocookie.com/embed/${youtubeId}?autoplay=1&rel=0&enablejsapi=1&origin=${encodeURIComponent(window.location.origin)}`}
            allow="autoplay; encrypted-media; picture-in-picture" allowFullScreen/>
          <p className="muted small">YouTube can't be equalised, and its player doesn't report when a track ends, so use Next to move on.</p>
        </div>
      )}

      {tab === "discover" && (
        <>
          <h2 className="music-heading">{loading ? "Loading..." : heading}</h2>
          <ul className="track-list stagger">
            {tracks.map((track, index) => renderTrack(track, index))}
          </ul>
        </>
      )}

      {tab === "queue" && (
        <>
          <div className="music-heading-row">
            <h2 className="music-heading">Up next</h2>
            {queue.length > 0 && <button className="text-button" onClick={() => setQueue([])}>Clear queue</button>}
          </div>
          {queue.length === 0 && <p className="empty-state">Your queue is empty. Use the list icon on any track to add it.</p>}
          <ul className="track-list stagger">
            {queue.map((track, index) => (
              <li key={`${keyOf(track)}-${index}`} className="track-row">
                {track.thumbnail && <img src={track.thumbnail} alt="" width={48} height={48}/>}
                <div className="track-meta"><strong>{track.title}</strong><span className="muted">{track.artist}</span></div>
                <button className="icon-button" onClick={() => { removeFromQueue(index); playTrack(track); }} title="Play now" aria-label={`Play ${track.title} now`}><Play size={16}/></button>
                <button className="icon-button" onClick={() => removeFromQueue(index)} title="Remove" aria-label={`Remove ${track.title} from queue`}><Trash2 size={16}/></button>
              </li>
            ))}
          </ul>
        </>
      )}

      {tab === "history" && (
        <>
          <div className="music-heading-row"><h2 className="music-heading">Recently played</h2><div><button className="text-button" onClick={()=>void recommendFromHistory()}>For you</button><button className="text-button" onClick={async()=>{await fetch(`${API}/music/history`,{method:"DELETE"});setHistory([]);}}>Clear history</button></div></div>
          {history.length===0&&<p className="empty-state">Tracks you play from YouTube or Audius will appear here.</p>}
          <ul className="track-list stagger">{history.map((track,index)=><li key={`${keyOf(track)}-${index}`} className="track-row">
            {track.thumbnail&&<img src={track.thumbnail} alt="" width={48} height={48}/>}
            <div className="track-meta"><strong>{track.title}</strong><span className="muted">{track.artist} · {track.source} · {track.played_at?new Date(track.played_at).toLocaleString():""}</span></div>
            <button className="icon-button" onClick={()=>playTrack(track)} title="Play again"><Play size={16}/></button>
          </li>)}</ul>
        </>
      )}

      {tab === "library" && (
        <>
          <h2 className="music-heading">Saved tracks</h2>
          {saved.length === 0 && <p className="empty-state">Tap the heart on any track to save it here.</p>}
          <ul className="track-list stagger">
            {saved.map((track, index) => renderTrack(track, index))}
          </ul>

          <h2 className="music-heading">Playlists</h2>
          <div className="playlist-create">
            <input value={newPlaylist} maxLength={60} placeholder="New playlist name" aria-label="New playlist name"
              onChange={event => setNewPlaylist(event.target.value)} onKeyDown={event => { if (event.key === "Enter") void createPlaylist(); }}/>
            <button className="primary-button" onClick={() => void createPlaylist()}><Plus size={15}/> Create</button>
          </div>
          <div className="playlist-list">
            {playlists.map(item => (
              <div key={item.id} className={`playlist-chip ${openPlaylist?.id === item.id ? "open" : ""}`}>
                <button onClick={() => void openPlaylistView(item.id)}><ListMusic size={15}/> {item.name} <small>{item.count}</small></button>
                <button className="icon-button" onClick={() => void deletePlaylist(item.id)} title="Delete playlist" aria-label={`Delete ${item.name}`}><Trash2 size={14}/></button>
              </div>
            ))}
          </div>
          {openPlaylist && (
            <>
              <h3 className="music-heading">{openPlaylist.name}</h3>
              {openPlaylist.tracks.length === 0 && <p className="empty-state">This playlist is empty. Use "Add to playlist" on any track.</p>}
              <ul className="track-list stagger">
                {openPlaylist.tracks.map((track, index) => (
                  <li key={track.item_id} className="track-row" style={{ animationDelay: `${Math.min(index, 12) * 30}ms` }}>
                    {track.thumbnail && <img src={track.thumbnail} alt="" width={48} height={48}/>}
                    <div className="track-meta"><strong>{track.title}</strong><span className="muted">{track.artist}</span></div>
                    <button className="icon-button" onClick={() => playTrack(track)} title="Play" aria-label={`Play ${track.title}`}><Play size={16}/></button>
                    <button className="icon-button" onClick={() => addToQueue(track)} title="Add to queue" aria-label={`Add ${track.title} to queue`}><ListPlus size={16}/></button>
                    <button className="icon-button" onClick={() => void removeFromPlaylist(openPlaylist.id, track.item_id)} title="Remove from playlist" aria-label={`Remove ${track.title} from playlist`}><Trash2 size={16}/></button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}

      <div className="equalizer-card">
        <h2>Local audio and equalizer</h2>
        <p className="muted small">Pick an audio file from this computer. It stays on your device and is never uploaded.</p>
        <label className="upload-button">
          <Upload size={16}/> Choose audio file
          <input type="file" accept="audio/*" hidden onChange={event => chooseFile(event.target.files?.[0])}/>
        </label>
        {localName && (
          <div className="local-player">
            <span className="track-name">{localName}</span>
            <button onClick={() => void togglePlayLocal()}>
              {localPlaying ? <Pause size={16}/> : <Play size={16}/>} {localPlaying ? "Pause" : "Play"}
            </button>
          </div>
        )}
        <div className="presets">
          {Object.keys(EQ_PRESETS).map(name => (
            <button key={name} onClick={() => applyPreset(name)}>{name}</button>
          ))}
        </div>
        <div className="eq-bands">
          {EQ_FREQUENCIES.map((_, index) => (
            <label key={index} className="eq-band">
              <input type="range" min={EQ_MIN_DB} max={EQ_MAX_DB} step={1} value={gains[index] ?? 0}
                onChange={event => setBand(index, Number(event.target.value))}
                aria-label={`${BAND_LABELS[index]} Hz gain`}/>
              <span>{BAND_LABELS[index]}</span>
            </label>
          ))}
        </div>
      </div>
    </section>
  );
}
