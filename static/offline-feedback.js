(() => {
  const KEY = 'classroom-feedback-drafts-v1';
  const form = document.querySelector('#draft-form');
  const status = document.querySelector('#draft-status');
  const list = document.querySelector('#drafts');
  const send = document.querySelector('#send-drafts');
  let drafts = [];
  try { drafts = JSON.parse(localStorage.getItem(KEY) || '[]'); if (!Array.isArray(drafts)) drafts = []; }
  catch (_) { status.textContent = 'Browser storage is unavailable. Keep this page open until connected.'; }
  function save() { localStorage.setItem(KEY, JSON.stringify(drafts)); }
  function render() {
    list.replaceChildren();
    drafts.forEach(draft => {
      const row = document.createElement('p');
      const text = document.createElement('span');
      text.textContent = `${draft.code}: ${draft.message} `;
      const remove = document.createElement('button');
      remove.type = 'button'; remove.className = 'secondary'; remove.textContent = 'Delete draft';
      remove.addEventListener('click', () => {
        const previous = drafts; drafts = drafts.filter(d => d.request_id !== draft.request_id);
        try { save(); render(); } catch (_) { drafts = previous; status.textContent = 'Could not update browser storage.'; }
      });
      row.append(text, remove); list.append(row);
    });
    if (!drafts.length) list.textContent = 'No saved drafts.';
    send.disabled = !drafts.length;
  }
  form.code.value = new URLSearchParams(location.search).get('code') || '';
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (drafts.length >= 30) { status.textContent = 'Send or delete drafts before saving more (limit 30).'; return; }
    const draft = Object.fromEntries(new FormData(form));
    draft.code = draft.code.trim().toUpperCase(); draft.request_id = crypto.randomUUID();
    drafts.push(draft);
    try { save(); form.message.value = ''; render(); status.textContent = 'Draft saved on this browser. It has not been sent.'; }
    catch (_) { drafts.pop(); status.textContent = 'Could not save draft. Copy your message before leaving.'; }
  });
  send.addEventListener('click', async () => {
    send.disabled = true;
    form.querySelector('button').disabled = true;
    list.querySelectorAll('button').forEach(button => { button.disabled = true; });
    let sent = 0;
    try {
      for (const draft of [...drafts]) {
        const base = '/join/' + encodeURIComponent(draft.code);
        const tokenResponse = await fetch(base + '/feedback-token', { cache: 'no-store' });
        if (!tokenResponse.ok) throw new Error('Class unavailable');
        const token = await tokenResponse.json();
        const response = await fetch(base + '/feedback-sync', { method: 'POST',
          body: new URLSearchParams({ ...draft, csrf: token.csrf }) });
        if (!response.ok || !(await response.json()).saved) throw new Error('Not saved');
        drafts = drafts.filter(d => d.request_id !== draft.request_id); save(); sent++;
      }
      status.textContent = `${sent} draft(s) sent to your lecturer.`;
    } catch (_) { status.textContent = `${sent} draft(s) sent. Remaining drafts kept; reconnect and retry. Check the class code if it still fails.`; }
    finally { render(); form.querySelector('button').disabled = false; }
  });
  render();
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/service-worker.js').then(() => navigator.serviceWorker.ready)
      .then(() => { document.querySelector('#offline-ready').textContent = 'Offline composer ready. Bookmark this page for later.'; })
      .catch(() => { document.querySelector('#offline-ready').textContent = 'Offline page setup failed. Use HTTPS and load this page once while connected.'; });
  } else { document.querySelector('#offline-ready').textContent = 'This browser needs HTTPS and service worker support for offline reloads.'; }
})();
