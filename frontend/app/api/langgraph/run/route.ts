import { NextRequest } from "next/server";

export async function POST(request: NextRequest) {
  const apiKey = process.env.AGENT_API_KEY;
  if (!apiKey) {
    return Response.json({ error: "Agent API is not configured" }, { status: 503 });
  }

  const reader = request.body?.getReader();
  if (!reader) return Response.json({ error: "Request body is required" }, { status: 400 });
  const chunks: Uint8Array[] = [];
  let totalBytes = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      totalBytes += value.byteLength;
      if (totalBytes > 20_000) {
        await reader.cancel();
        return Response.json({ error: "Request is too large" }, { status: 413 });
      }
      chunks.push(value);
    }
  } catch {
    return Response.json({ error: "Unable to read request" }, { status: 400 });
  }

  let payload: { query?: unknown; session_id?: unknown };
  try {
    const bytes = new Uint8Array(totalBytes);
    let offset = 0;
    for (const chunk of chunks) {
      bytes.set(chunk, offset);
      offset += chunk.byteLength;
    }
    const parsed: unknown = JSON.parse(new TextDecoder().decode(bytes));
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return Response.json({ error: "Invalid request body" }, { status: 400 });
    }
    payload = parsed as { query?: unknown; session_id?: unknown };
  } catch {
    return Response.json({ error: "Invalid JSON request" }, { status: 400 });
  }
  if (typeof payload.query !== "string" || payload.query.trim().length < 1 || payload.query.length > 10_000) {
    return Response.json({ error: "query must contain 1 to 10000 characters" }, { status: 422 });
  }
  if (payload.session_id !== undefined && (typeof payload.session_id !== "string" || !/^[A-Za-z0-9_.:-]{1,128}$/.test(payload.session_id))) {
    return Response.json({ error: "Invalid session_id" }, { status: 422 });
  }

  try {
    const baseUrl = process.env.AGENT_API_URL || "http://localhost:8000";
    const upstream = await fetch(`${baseUrl.replace(/\/$/, "")}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: JSON.stringify({ message: payload.query.trim(), session_id: payload.session_id }),
      cache: "no-store",
      signal: AbortSignal.timeout(125_000),
    });
    const data = await upstream.json();
    if (!upstream.ok) return Response.json(data, { status: upstream.status });
    return Response.json({
      final_output: data.response,
      reflection_rounds: data.reflection_rounds,
      reflection_score: data.reflection_score,
      critic_verdict: data.critic_verdict,
      plan: data.plan,
    });
  } catch {
    return Response.json({ error: "Agent API is unavailable" }, { status: 503 });
  }
}
