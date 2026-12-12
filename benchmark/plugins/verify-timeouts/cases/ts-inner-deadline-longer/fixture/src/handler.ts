import { fetchUpstream } from "./upstream";

export async function handler(request: Request) {
  const signal = AbortSignal.timeout(5000);
  return new Response(await fetchUpstream(request.url, signal));
}
