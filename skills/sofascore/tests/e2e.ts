// Live check: fetches every endpoint listed in references/endpoints.md through
// scripts/fetch.ts and checks the compacted fields that SKILL.md relies on.
// Run from the skill folder: bun tests/e2e.ts
import assert from "node:assert/strict";

const SUPER_LIG = 52;

const run = async (...args: string[]) => {
	const child = Bun.spawn(["bun", "scripts/fetch.ts", ...args]);
	return new Response(child.stdout).json();
};
const get = async (endpoint: string) => {
	const data = await run(endpoint);
	assert(!data.error, `${endpoint}: ${JSON.stringify(data.error)}`);
	return data;
};

const { seasons } = await get(`unique-tournament/${SUPER_LIG}/seasons`);
const season = `unique-tournament/${SUPER_LIG}/season/${seasons[0].id}`;
const [match] = (await get(`${season}/events/last/0`)).events;
const [{ event }, lineups] = await Promise.all([
	get(`event/${match.id}`),
	get(`event/${match.id}/lineups`),
]);
const starter = lineups.home.players[0];

const ids: Record<string, string | number> = {
	e: match.id,
	code: event.customId,
	t: match.home.id,
	p: starter.player.id,
	ut: SUPER_LIG,
	s: seasons[0].id,
	n: match.round,
	date: match.start.slice(0, 10),
};

const catalog = await Bun.file("references/endpoints.md").text();
const endpoints = [...catalog.matchAll(/^\| `([^`]+)` \|/gm)].map(([, path]) =>
	path.replace(/\{(\w+)\}/g, (_, key) => String(ids[key])),
);

const failures: string[] = [];
const BATCH = 5; // Stay gentle on an API that is not ours.
for (let i = 0; i < endpoints.length; i += BATCH) {
	await Promise.all(
		endpoints.slice(i, i + BATCH).map(async (endpoint) => {
			const { error } = await run(endpoint);
			if (error) failures.push(`${error.status} ${endpoint}`);
		}),
	);
}

const { markets } = await get(`event/${match.id}/odds/1/all`);
const [home, draw, away] = markets[0].choices.map((c: any) =>
	Number.parseFloat(c.probability),
);
assert(Math.abs(home + draw + away - 100) < 0.3, "1X2 adds up to 100%");
assert.match(match.start, /^\d{4}-\d\d-\d\d \d\d:\d\d GMT/);
assert.match(match.score, /^\d+-\d+$/);
assert(starter.statistics.rating > 0, "lineups include ratings");
assert.equal(lineups.home.startingLines.flat().length, 11);

const [live] = (await run("--limit", "1", "sport/football/events/live")).events;
if (live) assert(live.home.name && live.status, "live rows are compacted");

console.log(`${endpoints.length - failures.length}/${endpoints.length} endpoints work`);
if (failures.length) {
	console.error(failures.join("\n"));
	process.exit(1);
}
