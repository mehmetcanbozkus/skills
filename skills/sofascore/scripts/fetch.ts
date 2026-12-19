#!/usr/bin/env bun
// Fetches SofaScore endpoints in parallel and prints compact JSON.
// Run it with Bun. SofaScore answers the same request from Node.js or curl with 403.
import { parseArgs } from "node:util";

const API = "https://www.sofascore.com/api/v1/";
// Responses normally arrive in under 2 s; 15 s tolerates a slow connection.
const TIMEOUT_MS = 15_000;
const INLINE_WIDTH = 400;
const USAGE = `Usage: bun scripts/fetch.ts [--limit N] [--raw] <endpoint>...

  bun scripts/fetch.ts event/16483937 event/16483937/incidents
  bun scripts/fetch.ts --limit 20 sport/football/events/live

  --limit N  Keep the first N items of every list
  --raw      Print the untouched API response`;

type Json = any;

// Translations, colors, UI flags and duplicate encodings. They are most of the
// payload and never answer a question. Use --raw to see them.
const NOISE = new Set(
	`fieldTranslations slug sofascoreId userCount nameCode shortName firstName lastName
	teamColors playerColor goalkeeperColor primaryColorHex secondaryColorHex flag alpha2
	alpha3 disabled editor isEditor feedLocked finalResultOnly detailId eventState
	eventFilters changes customStatusFlag seasonCoverageInfo editorEntity subTeams
	crowdsourcingDataDisplayEnabled crowdsourcingEnabled displayInverseHomeAwayTeams
	hasGlobalHighlights hasEventPlayerStatistics hasEventPlayerHeatMap hasXg
	hasPerformanceGraphFeature hasRounds liveActivityEnabled showTotoPromo
	correctAiInsight correctHalftimeAiInsight compareCode statisticsType valueType
	renderType homeValue awayValue homeTotal awayTotal avgRatingVersion
	statisticalVersion marketValueCurrency timezoneEventCount draw slipContent sourceId
	fid structureType marketId liveStreamUrl venueCoordinates tieBreakingRule
	seasonRatingBreakdown externalType reversedPeriodTime reversedPeriodTimeSeconds
	periodTimeSeconds timeSeconds footballPassingNetworkAction playerName statusTime
	hasBet365LiveStream bet365ExcludedCountryCodes seasonStatisticsType ratingVersions
	passValueNormalized dribbleValueNormalized defensiveValueNormalized
	goalkeeperValueNormalized foreignPlayers nationalPlayers timeActive
	hasNextRoundLink automaticProgression dateOfBirth jerseyNumber deceased underage
	proposedMarketValue`.split(/\s+/),
);

const round = (n: number, digits: number) => Number(n.toFixed(digits));

// Local time with its offset, e.g. "2026-12-19 19:00 GMT+03:00".
const localTime = (seconds: number) =>
	new Date(seconds * 1000)
		.toLocaleString("sv-SE", {
			year: "numeric",
			month: "2-digit",
			day: "2-digit",
			hour: "2-digit",
			minute: "2-digit",
			timeZoneName: "longOffset",
		})
		.replace(",", "");

// SofaScore sends `time.initial` only while a football clock is running.
const liveMinute = (event: Json) => {
	const { initial, max, currentPeriodStartTimestamp: start } = event.time ?? {};
	if (event.status?.type !== "inprogress" || initial == null || !start) return;
	const minute = Math.floor((Date.now() / 1000 - start + initial) / 60) + 1;
	const end = max / 60;
	return minute > end ? `${end}+${minute - end}` : `${minute}`;
};

const ref = ({ id, name, position, city }: Json) => ({
	id,
	name,
	position,
	city: city?.name,
});

const isEvent = (v: Json) => v.homeTeam && v.awayTeam && v.status;

