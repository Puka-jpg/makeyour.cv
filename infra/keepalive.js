// render free sleeps after 15 idle minutes, the cold start can eat the 90s tailor budget
// the query tag makes these pings findable in render logs
const PING_URL = "https://makeyourcv-api.onrender.com/healthz?from=keepalive";

export default {
  async scheduled() {
    const res = await fetch(PING_URL);
    console.log("ping", res.status);
  },
};
