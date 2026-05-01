/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Proxie les appels /api/v1/* vers le backend FastAPI en dev.
  // En prod tu utiliseras un reverse proxy (Caddy/nginx) ou la même origine.
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: "http://127.0.0.1:8000/api/v1/:path*",
      },
    ];
  },
};

export default nextConfig;
