

export default function robots() {
  return {
    rules: [
    {
      userAgent: '*',
      allow: '/',
      disallow: ['/api/']
    }],

    sitemap: 'https://ClothsTryOn.com/sitemap.xml'
  };
}