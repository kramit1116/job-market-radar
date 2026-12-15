/** The browser talks only to this origin; /api is forwarded to the Python API, so no CORS and no API address in the page. */
const api = process.env.RADAR_API ?? "http://localhost:8000";
export default {
  output: "standalone",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
};
