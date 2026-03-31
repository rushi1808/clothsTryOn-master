import { NextResponse } from 'next/server';

const PYTHON_API = process.env.PYTHON_API_URL || 'http://127.0.0.1:8000';

export async function POST(request) {
  try {
    const body = await request.json();
    const { personImageUrl, personImageBase64, garmentImageUrl, garmentImageBase64, provider, category, garmentClass } = body;

    const res = await fetch(`${PYTHON_API}/tryon-multi`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ personImageUrl, personImageBase64, garmentImageUrl, garmentImageBase64, provider, category, garmentClass })
    });

    if (!res.ok) {
      const err = await res.text();
      console.error('Python service error (tryon-multi):', err);
      return NextResponse.json({ error: 'Python service error' }, { status: res.status });
    }

    const data = await res.json();
    return NextResponse.json({ success: true, ...data });
  } catch (error) {
    console.error('[tryon-multi] API error:', error);
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
  }
}
