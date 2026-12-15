const $ = (selector) => document.querySelector(selector);
let state = { recordings: [], goal: '' }, filter = 'All';
let serviceConfig = {};
document.querySelector('main').inert = true;
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const time = (s) => `${Math.floor(s / 60).toString().padStart(2,'0')}:${Math.floor(s % 60).toString().padStart(2,'0')}`;
async function api(path, options = {}) {
  let response;
  try { response = await fetch(path, {...options,headers:{...options.headers,...await SignalCutCloud.authorization()}}); }
  catch { throw new Error('Connection failed. Keep the app server running and check your network connection, then retry.'); }
  let result;
  try { result = await response.json(); } catch { throw new Error('The local server returned an unreadable response.'); }
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Please check the input fields.');
  return result;
}
function toast(message) { $('#toast').textContent = message; $('#toast').hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => $('#toast').hidden = true, 5000); }
function tags(flags) { return `<div class="tags">${flags.map(f => `<span class="tag">${esc(f)}</span>`).join('')}</div>`; }
function empty(title, text) { return `<div class="empty"><h3>${esc(title)}</h3>${esc(text)}</div>`; }
async function refresh() {
  state = await api('/api/recordings'); $('#goal').value = state.goal;
  $('#nav-count').textContent = state.recordings.length;
  $('#stat-count').innerHTML = `${state.recordings.length} <small>recordings</small>`;
  $('#stat-runtime').innerHTML = `${(state.total_seconds / 3600).toFixed(1)} <small>hours</small>`;
  $('#stat-match').innerHTML = `${state.recordings.filter(r => r.highlights.length).length} <small>recordings</small>`;
  renderCards();
}
function renderCards() {
  const rows = state.recordings.filter(r => filter === 'All' || r.verdict === filter);
  rows.sort((a,b) => $('#sort').value === 'duration' ? a.duration - b.duration : b.score - a.score);
  $('#cards').innerHTML = rows.map(r => {
    const highlight = r.highlights[0];
    return `<article class="card"><div class="card-top"><span class="type">${esc(r.kind)} · ${Math.round(r.duration / 60)} MIN</span><span class="badge ${r.verdict.toLowerCase()}">${esc(r.verdict)}</span></div><h3>${esc(r.title)}</h3><div class="meta">${r.sample ? 'Fictional demo excerpts' : 'Your recording'}${r.private ? ' · Private' : ' · Shareable'}</div><p class="reason">${esc(r.reason)}</p><div class="quote-preview">${highlight ? `<b>${time(highlight.start)}</b>${esc(highlight.text.slice(0,135))}${highlight.text.length > 135 ? '…' : ''}` : r.segments.length ? 'Try a different focus to find relevant moments.' : 'No transcript available. Add captions to find the signal.'}</div><div class="card-bottom"><span class="warning-count">${r.warnings.length} review notes</span><button class="open-recording" data-open="${r.id}">Explore moments</button></div></article>`;
  }).join('') || empty(state.recordings.length ? 'No recordings in this view' : 'A fresh start for your watch later', state.recordings.length ? 'Choose another filter or change your focus.' : 'Add a transcript, or load the fictional demo to explore all seven hackathon scenarios.');
}
function moment(m, recordingId, extra = '') {
  return `<article class="moment" id="moment-${m.id}"><div class="moment-head"><span class="timestamp">${time(m.start)} — ${time(m.end)}</span>${extra}</div><p>${esc(m.text)}</p>${tags(m.flags)}<div style="margin-top:12px">${recordingId ? `<button class="text-button" data-open="${recordingId}" data-start="${m.start}">Open transcript moment</button>` : ''}${m.jump_url ? `<a href="${esc(m.jump_url)}" target="_blank" rel="noopener noreferrer">Open source at ${time(m.start)}</a>` : '<span class="muted"> No source link attached</span>'}</div></article>`;
}
function openDetail(id, start) {
  const r = state.recordings.find(x => x.id === id); if (!r) return;
  $('#detail').innerHTML = `<div class="dialog-title"><h2>${esc(r.title)}</h2><button class="icon-button" data-close="detail-dialog" aria-label="Close">×</button></div><p class="muted">${Math.round(r.duration/60)} minutes · ${esc(r.verdict)} · ${r.private ? 'Private recording' : 'Shareable recording'}</p><div class="notice">${esc(r.mode)}. Timestamp ranges reflect provided captions; sparse excerpts do not establish what happened in the gaps.</div><p>${esc(r.reason)}</p>${tags(r.warnings)}<div class="detail-actions">${!r.private ? `<button class="secondary" data-draft="${r.id}">Create team note</button>` : '<span class="muted">Team export blocked for private recordings.</span>'}<button class="danger" data-delete="${r.id}">Delete recording</button></div><div class="detail-transcript"><h3>Transcript evidence · ${r.segments.length} passages</h3>${r.segments.map(m => moment(m)).join('') || empty('No captions yet', 'No claims have been made about this recording. Re-import it with timestamped captions.')}</div>`;
  if (!$('#detail-dialog').open) $('#detail-dialog').showModal();
  if (r.segments.length) addTranscriptSearch(r.segments);
  const captions = document.createElement('details');
  captions.className='media-area';
  captions.innerHTML=`<summary>Add or replace captions</summary><p class="muted">Use SRT, VTT, or timestamped text. Existing media is retained.</p><input id="edit-caption-file" type="file" accept=".srt,.vtt,.txt" aria-label="Caption file"><textarea id="edit-captions" rows="4" placeholder="[00:00] Transcript text" aria-label="Updated transcript"></textarea><button class="secondary" data-captions="${r.id}">Save captions</button>`;
  $('#detail .detail-actions').after(captions);
  if (serviceConfig.storage) {
    const area = document.createElement('div');
    area.className = 'media-area';
    area.innerHTML = r.media ? '<video id="recording-player" controls preload="metadata" style="width:100%;max-height:300px"></video>' : `<label>Attach video or audio (up to 100 MB)<input type="file" id="media-file" accept=".mp4,.webm,.mp3,.wav,.m4a"></label><button class="secondary" data-upload="${r.id}">Upload to private storage</button><p class="muted">Media stays in your account. Uploading does not automatically transcribe it.</p>`;
    $('#detail .detail-actions').after(area);
    if(r.media) for(const m of r.segments){const play=document.createElement('button');play.className='text-button';play.dataset.seek=m.start;play.textContent='Play from '+time(m.start);$(`#detail #moment-${m.id} .moment-head`)?.append(play);}
    if (r.media) api(`/api/recordings/${r.id}/media`).then(data => {const player=$('#recording-player'); if(player){player.src=data.url; player.addEventListener('loadedmetadata',()=>{player.currentTime=Number(start||0);},{once:true});}}).catch(e=>toast(e.message));
  }
  if (start !== undefined) {
    const seg = r.segments.find(m => m.start === Number(start));
    if (seg) { const element = $(`#detail #moment-${seg.id}`); element?.classList.add('selected-moment'); element?.scrollIntoView({block:'center'}); }
  }
}
function addTranscriptSearch(segments) {
  const transcript = $('#detail .detail-transcript');
  const passages = Array.from(transcript.querySelectorAll('.moment'));
  const normalize = text => text.toLowerCase().replace(/\s+/g, ' ').trim();
  const captions = segments.map(segment => normalize(segment.text));
  const controls = document.createElement('div');
  controls.innerHTML = '<label>Find a phrase in this recording<input type="search" placeholder="Search caption text"></label><p class="muted" role="status"></p>';
  transcript.querySelector('h3').after(controls);
  const input = controls.querySelector('input');
  const status = controls.querySelector('[role="status"]');
  input.oninput = () => {
    const phrase = normalize(input.value);
    let count = 0;
    passages.forEach((passage, index) => {
      const matches = captions[index].includes(phrase);
      passage.hidden = !matches;
      if (matches) count++;
    });
    status.textContent = !phrase ? '' : count ? `${count} matching ${count === 1 ? 'passage' : 'passages'}` : 'No matching passages. Try a shorter phrase.';
  };
}
async function loadPlan() {
  const plan = await api(`/api/plan?minutes=${$('#budget').value}`);
  $('#plan-summary').textContent = `${time(plan.seconds)} selected within your ${$('#budget').value}-minute budget. Ranked by your focus; this is a clip plan, not an exported video. Truncated excerpts may need surrounding context.`;
  $('#plan-results').innerHTML = plan.clips.map(m => `<h3>${esc(m.title)}${m.private ? ' · Private' : ''}</h3>${moment(m,m.recording_id,`<span class="muted">${Math.round(m.clip_seconds)} sec${m.trimmed ? ' · trimmed clip' : ''}</span>`)}`).join('') || empty('No matching moments yet', 'Load recordings or change your focus to build a plan.');
}
async function switchView(view) {
  for (const name of ['library','search','plan']) $(`#${name}-view`).hidden = name !== view;
  document.querySelectorAll('[data-view]').forEach(b => b.classList.toggle('active', b.dataset.view === view));
  $('#location').textContent = {library:'Watch later',search:'Ask your backlog',plan:'Your watch plan'}[view];
  if (view === 'plan') await loadPlan();
}
document.addEventListener('click', async (event) => {
  const b = event.target.closest('button'); if (!b) return;
  try {
    if (b.dataset.close) $(`#${b.dataset.close}`).close();
    if (b.dataset.view) await switchView(b.dataset.view);
    if (b.dataset.filter) {filter = b.dataset.filter; document.querySelectorAll('[data-filter]').forEach(x => x.classList.toggle('selected',x === b)); renderCards();}
    if (b.dataset.open) openDetail(b.dataset.open,b.dataset.start);
    if (b.dataset.seek !== undefined) {const player=$('#recording-player');if(!player || !Number.isFinite(player.duration))throw new Error('Wait for the media to load.');if(Number(b.dataset.seek)>=player.duration)throw new Error('This timestamp is beyond the attached media. Check the recording duration and captions.');player.currentTime=Number(b.dataset.seek);await player.play();}
    if (b.dataset.captions) {
      const file=$('#edit-caption-file').files[0];
      if(file && file.size>2000000)throw new Error('Caption file exceeds 2 MB.');
      const transcript=file?await file.text():$('#edit-captions').value;
      b.disabled=true;try{await api(`/api/recordings/${b.dataset.captions}/transcript`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({transcript})});await refresh();openDetail(b.dataset.captions);toast('Captions updated.');}finally{b.disabled=false;}
    }
    if (b.dataset.upload) {
      const file = $('#media-file').files[0];
      if (!file) throw new Error('Choose a video or audio file first.');
      if (file.size > 100*1024*1024) throw new Error('Media must be at most 100 MB.');
      const extension='.'+file.name.split('.').pop().toLowerCase(); b.disabled=true;
      try {
        const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
        const base=`/api/recordings/${b.dataset.upload}`;
        const {form,key}=await api(`${base}/media-upload`,post({extension}));
        const data=new FormData(); for(const [name,value] of Object.entries(form.fields)) data.append(name,value); data.append('file',file);
        const result=await fetch(form.url,{method:'POST',body:data});
        if(!result.ok) throw new Error('Storage upload failed. Check bucket CORS and permissions.');
        await api(`${base}/media-complete`,post({extension,key}));
        await refresh(); openDetail(b.dataset.upload); toast('Media uploaded to your private bucket.');
      } finally {b.disabled=false;}
    }
    if (b.dataset.delete && confirm('Delete this recording and its transcript from this local backlog?')) { await api(`/api/recordings/${b.dataset.delete}`,{method:'DELETE'}); $('#detail-dialog').close(); await refresh(); toast('Recording deleted'); }
    if (b.dataset.draft) { const draft = await api(`/api/recordings/${b.dataset.draft}/draft`); $('#draft-text').value = draft.text; $('#draft-dialog').showModal(); }
  } catch (e) { toast(e.message); }
});
$('#sort').addEventListener('change',renderCards);
$('#budget').addEventListener('change',() => loadPlan().catch(e => toast(e.message)));
$('#add-open').onclick = () => $('#add-dialog').showModal();
$('#demo').onclick = async () => { try { await api('/api/demo',{method:'POST'}); await refresh(); toast('Fictional demo loaded. These are sample excerpts, not real recordings.'); } catch(e) {toast(e.message);} };
$('#goal-form').onsubmit = async (e) => { e.preventDefault(); try { await api('/api/goal',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({goal:$('#goal').value})}); await refresh(); if (!$('#plan-view').hidden) await loadPlan(); toast('Focus updated. Your backlog has been re-ranked.'); } catch(e) {toast(e.message);} };
$('#add-form').onsubmit = async (e) => {
  e.preventDefault(); const form = new FormData(e.target); $('#add-error').textContent = ''; $('#save-recording').disabled = true;
  try {
    const file = form.get('file');
    const duration = Math.round(Number(form.get('minutes'))*60);
    if (file.size) {
      form.set('duration',duration); form.set('private',form.has('private') ? 'true' : 'false');
      await api('/api/import',{method:'POST',body:form});
    } else if (form.get('url') && /^(https:\/\/)?(www\.|m\.)?(youtube\.com|youtu\.be)\//i.test(form.get('url')) && !String(form.get('transcript')).trim()) {
      const imported = await api('/api/youtube',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:form.get('title'),url:form.get('url'),private:form.has('private')})});
      $('#add-dialog').close(); e.target.reset(); await refresh(); toast(`Imported ${imported.caption_count} real caption lines (${imported.language}). Set your focus to find useful moments.`); return;
    } else await api('/api/recordings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:form.get('title'),duration,url:form.get('url'),private:form.has('private'),transcript:form.get('transcript')})});
    $('#add-dialog').close(); e.target.reset(); await refresh(); toast('Recording added to your local backlog.');
  } catch(e) { $('#add-error').textContent = e.message; } finally { $('#save-recording').disabled = false; }
};
$('#search-form').onsubmit = async (e) => {e.preventDefault(); try { const result = await api(`/api/search?q=${encodeURIComponent($('#query').value)}`); $('#search-results').innerHTML = result.matches.map(m => `<h3>${esc(m.title)}${m.private ? ' · Private' : ''}</h3>${moment(m,m.recording_id)}`).join('') || empty('No matching evidence', 'Try a topic or phrase used in the transcript, such as “free trials” or “activation”.'); } catch(e) {toast(e.message);} };
$('#copy-draft').onclick = async () => {try {await navigator.clipboard.writeText($('#draft-text').value); toast('Note copied. Review it before sharing.');} catch {toast('Clipboard unavailable. Select and copy the text manually.');}};
async function startWorkspace() {
  serviceConfig = await SignalCutCloud.init();
  const local = serviceConfig.database === 'sqlite';
  $('.local-note').innerHTML = local ? '● Local SQLite<p>Stored on this computer.</p>' : '● Neon Postgres<p>Your account’s cloud library.<br><span id="sync-status">Connecting live updates…</span></p>';
  const controls = document.createElement('div'); controls.className='account-controls';
  controls.innerHTML = '<button id="refresh-library" class="secondary">Refresh</button>' + (serviceConfig.auth_url ? '<button id="sign-out" class="secondary">Sign out</button>' : '');
  $('header').append(controls);
  $('#refresh-library').onclick = () => refresh().catch(e=>toast(e.message));
  if ($('#sign-out')) $('#sign-out').onclick = () => SignalCutCloud.signOut().catch(e=>toast(e.message));
  if (serviceConfig.auth_url) {
    const userSession = await SignalCutCloud.session();
    const resetToken = new URLSearchParams(location.search).get('token');
    if (resetToken && new URLSearchParams(location.search).has('reset')) { showAuth(resetToken); return; }
    if (!userSession?.user) {showAuth();return;}
  }
  await enterWorkspace();
}
async function enterWorkspace() {
  $('main').inert=false;
  await refresh();
  if (serviceConfig.auth_url) {
    SignalCutCloud.startLive(()=>refresh().catch(e=>toast(e.message)),message=>{if($('#sync-status')) $('#sync-status').textContent=message;}).catch(()=>{if($('#sync-status')) $('#sync-status').textContent='Live sync unavailable · use Refresh';});
    const panel=document.createElement('div'); panel.className='ai-panel';
    panel.innerHTML='<div class="section-bar"><h2>Ask the evidence assistant</h2><button id="ai-answer" class="primary">Answer with AI</button></div><p class="muted">Uses your question above and shareable transcript excerpts. Private recordings are excluded. Model usage counts against your Neon allowance.</p><select id="ai-model" aria-label="AI model"><option value="">Choose an enabled model</option></select><div id="ai-result" aria-live="polite"></div>';
    $('#search-view').append(panel);
    $('#ai-answer').disabled=true;
    SignalCutCloud.cloud('/models').then(data=>{ $('#ai-model').innerHTML=data.models.length ? data.models.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('') : '<option value="">No enabled models</option>'; $('#ai-answer').disabled=!data.models.length; if(!data.models.length)$('#ai-result').textContent='AI answers are unavailable: this Neon account has no enabled models. Transcript search and watch plans remain available without credits.'; }).catch(e=>{ $('#ai-result').textContent='AI answers unavailable. '+e.message; });
    $('#ai-answer').onclick=async()=>{
      const q=$('#query').value.trim(); if(!q){toast('Enter a question first.');return;}
      $('#ai-answer').disabled=true; $('#ai-result').textContent='Reading the matching evidence…';
      try{const data=await SignalCutCloud.cloud('/answer',{question:q,model:$('#ai-model').value});
        $('#ai-result').replaceChildren(); const answer=document.createElement('p'); answer.style.whiteSpace='pre-wrap';answer.textContent=data.answer;$('#ai-result').append(answer);
        const sources=document.createElement('div');sources.innerHTML=(data.sources||[]).map(s=>`<article class="moment"><strong>[${s.source_id}] ${esc(s.title)} · ${time(s.start)}</strong><p>${esc(s.text)}</p><button class="text-button" data-open="${esc(s.recording_id)}" data-start="${s.start}">Inspect source</button></article>`).join('');$('#ai-result').append(sources);
      }catch(e){$('#ai-result').textContent=e.message;}finally{$('#ai-answer').disabled=false;}
    };
  }
}
function showAuth(resetToken) {
  const dialog=document.createElement('dialog');dialog.id='auth-dialog';
  dialog.innerHTML=`<h2>${resetToken?'Reset your password':'Welcome to SignalCut'}</h2><p class="muted">Sign in to your private Neon library.</p><form id="auth-form"><label id="name-label" hidden>Name<input id="auth-name" autocomplete="name"></label><label id="email-label">Email<input id="auth-email" type="email" autocomplete="email" required></label><label>Password<input id="auth-password" type="password" minlength="8" autocomplete="current-password" required></label><p id="auth-error" class="error" role="alert"></p><button class="primary" id="auth-submit">${resetToken?'Save new password':'Sign in'}</button><button type="button" class="text-button" id="auth-toggle">Create account</button><button type="button" class="text-button" id="auth-reset">Forgot password?</button></form>`;
  document.body.append(dialog); dialog.addEventListener('cancel',e=>e.preventDefault());dialog.showModal();let signup=false;
  if(resetToken){$('#email-label').hidden=true;$('#auth-email').required=false;$('#auth-toggle').hidden=true;$('#auth-reset').hidden=true;}
  $('#auth-toggle').onclick=()=>{signup=!signup;$('#name-label').hidden=!signup;$('#auth-name').required=signup;$('#auth-submit').textContent=signup?'Create account':'Sign in';$('#auth-toggle').textContent=signup?'Already have an account?':'Create account';$('#auth-password').autocomplete=signup?'new-password':'current-password';};
  $('#auth-reset').onclick=async()=>{try{if(!$('#auth-email').value)throw new Error('Enter your email first.');await SignalCutCloud.resetPassword($('#auth-email').value);$('#auth-error').textContent='If this account exists, a reset email has been requested.';}catch(e){$('#auth-error').textContent=e.message;}};
  $('#auth-form').onsubmit=async e=>{e.preventDefault();$('#auth-submit').disabled=true;$('#auth-error').textContent='';try{
    if(resetToken){await SignalCutCloud.finishReset(resetToken,$('#auth-password').value);location.href='/';return;}
    if(signup) await SignalCutCloud.signUp($('#auth-email').value,$('#auth-password').value,$('#auth-name').value);
    else await SignalCutCloud.signIn($('#auth-email').value,$('#auth-password').value);
    const result=await SignalCutCloud.session();if(!result?.user)throw new Error('Check your email for verification, then sign in.');
    location.href='/';
  }catch(error){$('#auth-error').textContent=error.message;}finally{$('#auth-submit').disabled=false;}};
}
startWorkspace().catch(e=>{document.querySelector('main').inert=false;$('#cards').innerHTML=empty('Could not start your workspace',e.message);});
