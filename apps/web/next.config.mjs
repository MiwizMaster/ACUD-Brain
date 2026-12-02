/** Giao diện gọi API cùng origin (/api/v1). Sau reverse proxy Caddy, /api đi thẳng tới service api.
 *  Khi chạy riêng (dev), đặt API_INTERNAL_URL để Next chuyển tiếp /api/*. */
const api = process.env.API_INTERNAL_URL;

const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  async rewrites() {
    return api ? [{ source: "/api/:path*", destination: `${api}/api/:path*` }] : [];
  },
};

export default nextConfig;
