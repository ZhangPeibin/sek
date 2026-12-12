export function handle(requestId: string, err: Error, headers: Record<string, string>) {
  console.error("request failed", err, headers);
}
