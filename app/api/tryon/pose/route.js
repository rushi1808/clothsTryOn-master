import { NextResponse } from 'next/server';

const FLASK_BACKEND_URL = process.env.FLASK_BACKEND_URL || 'http://localhost:5001';

export async function POST(req) {
  try {
    const body = await req.json();
    const flaskRes = await fetch(`${FLASK_BACKEND_URL}/detect-pose`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(30_000)
    });
    const data = await flaskRes.json();
    return NextResponse.json(data, { status: flaskRes.status });
  } catch (err) {
    return NextResponse.json({ error: 'Backend unreachable', detail: err?.message }, { status: 502 });
  }
}