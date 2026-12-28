// render free sleeps after 15 idle minutes, the cold start can eat the 90s tailor budget
const PING_URL = "https://makeyourcv-api.onrender.com/healthz";

export default {
  async scheduled() {
    const res = await fetch(PING_URL);
    console.log("ping", res.status);
  },
};
