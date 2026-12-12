export async function localGet(path: string) {
  const base = process.env.SIGNALCUT_API_URL || 'http://127.0.0.1:8000';
  const parsed = new URL(base);
  if (!['127.0.0.1', 'localhost'].includes(parsed.hostname) || parsed.protocol !== 'http:') {
    throw new Error('SIGNALCUT_API_URL must be an http:// loopback URL.');
  }
  const token = process.env.SIGNALCUT_AGENT_BEARER_TOKEN;
  const response = await fetch(new URL(path, base), { headers: token ? { Authorization: `Bearer ${token}` } : {}, signal: AbortSignal.timeout(10000), redirect: 'error' });
  if (response.status === 401) throw new Error('Neon mode requires a current user JWT in SIGNALCUT_AGENT_BEARER_TOKEN. Offline mode uses SIGNALCUT_API_URL=http://127.0.0.1:8001.');
  if (!response.ok) throw new Error(`SignalCut API returned ${response.status}. Start the local server and retry.`);
  return response.json();
}
