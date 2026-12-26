// Easter eggs. They are handled in the window, so they never reach the model or the chat history.

export type Egg = { pattern: RegExp; reply: string };

export const EGGS: Egg[] = [
  { pattern: /^\s*i am iron man\.?\s*$/i, reply: "Of course you are, sir. Shall I power up the suit?" },
  { pattern: /^\s*(hello|hi|hey) jarvis\.?\s*$/i, reply: "At your service." },
  { pattern: /^\s*make it so\.?\s*$/i, reply: "Engaging." },
  { pattern: /^\s*(are you there|you there)\??\s*$/i, reply: "Always, sir. The reactor is steady." },
];

// Up, Up, Down, Down, Left, Right, Left, Right, B, A
export const KONAMI = ["ArrowUp", "ArrowUp", "ArrowDown", "ArrowDown", "ArrowLeft", "ArrowRight", "ArrowLeft", "ArrowRight", "b", "a"];

export function matchEgg(text: string): Egg | null {
  return EGGS.find(egg => egg.pattern.test(text)) ?? null;
}