const compactEvent = (e: Json) => {
	const score = (key: string) =>
		e.homeScore?.[key] == null
			? undefined
			: `${e.homeScore[key]}-${e.awayScore?.[key]}`;
	return {
		id: e.id,
		start: localTime(e.startTimestamp),
		status: e.status.description,
		minute: liveMinute(e),
		home: ref(e.homeTeam),
		score: score("current"),
		penalties: score("penalties"),
		aggregate: score("aggregated"),
		away: ref(e.awayTeam),
		tournament: compactTournament(e.tournament),
		season: e.season?.id,
		round: e.roundInfo?.name ?? e.roundInfo?.round,
		player: e.player,
	};
};

// `tournament.id` names one stage. Endpoints need the unique-tournament id.
const compactTournament = (t: Json) => ({
	id: t.uniqueTournament?.id,
	name: t.name,
	country: t.category?.name,
});

const decimal = (fraction: string) => {
	const [num, den] = fraction.split("/").map(Number);
	return 1 + num / den;
};

// Dividing by the sum of inverse odds removes the bookmaker margin. Two of the
// three double-chance outcomes win, so those probabilities add up to 200%.
const compactMarket = (m: Json) => {
	const inverse = m.choices.map((c: Json) => 1 / decimal(c.fractionalValue));
	const margin = inverse.reduce((a: number, b: number) => a + b, 0);
	const total = m.marketName === "Double chance" ? 200 : 100;
	return {
		market: m.marketName,
		line: m.choiceGroup,
		live: m.isLive || undefined,
		suspended: m.suspended || undefined,
		choices: m.choices.map((c: Json, i: number) => ({
			name: c.name,
			opening: c.initialFractionalValue
				? round(decimal(c.initialFractionalValue), 3)
				: undefined,
			odds: round(decimal(c.fractionalValue), 3),
			probability: `${round((inverse[i] / margin) * total, 1)}%`,
			won: c.winning,
		})),
	};
};

// Starters are listed in formation order, each line from right to left. Their
// `position` is the usual one, so it misplaces a midfielder playing in defense.
const startingLines = ({ formation, players }: Json) => {
	if (!formation || !players) return;
	const starters = players
		.filter((p: Json) => !p.substitute)
		.map((p: Json) => p.player.name);
	return [1, ...formation.split("-").map(Number)].map((size) =>
		starters.splice(0, size),
	);
};

const compact = (value: Json, key: string, limit: number, depth = 0): Json => {
	if (typeof value === "number") {
		if (/^(dateOfBirth|contractUntil|foundationDate|transferDate|debut)Timestamp$/.test(key))
			return new Date(value * 1000).toISOString().slice(0, 10);
		if (/Timestamp$/.test(key)) return localTime(value);
		if (key === "addedTime" && value === 999) return undefined; // API placeholder
		return round(value, 3);
	}
	if (value === null || typeof value !== "object") return value;
	if (Array.isArray(value)) {
		const isList = typeof value[0] === "object";
		const items = value
			.slice(0, isList ? limit : undefined)
			.map((item) => compact(item, "", limit, depth + 1));
		const hidden = value.length - items.length;
		return hidden > 0 ? [...items, `${hidden} more, raise --limit`] : items;
	}
	if (value.marketName && value.choices?.every((c: Json) => c.fractionalValue))
		return compactMarket(value);
	// The requested entity itself sits at depth 1 and keeps its details.
	if (depth > 1 && isEvent(value)) return compactEvent(value);
	if (key === "tournament") return compactTournament(value);
	if (depth > 1 && key !== "entity" && value.slug && value.name && value.id)
		return ref(value);

	const entries = Object.entries(value).filter(
		([k, v]) =>
			!NOISE.has(k) &&
			// Lineups list some 60 statistics per player, most of them 0.
			!(v === 0 && key === "statistics" && "minutesPlayed" in value),
	);
	// A squad row holds nothing but the player, so keep the player's details.
	const isWrapper = entries.length === 1 && typeof entries[0][1] === "object";
	return {
		minute: isEvent(value) ? liveMinute(value) : undefined,
		startingLines: startingLines(value),
		...Object.fromEntries(
			entries.map(([k, v]) => [
				k,
				compact(v, isWrapper ? "entity" : k, limit, depth + 1),
			]),
		),
	};
};

