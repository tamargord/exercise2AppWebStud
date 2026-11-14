// Poll only the result region; never reload a student's answer form.
(() => {
  const results = document.querySelector('[data-live-results]');
  const waiting = document.querySelector('[data-quiz-waiting]');
  const status = document.querySelector('[data-update-status]');
  const submitted = document.querySelector('[data-answer-status]');
  let version = waiting ? JSON.stringify(JSON.parse(waiting.dataset.quizVersion)) : null;
  let busy = false;
  async function update() {
    if (busy || document.hidden) return;
    busy = true;
    try {
      if (results && results.dataset.open === '1') {
        const response = await fetch(results.dataset.liveResults, { cache: 'no-store' });
        if (!response.ok || response.redirected) throw new Error('Unavailable');
        if (response.headers.get('X-Quiz-Open') === '0') {
          window.location.reload();
          return;
        }
        results.innerHTML = await response.text();
        status.textContent = 'Results updated. Checking every 5 seconds.';
      }
      if (waiting) {
        const response = await fetch(waiting.dataset.quizWaiting, { cache: 'no-store' });
        if (!response.ok) throw new Error('Unavailable');
        const next = JSON.stringify((await response.json()).version);
        if (version !== null && next !== version) window.location.reload();
        version = next;
        status.textContent = 'Connected. Checking for quizzes every 5 seconds.';
      }
      if (submitted) {
        const response = await fetch(submitted.dataset.answerStatus, { cache: 'no-store' });
        if (!response.ok) throw new Error('Unavailable');
        const current = (await response.json()).version.find(q => q[0] === Number(submitted.dataset.answerQuiz));
        if (current && current[1] === 0) window.location.reload();
      }
    } catch (_) {
      if (status) status.textContent = 'Connection interrupted. Retrying automatically.';
    } finally {
      busy = false;
    }
  }
  update();
  setInterval(update, 5000);
})();
