import { createAuthClient } from '@neon/auth';
import { createRealtimeClient } from '@neon/realtime/client';

let auth, config, realtime, subscription, renewal, loadedUser;
export async function init() {
  const response = await fetch('/api/config');
  if (!response.ok) throw new Error('Could not load app configuration.');
  config = await response.json();
  if (config.auth_url) auth = createAuthClient(config.auth_url);
  return config;
}
export async function session() {
  if (!auth) return {user:{id:'local',name:'Local workspace'}};
  const result = await auth.getSession();
  if (result.error) throw new Error(result.error.message || 'Could not verify session.');
  loadedUser = result.data?.user?.id;
  return result.data;
}
export async function authorization() {
  if (!auth) return {};
  const current = await auth.getSession();
  if (!current.data?.user || (loadedUser && loadedUser !== current.data.user.id)) {
    stopLive();
    throw new Error('Your session changed. Reload and sign in again.');
  }
  // @neon/auth 0.8.2 caches /token and /get-session together. Its session
  // token is replaced with the set-auth-jwt header by the managed wrapper.
  let token = current.data?.session?.token;
  if (typeof token !== 'string' || token.split('.').length !== 3) {
    const {data,error} = await auth.token();
    if (error) throw new Error('Sign in again to continue.');
    token = data?.token;
  }
  if (typeof token !== 'string' || token.split('.').length !== 3) throw new Error('Sign in again to continue.');
  return {Authorization:`Bearer ${token}`};
}
export async function signIn(email,password) { return checked(await auth.signIn.email({email,password})); }
export async function signUp(email,password,name) { return checked(await auth.signUp.email({email,password,name})); }
function checked(result) { if (result.error) throw new Error(result.error.message || 'Authentication failed.'); return result.data; }
export async function signOut() { stopLive(); checked(await auth.signOut()); location.reload(); }
export async function resetPassword(email) { return checked(await auth.requestPasswordReset({email,redirectTo:location.origin + '/?reset=1'})); }
export async function finishReset(token,newPassword) { return checked(await auth.resetPassword({token,newPassword})); }
export async function cloud(path,body) {
  if (!config.function_url) throw new Error('The Neon Function is not configured.');
  const response = await fetch(config.function_url + path,{method:body === undefined ? 'GET':'POST',
    headers:{...await authorization(),'Content-Type':'application/json'},body:body === undefined ? undefined:JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Neon service request failed.');
  return data;
}
export function stopLive() { clearTimeout(renewal); subscription?.unsubscribe(); realtime?.close(); }
export async function startLive(onChange,onStatus) {
  if (!config.realtime_url || !auth) return;
  stopLive();
  realtime = createRealtimeClient({url:config.realtime_url});
  let signature = '';
  const sealed = await cloud('/live',{});
  subscription = realtime.subscribe(sealed);
  subscription.onChange(snapshot => {
    onStatus(snapshot.status === 'live' ? 'Live sync connected' : `Live sync: ${snapshot.status}`);
    if (snapshot.status !== 'live' || !snapshot.data) return;
    const next = JSON.stringify(snapshot.data);
    if (signature && signature !== next) onChange();
    signature = next;
  });
  subscription.onStateChange(state => { if (state.status === 'error') {stopLive(); onStatus('Live sync unavailable · use Refresh');} });
  const schedule = sealed => { renewal = setTimeout(async () => {
    try { const fresh = await cloud('/live',{}); subscription.renew(fresh); schedule(fresh); }
    catch {stopLive(); onStatus('Live sync stopped · reload to reconnect');}
  },Math.max(1000,sealed.expiresAt - Date.now() - 10000)); };
  schedule(sealed);
  addEventListener('beforeunload',stopLive,{once:true});
}