// One line per record: breaks only long objects that contain other objects.
const print = (value: Json, indent = ""): string => {
	const inline = JSON.stringify(value);
	const isFlat = Object.values(value ?? {}).every((v) => typeof v !== "object");
	if (isFlat || inline.length <= INLINE_WIDTH) return inline;
	const inner = `${indent} `;
	const lines = Array.isArray(value)
		? value.map((v) => inner + print(v, inner))
		: Object.entries(value)
				.filter(([, v]) => v !== undefined)
				.map(([k, v]) => `${inner}${JSON.stringify(k)}:${print(v, inner)}`);
	const [open, close] = Array.isArray(value) ? "[]" : "{}";
	return `${open}\n${lines.join(",\n")}\n${indent}${close}`;
};

const failure = (status: number | null, message: string) => ({
	error: { status, message },
});

const fetchEndpoint = async (endpoint: string): Promise<Json> => {
	if (/^[a-z]:[\\/]/i.test(endpoint))
		return failure(
			null,
			"The shell turned the leading / into a Windows path. Drop it: event/123",
		);
	const url = new URL(endpoint.replace(/^\/+/, ""), API);
	if (!url.href.startsWith(API))
		return failure(null, "Endpoint must stay within the SofaScore API");

	try {
		const response = await fetch(url, {
			signal: AbortSignal.timeout(TIMEOUT_MS),
			redirect: "error",
			headers: { Accept: "application/json", "User-Agent": "sofascore-skill" },
		});
		if (response.ok) return await response.json();
		if (response.status === 404)
			return failure(404, "No data here: not covered, not started or bad id");
		if (response.status === 403)
			return failure(403, "SofaScore refused the request. Do not retry");
		return failure(response.status, (await response.text()).slice(0, 300));
	} catch (error) {
		return failure(null, error instanceof Error ? error.message : `${error}`);
	}
};

const readArgs = () => {
	try {
		const { values, positionals } = parseArgs({
			allowPositionals: true,
			options: { limit: { type: "string" }, raw: { type: "boolean" } },
		});
		const limit = values.limit === undefined ? Infinity : Number(values.limit);
		if (positionals.length === 0) throw new Error("No endpoint given");
		if (!(limit > 0)) throw new Error("--limit needs a positive number");
		return { endpoints: positionals, limit, raw: values.raw };
	} catch (error) {
		console.error(`${(error as Error).message}\n\n${USAGE}`);
		process.exit(2);
	}
};

const { endpoints, limit, raw } = readArgs();

const results = await Promise.all(
	endpoints.map(async (endpoint) => {
		const data = await fetchEndpoint(endpoint);
		if (raw) return [endpoint, data] as const;
		// The API lists past events oldest first. Newest first suits --limit.
		if (/\/events\/last\//.test(endpoint))
			data.events?.sort((a: Json, b: Json) => b.startTimestamp - a.startTimestamp);
		// Player events keep ratings and goals in separate maps keyed by event id.
		const { statisticsMap, incidentsMap, playedForTeamMap, onBenchMap, ...rest } =
			data;
		if (statisticsMap)
			for (const event of rest.events)
				event.player = { ...statisticsMap[event.id], ...incidentsMap?.[event.id] };
		return [endpoint, compact(rest, "", limit)] as const;
	}),
);

const output = results.length === 1 ? results[0][1] : Object.fromEntries(results);
console.log(raw ? JSON.stringify(output) : print(output));

// A 404 in a batch is an answer, so only a batch without any data fails.
if (results.every(([, data]) => data.error)) process.exitCode = 1;
