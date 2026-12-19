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
    ];
  },
};

export default nextConfig;
