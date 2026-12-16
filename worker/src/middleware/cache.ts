export async function withEdgeCache(
  cacheKeyUrl: string,
  ttlSeconds: number,
  producer: () => Promise<Response>
): Promise<Response> {
  const cacheStorage = typeof caches !== "undefined" ? (caches as unknown as { default?: Cache }).default : undefined;

  if (!cacheStorage) {
    const fresh = await producer();
    const headers = new Headers(fresh.headers);
    headers.set("Cache-Control", `public, max-age=${ttlSeconds}`);
    headers.set("CF-Cache-Status", "BYPASS");
    return new Response(fresh.body, {
      status: fresh.status,
      statusText: fresh.statusText,
      headers
    });
  }

  const cacheKey = new Request(cacheKeyUrl, { method: "GET" });
  const cached = await cacheStorage.match(cacheKey);
  if (cached) {
    const headers = new Headers(cached.headers);
    headers.set("CF-Cache-Status", "HIT");
    return new Response(cached.body, {
      status: cached.status,
      statusText: cached.statusText,
      headers
    });
  }

  const fresh = await producer();
  const headers = new Headers(fresh.headers);
  headers.set("Cache-Control", `public, max-age=${ttlSeconds}`);
  headers.set("CF-Cache-Status", "MISS");

  const response = new Response(fresh.body, {
    status: fresh.status,
    statusText: fresh.statusText,
    headers
  });

  if (response.ok) {
    await cacheStorage.put(cacheKey, response.clone());
  }

  return response;
}
