/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      { source: "/api/langgraph/:path*", destination: "http://localhost:8001/langgraph/:path*" },
    ];
  },
};
module.exports = nextConfig;
