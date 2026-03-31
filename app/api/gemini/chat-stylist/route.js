import { NextResponse } from 'next/server';

const PYTHON_API = process.env.PYTHON_API_URL || 'http://localhost:8000';

export async function POST(request) {
  try {
    const body = await request.json();
    const { history, message, outfitContext, closetInventory } = body;

    const res = await fetch(`${PYTHON_API}/chat-stylist`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ history, message, outfitContext, closetInventory })
    });

    if (!res.ok) {
      const err = await res.text();
      console.error('Python service error (chat-stylist):', err);
      return NextResponse.json({ error: 'Python service error' }, { status: res.status });
    }

    const data = await res.json();
    return NextResponse.json({ success: true, ...data });
  } catch (error) {
    console.error('[chat-stylist] API error:', error);
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
  }
}