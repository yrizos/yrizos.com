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
    const counter = slideViewer.querySelector("[data-slide-counter]");
    const slideCount = Number(slideViewer.dataset.slideCount);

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

    const status = slideViewer.querySelector("[data-slide-status]");

    // Announce only after the reader changes slides, never on page load
    glide.on("run", function () {
      const position = glide.index + 1 + " of " + slideCount;
      if (counter) {
        counter.textContent = position;
      }
      if (status) {
        status.textContent = "Slide " + position;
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

// Random leadership kata on the projects page.
// Katas come from a shuffled queue, so none repeats until all have been shown.
(function () {
  "use strict";

  function initRandomKata() {
    const root = document.querySelector(".random-kata");
    if (!root) return;

    const items = root.querySelectorAll(".random-kata-item");
    if (items.length < 2) return;

    const button = root.querySelector(".random-kata-refresh");
    const status = root.querySelector("[data-kata-status]");
    let queue = [];
    let current = -1;

    // Fisher-Yates shuffle, never starting a new round with the kata on screen
    function shuffled() {
      const order = Array.from({ length: items.length }, function (_, i) {
        return i;
      });
      for (let i = order.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [order[i], order[j]] = [order[j], order[i]];
      }
      if (order[0] === current) {
        [order[0], order[order.length - 1]] = [order[order.length - 1], order[0]];
      }
      return order;
    }

    function showNext() {
      if (queue.length === 0) queue = shuffled();
      current = queue.shift();
      items.forEach(function (item, index) {
        item.classList.toggle("is-current", index === current);
      });
    }

    showNext();

    if (button) {
      button.addEventListener("click", function () {
        showNext();
        const title = items[current].querySelector(".project-card-title");
        if (status && title) {
          status.textContent = "Showing " + title.textContent;
        }
      });
      root.classList.add("is-ready");
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initRandomKata);
  } else {
    initRandomKata();
  }
})();

// Mermaid diagrams, themed with the site's color tokens
(function () {
  "use strict";

  function initMermaid() {
    if (!document.querySelector(".mermaid") || !window.mermaid) return;

    const style = getComputedStyle(document.documentElement);
    const token = (name) => style.getPropertyValue("--" + name).trim();

    const paper = token("color-paper");
    const node = token("color-stone");
    const nodeBorder = token("color-stone-dark");
    const ink = token("color-ink");
    const line = token("color-muted");
    const accent = token("color-link");
    const noteBg = token("color-stone-deep");
    const noteBorder = token("color-stone-mid");

    // Every flowchart and sequence variable is set, so Mermaid derives few colors of its own.
    window.mermaid.initialize({
      startOnLoad: false,
      theme: "base",
      themeVariables: {
        fontFamily: token("font-text"),
        background: paper,
        mainBkg: node,
        primaryColor: node,
        primaryBorderColor: nodeBorder,
        primaryTextColor: ink,
        secondaryColor: paper,
        secondaryBorderColor: accent,
        secondaryTextColor: ink,
        tertiaryColor: paper,
        tertiaryBorderColor: nodeBorder,
        tertiaryTextColor: ink,
        textColor: ink,
        lineColor: line,
        noteBkgColor: noteBg,
        noteBorderColor: noteBorder,
        noteTextColor: ink,
        errorBkgColor: noteBg,
        errorTextColor: ink,
        nodeBorder: nodeBorder,
        nodeTextColor: ink,
        clusterBkg: paper,
        clusterBorder: accent,
        defaultLinkColor: line,
        titleColor: ink,
        edgeLabelBackground: paper,
        actorBkg: node,
        actorBorder: nodeBorder,
        actorTextColor: ink,
        actorLineColor: line,
        signalColor: line,
        signalTextColor: ink,
        labelBoxBkgColor: node,
        labelBoxBorderColor: nodeBorder,
        labelTextColor: ink,
        loopTextColor: ink,
        activationBkgColor: node,
        activationBorderColor: nodeBorder,
        sequenceNumberColor: paper,
      },
    });
    window.mermaid.run();
  }

  // The Mermaid script is deferred after this one, so wait for DOMContentLoaded
  // even when the document is already interactive.
  if (document.readyState === "complete") {
    initMermaid();
  } else {
    document.addEventListener("DOMContentLoaded", initMermaid);
  }
})();
