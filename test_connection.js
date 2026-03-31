const fetch = require('node-fetch'); // or just global fetch in Node 18+

async function test() {
  const url = 'http://127.0.0.1:5001/tryon';
  console.log(`Testing POST to ${url}...`);
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ person_image: 'test', garment_image: 'test' })
    });
    console.log(`Status: ${res.status}`);
    const data = await res.json();
    console.log('Data:', data);
  } catch (err) {
    console.error('Fetch error:', err.message);
    if (err.cause) console.error('Cause:', err.cause);
  }
}

test();
