export async function fetchUpstream(url: string, signal: AbortSignal) {
  const response = await fetch(url, { signal: AbortSignal.timeout(30000) });
  return response.text();
}
