export async function GET() {
  try {
    const baseUrl = process.env.AGENT_API_URL || "http://localhost:8000";
    const res = await fetch(`${baseUrl.replace(/\/$/, "")}/health`, { cache: "no-store" });
    const data = await res.json();
    return Response.json(data);
  } catch {
    return Response.json({ status: "unreachable", ollama: false }, { status: 503 });
  }
}
