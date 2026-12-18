(() => {
  const slider = document.querySelector("[data-hero-slider]");
  if (!slider) {
    return;
  }

  const slides = Array.from(slider.querySelectorAll("[data-hero-slide]"));
  const dots = Array.from(slider.querySelectorAll("[data-hero-dot]"));
  if (slides.length < 2 || dots.length !== slides.length) {
    return;
  }

  const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
  let activeIndex = Math.max(
    0,
    slides.findIndex((slide) => slide.classList.contains("is-active")),
  );
  let timer = null;
  let isHovered = false;
  let hasFocus = false;

  function showSlide(index) {
    activeIndex = (index + slides.length) % slides.length;
    slides.forEach((slide, slideIndex) => {
      const isActive = slideIndex === activeIndex;
      slide.classList.toggle("is-active", isActive);
      slide.setAttribute("aria-hidden", String(!isActive));
      slide.inert = !isActive;
    });
    dots.forEach((dot, dotIndex) => {
      if (dotIndex === activeIndex) {
        dot.setAttribute("aria-current", "true");
      } else {
        dot.removeAttribute("aria-current");
      }
    });
  }

  function syncAutoplay() {
    if (timer !== null) {
      window.clearInterval(timer);
      timer = null;
    }

    if (
      motionPreference.matches ||
      isHovered ||
      hasFocus ||
      document.visibilityState === "hidden"
    ) {
      return;
    }

    timer = window.setInterval(() => showSlide(activeIndex + 1), 7000);
  }

  dots.forEach((dot, index) => {
    dot.addEventListener("click", () => {
      showSlide(index);
      syncAutoplay();
    });
  });

  slider.addEventListener("pointerenter", () => {
    isHovered = true;
    syncAutoplay();
  });
  slider.addEventListener("pointerleave", () => {
    isHovered = false;
    syncAutoplay();
  });
  slider.addEventListener("focusin", () => {
    hasFocus = true;
    syncAutoplay();
  });
  slider.addEventListener("focusout", (event) => {
    if (!slider.contains(event.relatedTarget)) {
      hasFocus = false;
      syncAutoplay();
    }
  });
  document.addEventListener("visibilitychange", syncAutoplay);
  motionPreference.addEventListener?.("change", syncAutoplay);

  showSlide(activeIndex);
  syncAutoplay();
})();
