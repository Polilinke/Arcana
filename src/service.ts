// Shared helpers for talking to the local Arcana sidecar.
export const API = "http://127.0.0.1:8765";

// Parse a service response once: report HTTP errors with the service's own message.
export async function readJson(response: Response): Promise<any> {
  const text = await response.text();
  let data: any = {};
  try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
  if (!response.ok) {
    const detail = data.detail && typeof data.detail === "object" && "message" in data.detail
      ? data.detail.message
      : Array.isArray(data.detail)
        ? data.detail.map((item: any) => item.msg).join("; ")
        : data.detail;
    const error = new Error(detail || `Request failed (${response.status})`) as Error & { code?: string };
    error.code = data.detail && typeof data.detail === "object" ? data.detail.code ?? undefined : undefined;
    throw error;
  }
  return data;
}

export function errorText(error: unknown): string {
  if (error instanceof TypeError) return "Could not reach the Arcana service.";
  return error instanceof Error ? error.message : String(error);
}
