export async function GET() {
  try {
    const res = await fetch("http://localhost:8000/health");
    const data = await res.json();
    return Response.json(data);
  } catch {
    return Response.json({ status: "unreachable", redis: false }, { status: 503 });
  }
}
