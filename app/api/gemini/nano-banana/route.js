import { NextResponse } from 'next/server';

const PYTHON_API_URL = process.env.PYTHON_API_URL || 'http://127.0.0.1:8000';

export async function POST(req) {
  try {
    const body = await req.json();

    console.log(`[/api/gemini/nano-banana] Proxying request to: ${PYTHON_API_URL}/nano-banana`);
    const pythonRes = await fetch(`${PYTHON_API_URL}/nano-banana`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      },
      body: JSON.stringify(body)
    });

    if (!pythonRes.ok) {
      const errorText = await pythonRes.text();
      console.error(`[/api/gemini/nano-banana] Python error: ${pythonRes.status} - ${errorText}`);
      return NextResponse.json({ error: 'AI Service Error', detail: errorText }, { status: pythonRes.status });
    }

    const data = await pythonRes.json();
    return NextResponse.json(data);
  } catch (err) {
    console.error('[/api/gemini/nano-banana] PROXY ERROR:', err);
    return NextResponse.json(
      { error: 'Failed to reach AI service', detail: err?.message },
      { status: 502 }
    );
  }
}