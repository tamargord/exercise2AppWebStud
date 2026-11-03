document.querySelectorAll('[data-geolocation]').forEach((button) => {
  const form = button.closest('form');
  const status = form.querySelector('[role="status"]');
  const field = (name) => form.elements.namedItem(name);
  const submit = form.querySelector('button:not([type]), button[type="submit"]');
  const required = Boolean(field('location_state'));
  const ready = () => ['latitude', 'longitude', 'accuracy'].every(name => field(name).value !== '');
  if (submit && required) submit.disabled = !ready();
  const state = (value) => { if (field('location_state')) field('location_state').value = value; };
  let pending = false;
  const clear = () => ['latitude', 'longitude', 'accuracy'].forEach((name) => { field(name).value = ''; });
  if (field('latitude').value && field('longitude').value && field('accuracy').value) {
    status.textContent = 'Location ready. Submit the form to save it.';
  }
  form.addEventListener('submit', (event) => {
    if (pending || (required && !ready())) {
      event.preventDefault();
      status.textContent = pending ? 'Still finding your location. Please wait.' : 'Location is required. Allow location access and try sharing again.';
    }
  });
  button.addEventListener('click', () => {
    clear();
    state('requested');
    if (!window.isSecureContext || !navigator.geolocation) {
      state('failed');
      if (submit && required) submit.disabled = true;
      status.textContent = 'Open the HTTPS public link in Safari or Chrome to share location. Location sharing is required to register attendance.';
      return;
    }
    pending = true;
    button.disabled = true;
    if (submit) submit.disabled = true;
    status.textContent = 'Waiting for permission and a position. Attendance cannot be submitted yet...';
    navigator.geolocation.getCurrentPosition((position) => {
      field('latitude').value = position.coords.latitude;
      field('longitude').value = position.coords.longitude;
      field('accuracy').value = position.coords.accuracy;
      state('ready');
      status.textContent = `Location ready. Reported accuracy: ${Math.round(position.coords.accuracy)} metres. Submit the form to save it.`;
      pending = false;
      button.disabled = false;
      if (submit) submit.disabled = false;
    }, (error) => {
      clear();
      state('failed');
      status.textContent = error.code === 1
        ? 'Permission denied. Enable location for this website, then try again. Attendance cannot be registered without location.'
        : 'Could not obtain a position. Turn on phone location services and try again. Attendance cannot be registered without location.';
      pending = false;
      button.disabled = false;
      if (submit) submit.disabled = required;
    }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  });
});
