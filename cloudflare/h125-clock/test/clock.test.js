// node --test cloudflare/h125-clock/test/
import assert from "node:assert/strict";
import { test } from "node:test";

import { askForMorning, dayNumber } from "../src/index.js";

const ENV = {
  FIRST_DAY: "2026-12-29",
  REPO: "owner/repo",
  WORKFLOW: "hardware-125.yml",
  DATA_BRANCH: "data/hardware-125",
  GITHUB_TOKEN: "secret-value",
};
const at = (text) => new Date(text);
const quiet = async () => {};

// A GitHub that answers the read of a file with `read` and each request for a run with the next of `asks`.
function github(read, asks = [200]) {
  const calls = [];
  const answers = [...asks];
  const fetcher = async (url, init = {}) => {
    calls.push({ url, method: init.method ?? "GET", body: init.body, headers: init.headers });
    const status = init.method === "POST" ? answers.shift() : read;
    if (status === "down") throw new Error("no network");
    return new Response(status === 204 ? null : "{}", { status });
  };
  return { calls, fetcher, posts: () => calls.filter((c) => c.method === "POST") };
}

test("the run's days are numbered from the first day, in UTC", () => {
  assert.equal(dayNumber(at("2026-12-29T03:15:00Z"), "2026-12-29"), 1);
  assert.equal(dayNumber(at("2027-01-12T06:00:00Z"), "2026-12-29"), 15);
  assert.equal(dayNumber(at("2026-12-28T23:59:59Z"), "2026-12-29"), 0);
});

test("a first day that is missing or not a date is an error, not a silent day off", () => {
  for (const wrong of [undefined, "", "29 December", "2026-13-40"]) {
    assert.throws(() => dayNumber(at("2026-12-29T03:15:00Z"), wrong));
  }
});

test("outside the run nothing is asked or read", async () => {
  for (const time of ["2026-12-28T03:15:00Z", "2027-01-13T03:15:00Z"]) {
    const hub = github(404);
    assert.equal(await askForMorning(ENV, at(time), hub.fetcher, quiet), "outside the run");
    assert.equal(hub.calls.length, 0);
  }
});

test("a day nobody claimed is asked for, on main", async () => {
  const hub = github(404);
  assert.equal(await askForMorning(ENV, at("2026-12-29T03:15:00Z"), hub.fetcher, quiet), "asked");
  assert.ok(hub.calls[0].url.includes("/contents/claims/2026-12-29.json?ref=data%2Fhardware-125"));
  const [post] = hub.posts();
  assert.ok(post.url.endsWith("/repos/owner/repo/actions/workflows/hardware-125.yml/dispatches"));
  assert.deepEqual(JSON.parse(post.body), { ref: "main", inputs: { mode: "morning" } });
});

test("a claimed day is left alone", async () => {
  const hub = github(200);
  assert.equal(await askForMorning(ENV, at("2026-12-29T03:46:00Z"), hub.fetcher, quiet), "claimed");
  assert.equal(hub.posts().length, 0);
});

test("day 15 is done when the run is closed, not when it is claimed", async () => {
  const hub = github(404);
  await askForMorning(ENV, at("2027-01-12T06:00:00Z"), hub.fetcher, quiet);
  assert.ok(hub.calls[0].url.includes("/contents/closed.json?"));
  assert.equal(hub.posts().length, 1);
});

test("when the claim cannot be read, the run is asked for anyway", async () => {
  for (const read of [401, 403, 500, "down"]) {
    const hub = github(read);
    const said = await askForMorning(ENV, at("2026-12-29T03:15:00Z"), hub.fetcher, quiet);
    assert.equal(said, "asked", String(read));
  }
});

test("a request that fails is repeated, and 204 is also a yes", async () => {
  const hub = github(404, [500, "down", 204]);
  assert.equal(await askForMorning(ENV, at("2026-12-29T03:15:00Z"), hub.fetcher, quiet), "asked");
  assert.equal(hub.posts().length, 3);
});

test("three failures are an error, and the token is not in it", async () => {
  const hub = github(404, [401, 401, 401]);
  await assert.rejects(
    askForMorning(ENV, at("2026-12-29T03:15:00Z"), hub.fetcher, quiet),
    (error) => /401/.test(error.message) && !error.message.includes("secret-value"),
  );
});

test("GitHub gets the token and a user agent, which it requires", async () => {
  const hub = github(404);
  await askForMorning(ENV, at("2026-12-29T03:15:00Z"), hub.fetcher, quiet);
  for (const call of hub.calls) {
    assert.equal(call.headers.Authorization, "Bearer secret-value");
    assert.ok(call.headers["User-Agent"]);
  }
});
