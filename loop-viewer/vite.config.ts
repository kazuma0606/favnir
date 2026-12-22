import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    // 開発のときは、別に起動した読み取り口（npm run serve）へ渡す
    proxy: { "/api": "http://127.0.0.1:4517" },
  },
  test: {
    include: ["{src,server,sample}/**/*.test.ts"],
  },
});
