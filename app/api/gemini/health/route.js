import { NextResponse } from 'next/server';

const PYTHON_API = process.env.PYTHON_API_URL || 'http://localhost:8000';

export async function GET() {
  try {
    const res = await fetch(`${PYTHON_API}/health`, {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' },
      // Timeout after 2 seconds for health check
      signal: AbortSignal.timeout(2000)
    });

    if (res.ok) {
      const data = await res.json();
      return NextResponse.json(data);
    }

    return NextResponse.json({ status: 'unhealthy' }, { status: 503 });
  } catch (error) {
    return NextResponse.json({ status: 'offline' }, { status: 503 });
  }
}