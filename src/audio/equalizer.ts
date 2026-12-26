// 10-band parametric equalizer for local audio files, adapted from Resona's Web Audio graph.
// Only media the app loads itself is processed. YouTube embeds and cross-origin streams
// don't expose decoded audio to the page, so they are played without the equalizer.

export const EQ_FREQUENCIES = [32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
export const EQ_MIN_DB = -12;
export const EQ_MAX_DB = 12;

export const EQ_PRESETS: Record<string, number[]> = {
  Flat: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
  Bass: [7, 6, 5, 3, 1, 0, 0, 0, 0, 0],
  Treble: [0, 0, 0, 0, 0, 1, 3, 5, 6, 7],
  Vocal: [-2, -1, 0, 1, 3, 4, 3, 1, 0, -1],
  Rock: [5, 4, 2, 0, -1, 1, 3, 4, 4, 4],
  Electronic: [5, 4, 1, -2, -1, 2, 1, 3, 4, 5],
  Classical: [4, 3, 2, 1, -1, -1, 0, 2, 3, 4],
};

const STORAGE_KEY = "arcana-eq-v1";

function clamp(value: number): number {
  return Math.max(EQ_MIN_DB, Math.min(EQ_MAX_DB, Number(value) || 0));
}

function readSavedGains(): number[] {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (Array.isArray(saved) && saved.length === EQ_FREQUENCIES.length) return saved.map(clamp);
  } catch { /* fall through to flat */ }
  return [...EQ_PRESETS.Flat];
}

export class Equalizer {
  readonly element: HTMLAudioElement;
  gains: number[];
  private context: AudioContext | null = null;
  private filters: BiquadFilterNode[] = [];
  private objectUrl: string | null = null;

  constructor() {
    this.element = new Audio();
    this.element.preload = "metadata";
    this.gains = readSavedGains();
  }

  // Build the filter chain once. A media element can only be connected to one graph.
  private ensureGraph(): void {
    if (this.context) return;
    const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
    if (!AudioContextClass) throw new Error("This window does not support Web Audio, so the equalizer is unavailable.");
    const context: AudioContext = new AudioContextClass();
    const source = context.createMediaElementSource(this.element);
    this.filters = EQ_FREQUENCIES.map((frequency, index) => {
      const filter = context.createBiquadFilter();
      filter.type = "peaking";
      filter.frequency.value = frequency;
      filter.Q.value = 1.1;
      filter.gain.value = this.gains[index];
      return filter;
    });
    source.connect(this.filters[0]);
    for (let i = 0; i < this.filters.length - 1; i++) this.filters[i].connect(this.filters[i + 1]);
    this.filters[this.filters.length - 1].connect(context.destination);
    this.context = context;
  }

  // Load a user-selected file. The previous file's object URL is released first.
  loadFile(file: File): void {
    this.ensureGraph();
    if (this.objectUrl) URL.revokeObjectURL(this.objectUrl);
    this.objectUrl = URL.createObjectURL(file);
    this.element.src = this.objectUrl;
  }

  async play(): Promise<void> {
    this.ensureGraph();
    if (this.context?.state === "suspended") await this.context.resume();
    await this.element.play();
  }

  pause(): void {
    this.element.pause();
  }

  setBand(index: number, gain: number): void {
    if (!Number.isInteger(index) || index < 0 || index >= EQ_FREQUENCIES.length) return;
    const value = clamp(gain);
    this.gains[index] = value;
    if (this.filters[index] && this.context) {
      this.filters[index].gain.setTargetAtTime(value, this.context.currentTime, 0.015);
    }
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(this.gains)); } catch { /* storage full or blocked */ }
  }

  applyPreset(name: string): void {
    const preset = EQ_PRESETS[name];
    if (!preset) return;
    preset.forEach((value, index) => this.setBand(index, value));
  }

  dispose(): void {
    this.element.pause();
    if (this.objectUrl) URL.revokeObjectURL(this.objectUrl);
    this.objectUrl = null;
    void this.context?.close();
    this.context = null;
  }
}
