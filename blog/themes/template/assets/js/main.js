// Reading progress bar
(function () {
  "use strict";

  function initReadingProgress() {
    const progressBar = document.getElementById("reading-progress");
    if (!progressBar) return;

    // Only show on posts, pages, and talks
    const isPost = document.querySelector(".post");
    const isPage = document.querySelector(".page");
    const isTalk = document.querySelector(".talk");
    if (!isPost && !isPage && !isTalk) {
      progressBar.hidden = true;
      return;
    }

    let ticking = false;

    function updateProgress() {
      const windowHeight = window.innerHeight;
      const documentHeight = document.documentElement.scrollHeight;
      const scrollTop =
        window.pageYOffset || document.documentElement.scrollTop;
      const scrollableHeight = documentHeight - windowHeight;
      const progress =
        scrollableHeight > 0 ? (scrollTop / scrollableHeight) * 100 : 0;

      progressBar.style.width = Math.min(progress, 100) + "%";
      ticking = false;
    }

    function requestTick() {
      if (!ticking) {
        window.requestAnimationFrame(updateProgress);
        ticking = true;
      }
    }

    // Update on scroll
    window.addEventListener("scroll", requestTick, { passive: true });

    // Update on resize
    window.addEventListener("resize", requestTick, { passive: true });

    // Initial update
    updateProgress();
  }

  // Initialize on DOM ready
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initReadingProgress);
  } else {
    initReadingProgress();
  }
})();

// Progressive loading for post cover and book cover images
(function () {
  "use strict";

  function initProgressiveImages() {
    // Handle post cover images
    const postCoverImg = document.querySelector(".post-cover-img");
    if (postCoverImg) {
      handleImageLoad(postCoverImg);
    }

    // Handle book cover images
    const bookCoverImages = document.querySelectorAll(".book-cover-img");
    bookCoverImages.forEach(function (img) {
      handleImageLoad(img);
    });
  }

  function handleImageLoad(img) {
    function markLoaded() {
      img.classList.add("loaded");
    }

    // If image is already loaded (cached), show it immediately without transition
    if (img.complete && img.naturalHeight !== 0) {
      img.style.transition = "none";
      markLoaded();
    } else {
      img.addEventListener("load", markLoaded);
    }
  }

  // Initialize on DOM ready
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initProgressiveImages);
  } else {
    initProgressiveImages();
  }
})();

// Slide viewer with Glide.js
(function () {
  "use strict";

  function initSlideViewer(slideViewer) {
    const glideElement = slideViewer.querySelector(".glide");
    if (!glideElement) return;

    // Initialize Glide
    const glide = new Glide(glideElement, {
      type: "carousel",
      startAt: 0,
      perView: 1,
      gap: 0,
      keyboard: false,
      animationDuration: 0,
      animationTimingFunc: "ease-in-out",
      swipeThreshold: 80,
      dragThreshold: 120,
    });

    // Mount Glide
    glide.mount();

    // Wire up controls outside .glide
    const leftArrow = slideViewer.querySelector(".slide-viewer-arrow--left");
    const rightArrow = slideViewer.querySelector(".slide-viewer-arrow--right");
    const bullets = slideViewer.querySelectorAll(".slide-viewer-bullet");

    function setActiveBullet(activeIndex) {
      bullets.forEach(function (bullet, index) {
        const isActive = index === activeIndex;
        bullet.classList.toggle("slide-viewer-bullet--active", isActive);
        if (isActive) {
          bullet.setAttribute("aria-current", "true");
        } else {
          bullet.removeAttribute("aria-current");
        }
      });
    }

    setActiveBullet(0);

    if (leftArrow) {
      leftArrow.addEventListener("click", function () {
        glide.go("<");
      });
    }

    if (rightArrow) {
      rightArrow.addEventListener("click", function () {
        glide.go(">");
      });
    }

    // Update active bullet on slide change
    const status = slideViewer.querySelector("[data-slide-status]");

    glide.on(["mount.after", "run"], function () {
      setActiveBullet(glide.index);
    });

    // Announce only after the reader changes slides, never on page load
    glide.on("run", function () {
      if (status) {
        status.textContent =
          "Slide " + (glide.index + 1) + " of " + bullets.length;
      }
    });

    // Arrow keys work only while focus is inside the viewer
    slideViewer.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") {
        glide.go("<");
      } else if (event.key === "ArrowRight") {
        glide.go(">");
      }
    });

    bullets.forEach(function (bullet, index) {
      bullet.addEventListener("click", function () {
        setActiveBullet(index);
        glide.go("=" + index);
      });
    });
  }

  // Initialize on DOM ready, wait for Glide to be available
  function tryInit() {
    const slideViewer = document.querySelector(".slide-viewer");
    if (!slideViewer) return;

    if (typeof Glide !== "undefined") {
      initSlideViewer(slideViewer);
    } else {
      // Retry if Glide hasn't loaded yet
      setTimeout(tryInit, 50);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", tryInit);
  } else {
    tryInit();
  }
})();
