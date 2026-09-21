#!/usr/bin/env bun

const API = new URL("https://www.sofascore.com/api/v1/");
const endpoints = Bun.argv.slice(2);

type FetchError = {
	error: { status: number | null; message: string };
};

const fail = (status: number | null, message: string): FetchError => ({
	error: { status, message },
});

const fetchEndpoint = async (endpoint: string): Promise<unknown> => {
	if (!endpoint.startsWith("/"))
		return fail(null, "Endpoint must start with /");

	try {
		const url = new URL(endpoint.slice(1), API);
		if (url.origin !== API.origin || !url.pathname.startsWith(API.pathname))
			return fail(null, "Endpoint must stay within the SofaScore API");
		url.searchParams.set("_ts", Date.now().toString());

		const response = await fetch(url, {
			signal: AbortSignal.timeout(15_000),
			redirect: "error",
			headers: {
				Accept: "application/json",
				"Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
				"User-Agent": "ChatGPT-User/1.0; +https://openai.com/bot",
			},
		});
		const body = await response.text();

		if (!response.ok) return fail(response.status, body.slice(0, 300));

		try {
			return JSON.parse(body);
		} catch {
			return fail(response.status, "Response is not valid JSON");
		}
	} catch (error) {
		return fail(null, error instanceof Error ? error.message : String(error));
	}
};

if (!Bun.semver.satisfies(Bun.version, ">=1.4.0")) {
	await Bun.write(Bun.stderr, `Bun 1.4+ required; found ${Bun.version}\n`);
	process.exit(1);
}

if (endpoints.length === 0) {
	await Bun.write(Bun.stderr, "Usage: bun fetch.ts /event/16707706 [...]\n");
	process.exit(1);
}

const entries = await Promise.all(
	endpoints.map(
		async (endpoint) => [endpoint, await fetchEndpoint(endpoint)] as const,
	),
);
const output =
	entries.length === 1 ? entries[0][1] : Object.fromEntries(entries);

await Bun.write(Bun.stdout, `${JSON.stringify(output, null, 2)}\n`);
if (
	entries.some(
		([, value]) =>
			typeof value === "object" && value !== null && "error" in value,
	)
) {
	process.exitCode = 1;
}
