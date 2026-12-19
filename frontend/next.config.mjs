/** @type {import('next').NextConfig} */
const nextConfig = {
  eslint: {
    ignoreDuringBuilds: true,
  },
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: "https://synergyscout-api-2-gglw.onrender.com/api/v1/:path*",
      },
      {
        // The backend health endpoint lives outside the /api/v1 prefix.
        // Proxy it too so Settings > Test connection checks Render, not Vercel.
        source: "/health",
        destination: "https://synergyscout-api-2-gglw.onrender.com/health",
      },
    ];
  },
};

export default nextConfig;
