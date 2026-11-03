document.querySelectorAll('[data-geolocation]').forEach((button) => {
  button.addEventListener('click', () => {
    const status = document.getElementById('location-status');
    if (!window.isSecureContext || !navigator.geolocation) {
      status.textContent = 'Location needs the HTTPS website and a supported browser. You can still check in without it.';
      return;
    }
    button.disabled = true;
    status.textContent = 'Waiting for location permission and a position...';
    navigator.geolocation.getCurrentPosition((position) => {
      document.getElementById('latitude').value = position.coords.latitude;
      document.getElementById('longitude').value = position.coords.longitude;
      document.getElementById('accuracy').value = position.coords.accuracy;
      status.textContent = `Location ready. Reported accuracy: ${Math.round(position.coords.accuracy)} metres. Submit the form to save it.`;
      button.disabled = false;
    }, (error) => {
      ['latitude', 'longitude', 'accuracy'].forEach((id) => {
        document.getElementById(id).value = '';
      });
      status.textContent = error.code === 1
        ? 'Permission denied. No location will be shared. You can still check in.'
        : 'Could not obtain your location. Try again or check in without location.';
      button.disabled = false;
    }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
  });
});
