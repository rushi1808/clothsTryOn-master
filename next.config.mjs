/** @type {import('next').NextConfig} */
const nextConfig = {
  // Security: API_KEY is no longer exposed to the client.
  // It is accessed securely on the server side via 'services/gemini.js'.
  reactStrictMode: false,

  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'images.unsplash.com' },
      { protocol: 'https', hostname: 'plus.unsplash.com' },
      { protocol: 'https', hostname: 'lh3.googleusercontent.com' },
      { protocol: 'https', hostname: 'shopping-phinf.pstatic.net' },
    ],
  },
  // Increase body size limit for API routes to handle large base64 images
  experimental: {
    serverActions: {
      bodySizeLimit: '10mb',
    },
  },
};

export default nextConfig;