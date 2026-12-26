import { AiServiceError, callAiService } from "@/lib/ai-service";

// The agent makes several model calls, so it gets four minutes.
export async function POST(request: Request) {
  try {
    const body = await request.text();
    return Response.json(await callAiService<{ id: string }>("/cases", body, 240));
  } catch (error) {
    if (error instanceof AiServiceError) {
      return Response.json({ code: error.code }, { status: error.status });
    }
    const slow = error instanceof Error && error.name === "TimeoutError";
    const code = slow ? "MODEL_TIMEOUT" : "AI_SERVICE_DOWN";
    return Response.json({ code }, { status: 502 });
  }
}
