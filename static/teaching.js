document.querySelector('[data-copy-prompt]')?.addEventListener('click', async () => {
  const prompt = document.querySelector('#ai-prompt');
  const status = document.querySelector('[data-copy-status]');
  try {
    await navigator.clipboard.writeText(prompt.value);
    status.textContent = 'Prompt copied. Paste it into your chosen AI tool.';
  } catch (_) {
    prompt.focus(); prompt.select();
    status.textContent = 'Select and copy the prompt above.';
  }
});
