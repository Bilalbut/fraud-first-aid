import { AiServiceError, callAiService } from "@/lib/ai-service";

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  try {
    const path = `/cases/${encodeURIComponent(id)}/send`;
    return Response.json(await callAiService(path, await request.text(), 30));
  } catch (error) {
    const known = error instanceof AiServiceError;
    // Without a clear answer the email may have gone out.
    const code = known ? error.code : "SEND_UNSURE";
    return Response.json({ code }, { status: known ? error.status : 502 });
  }
}
