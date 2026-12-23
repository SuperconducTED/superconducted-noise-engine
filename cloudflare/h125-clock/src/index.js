// The clock of the #125 run. GitHub drops scheduled runs, so GitHub's schedule is not used:
// this Worker asks for each morning's run by request, several times, until the day is claimed.
//
// Asking twice is safe and asking never is not: `scripts/hardware_cloud.py` lets one run claim a
// day, and any other run stops. So whenever the answer about the claim is unclear, this asks.

const JOBS = 14;
const TRIES = 3;
const DAY_MS = 86_400_000;

export function dayNumber(now, firstDay) {
  const first = /^\d{4}-\d{2}-\d{2}$/.test(firstDay ?? "") ? Date.parse(`${firstDay}T00:00:00Z`) : NaN;
  if (Number.isNaN(first)) throw new Error(`FIRST_DAY is not a date: ${firstDay}`);
  return Math.floor((now.getTime() - first) / DAY_MS) + 1;
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function askForMorning(env, now, fetcher = fetch, pause = wait) {
  const number = dayNumber(now, env.FIRST_DAY);
  if (number < 1 || number > JOBS + 1) return "outside the run";

  const api = `https://api.github.com/repos/${env.REPO}`;
  const headers = {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${env.GITHUB_TOKEN}`,
    "User-Agent": "h125-clock",
    "X-GitHub-Api-Version": "2022-11-28",
  };

  // Day 15 can be repeated, so it is done only when the routine has closed the run.
  const day = now.toISOString().slice(0, 10);
  const done = number > JOBS ? "closed.json" : `claims/${day}.json`;
  const branch = encodeURIComponent(env.DATA_BRANCH);
  try {
    const read = await fetcher(`${api}/contents/${done}?ref=${branch}`, { headers });
    if (read.status === 200) return "claimed";
    console.log(`${done}: ${read.status}`);
  } catch (error) {
    console.log(`${done}: ${error.message}`);
  }

  let last = "";
  for (let attempt = 1; attempt <= TRIES; attempt += 1) {
    try {
      const asked = await fetcher(`${api}/actions/workflows/${env.WORKFLOW}/dispatches`, {
        method: "POST",
        headers,
        body: JSON.stringify({ ref: "main", inputs: { mode: "morning" } }),
      });
      if (asked.ok) return "asked";
      last = `GitHub answered ${asked.status}`;
    } catch (error) {
      last = error.message;
    }
    console.log(`try ${attempt}: ${last}`);
    if (attempt < TRIES) await pause(5000 * attempt);
  }
  throw new Error(`day ${number} (${day}) was not asked for: ${last}`);
}

export default {
  async scheduled(controller, env) {
    const said = await askForMorning(env, new Date(controller.scheduledTime));
    console.log(`${new Date(controller.scheduledTime).toISOString()}: ${said}`);
  },
};
