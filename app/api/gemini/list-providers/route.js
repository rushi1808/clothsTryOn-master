import { NextResponse } from 'next/server';

const PYTHON_API = process.env.PYTHON_API_URL || 'http://127.0.0.1:8000';

export async function GET() {
  try {
    const res = await fetch(`${PYTHON_API}/list-providers`, {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) {
      // Return default providers if Python service not running
      return NextResponse.json({
        providers: [
          { id: 'gemini', name: 'Gemini Flash', label: '⚡ Gemini Flash', available: true, description: 'Google Gemini 2.0 Flash' },
          { id: 'kling', name: 'Kling AI', label: '🤖 Kling AI', available: false, description: 'Kolors Virtual Try-On' },
          { id: 'segmind', name: 'Segmind', label: '🎨 Segmind', available: false, description: 'Try-On Diffusion API' },
          { id: 'nova', name: 'Nova Canvas', label: '☁️ Nova Canvas', available: false, description: 'Amazon Nova Canvas' },
          { id: 'flux2', name: 'FLUX.2 Pro', label: '🔥 FLUX.2 Pro', available: false, description: 'BFL FLUX.2 Pro' },
          { id: 'luma', name: 'Luma AI', label: '✨ Luma Photon', available: false, description: 'Luma AI Photon-1' },
        ]
      });
    }
    const data = await res.json();
    return NextResponse.json(data);
  } catch {
    return NextResponse.json({
      providers: [
        { id: 'gemini', name: 'Gemini Flash', label: '⚡ Gemini Flash', available: true, description: 'Google Gemini 2.0 Flash (default)' },
      ]
    });
  }
}
