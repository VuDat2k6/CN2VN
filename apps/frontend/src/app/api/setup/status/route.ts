import { NextResponse } from "next/server";

const PYTHON_API_BASE = process.env.NEXT_PUBLIC_PYTHON_API_BASE_URL ?? "http://localhost:8000";

export async function GET() {
  try {
    const response = await fetch(`${PYTHON_API_BASE}/setup/status`, { cache: "no-store" });
    const payload = await response.json();
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        data: {
          ok: false,
          checked_at: new Date().toISOString(),
          items: [
            {
              key: "python_api",
              label: "Python API",
              status: "error",
              detail: error instanceof Error ? error.message : "Python API is not reachable.",
              required: true,
            },
          ],
          required_missing: ["python_api"],
        },
      },
      { status: 200 }
    );
  }
}
