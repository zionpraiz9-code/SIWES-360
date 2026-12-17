(function () {
  function captureLocation(button, fields, feedback, submitButton) {
    if (!navigator.geolocation) {
      feedback.textContent = "Location services are not available in this browser.";
      return;
    }

    button.disabled = true;
    feedback.textContent = "Requesting your current location...";
    navigator.geolocation.getCurrentPosition(
      function (position) {
        fields.latitude.value = position.coords.latitude.toFixed(7);
        fields.longitude.value = position.coords.longitude.toFixed(7);
        feedback.textContent =
          "Location captured: " +
          fields.latitude.value +
          ", " +
          fields.longitude.value;
        if (submitButton) {
          submitButton.disabled = false;
        }
        button.disabled = false;
      },
      function (error) {
        const messages = {
          1: "Location permission was denied. Allow location access and try again.",
          2: "Your location could not be determined. Try again where GPS is available.",
          3: "Location request timed out. Please try again.",
        };
        feedback.textContent =
          messages[error.code] || "Unable to capture your location.";
        button.disabled = false;
      },
      { enableHighAccuracy: true, maximumAge: 0, timeout: 15000 },
    );
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-check-in-location]").forEach(function (button) {
      const form = button.closest("form");
      const feedback = form.querySelector("[data-location-feedback]");
      button.addEventListener("click", function () {
        captureLocation(
          button,
          {
            latitude: form.querySelector('[name="latitude"]'),
            longitude: form.querySelector('[name="longitude"]'),
          },
          feedback,
          form.querySelector("[data-check-in-submit]"),
        );
      });
    });

    document.querySelectorAll("[data-geofence-form]").forEach(function (form) {
      const button = form.querySelector("[data-geofence-capture]");
      if (!button) {
        return;
      }
      const feedback = form.querySelector("[data-geofence-feedback]");
      button.addEventListener("click", function () {
        captureLocation(
          button,
          {
            latitude: form.querySelector('[name="site_lat"]'),
            longitude: form.querySelector('[name="site_lng"]'),
          },
          feedback,
        );
      });
    });
  });
})();
