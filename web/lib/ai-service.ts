// This import makes the build fail if browser code ever imports this file.
import "server-only";

const AI_SERVICE_URL = process.env.AI_SERVICE_URL ?? "http://127.0.0.1:8000";

export class AiServiceError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
  ) {
    super(code);
  }
}

/** Calls the Python service. Only the Next.js server can use this. */
export async function callAiService<T>(
  path: string,
  body?: string,
  seconds = 10,
): Promise<T> {
  const reply = await fetch(`${AI_SERVICE_URL}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body,
    cache: "no-store",
    signal: AbortSignal.timeout(seconds * 1000),
  });
  if (!reply.ok) {
    // Error replies can repeat what the person typed, so only a code is kept.
    const error = await reply.json().catch(() => null);
    const code = typeof error?.detail === "string" ? error.detail : "WRONG_INPUT";
    throw new AiServiceError(reply.status, code);
  }
  return reply.json() as Promise<T>;
}
