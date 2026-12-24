(function () {
  "use strict";

  function shouldPrefetch(link) {
    if (!link || !link.href) return false;
    if (link.target && link.target !== "_self") return false;
    if (link.hasAttribute("download")) return false;
    const url = new URL(link.href, location.href);
    if (url.origin !== location.origin) return false;
    if (url.pathname.startsWith("/logout")) return false;
    if (url.pathname.startsWith("/transcribe")) return false;
    if (url.pathname.startsWith("/translate-ajax")) return false;
    if (url.pathname.startsWith("/recording/")) return false;
    if (url.pathname.startsWith("/admin/recording/")) return false;
    return true;
  }

  const prefetched = new Set();

  function prefetchLink(link) {
    if (!shouldPrefetch(link)) return;
    const href = link.href;
    if (prefetched.has(href)) return;
    prefetched.add(href);
    const hint = document.createElement("link");
    hint.rel = "prefetch";
    hint.href = href;
    hint.as = "document";
    document.head.appendChild(hint);
    try {
      fetch(href, { credentials: "same-origin", priority: "low" }).catch(() => {});
    } catch (_) {}
  }

  document.addEventListener("mouseover", (e) => {
    const link = e.target.closest && e.target.closest("a[href]");
    if (link) prefetchLink(link);
  }, { passive: true });

  document.addEventListener("touchstart", (e) => {
    const link = e.target.closest && e.target.closest("a[href]");
    if (link) prefetchLink(link);
  }, { passive: true });

  document.addEventListener("focusin", (e) => {
    const link = e.target.closest && e.target.closest("a[href]");
    if (link) prefetchLink(link);
  });

  document.documentElement.style.opacity = "0";
  document.documentElement.style.transition = "opacity 0.12s ease-in";

  const reveal = () => {
    requestAnimationFrame(() => {
      document.documentElement.style.opacity = "1";
    });
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", reveal);
  } else {
    reveal();
  }

  document.addEventListener("click", (e) => {
    const link = e.target.closest && e.target.closest("a[href]");
    if (!link) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
    if (!shouldPrefetch(link)) return;
    const href = link.href;
    e.preventDefault();
    document.documentElement.style.opacity = "0";
    setTimeout(() => { location.href = href; }, 90);
  });
})();