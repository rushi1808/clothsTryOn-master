import { NextResponse } from 'next/server';
import http from 'http';

const FLASK_BACKEND_URL_BASE = '127.0.0.1';
const FLASK_BACKEND_PORT = 5555;

export async function POST(req) {
  try {
    const body = await req.json();
    const bodyString = JSON.stringify(body);

    console.log(`[/api/tryon] Proxying POST to Flask at ${FLASK_BACKEND_URL_BASE}:${FLASK_BACKEND_PORT}/tryon...`);

    return new Promise((resolve) => {
      const options = {
        hostname: FLASK_BACKEND_URL_BASE,
        port: FLASK_BACKEND_PORT,
        path: '/tryon',
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Content-Length': Buffer.byteLength(bodyString)
        },
        timeout: 180000
      };

      const flaskReq = http.request(options, (flaskRes) => {
        let responseData = '';
        flaskRes.on('data', (chunk) => {responseData += chunk;});
        flaskRes.on('end', () => {
          try {
            const data = JSON.parse(responseData);
            resolve(NextResponse.json(data, { status: flaskRes.statusCode }));
          } catch (e) {
            resolve(NextResponse.json({ error: 'Invalid JSON from Flask', detail: responseData }, { status: 500 }));
          }
        });
      });

      flaskReq.on('error', (err) => {
        console.error('[/api/tryon] HTTP REQUEST ERROR:', err);
        resolve(NextResponse.json(
          { error: 'Failed to reach try-on backend', detail: err.message, code: err.code },
          { status: 502 }
        ));
      });

      flaskReq.on('timeout', () => {
        flaskReq.destroy();
        resolve(NextResponse.json({ error: 'Flask backend timeout' }, { status: 504 }));
      });

      flaskReq.write(bodyString);
      flaskReq.end();
    });
  } catch (err) {
    console.error('[/api/tryon] DATA ERROR:', err);
    return NextResponse.json({ error: 'Payload error', detail: err.message }, { status: 400 });
  }
}

export async function GET() {
  // Health check passthrough (using fetch as it works for GET)
  const FLASK_HEALTH = `http://${FLASK_BACKEND_URL_BASE}:${FLASK_BACKEND_PORT}/health`;
  try {
    const res = await fetch(FLASK_HEALTH);
    const data = await res.json();
    return NextResponse.json(data);
  } catch (err) {
    console.error('[/api/tryon] HEALTH ERROR:', err);
    return NextResponse.json({ status: 'backend_offline', detail: err?.message }, { status: 503 });
  }
}