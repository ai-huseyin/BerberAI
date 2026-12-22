import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "1m", target: 50 },
    { duration: "3m", target: 200 },
    { duration: "1m", target: 0 },
  ],
  thresholds: {
    http_req_duration: ["p(95)<300", "p(99)<700"],
    http_req_failed: ["rate<0.01"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";

export default function () {
  const health = http.get(`${BASE_URL}/health`);
  check(health, { "health 200": (r) => r.status === 200 });

  const catalogue = http.get(`${BASE_URL}/api/v1/style-assistant/catalogue`);
  check(catalogue, { "catalogue 200": (r) => r.status === 200 });

  const arAssets = http.get(`${BASE_URL}/api/v1/ar-try-on/assets`);
  check(arAssets, { "ar assets 200": (r) => r.status === 200 });

  sleep(0.5);
}
