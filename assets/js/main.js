/**
 * OpenData Toolkit — Interactive Website Behavior (MIT Licensed)
 */
(function () {
  "use strict";

  document.documentElement.classList.add("js-enabled");

  /**
   * Bind GitHub links when OPENDATA_CONFIG.repoUrl is configured.
   * When unconfigured (empty), links stay pointed at local repository files/sections
   * so there are no broken or fabricated external URLs.
   */
  function applySiteConfig() {
    var config = window.OPENDATA_CONFIG || {};
    var repoUrl = typeof config.repoUrl === "string" ? config.repoUrl.trim().replace(/\/+$/, "") : "";

    if (repoUrl) {
      var map = {
        repoUrl: repoUrl,
        issuesUrl: repoUrl + "/issues",
        newIssueUrl: repoUrl + "/issues/new/choose",
        discussionsUrl: repoUrl + "/discussions",
        licenseUrl: repoUrl + "/blob/main/LICENSE",
        contributingUrl: repoUrl + "/blob/main/CONTRIBUTING.md"
      };

      document.querySelectorAll("[data-repo-link]").forEach(function (el) {
        var key = el.getAttribute("data-repo-link");
        if (key && map[key]) {
          el.setAttribute("href", map[key]);
          el.setAttribute("target", "_blank");
          el.setAttribute("rel", "noopener noreferrer");
        }
      });

      var cloneEl = document.getElementById("cmd-git-install");
      if (cloneEl) {
        cloneEl.textContent =
          "git clone " + repoUrl + ".git\ncd opendata-toolkit\npip install -e \".[dev]\"";
      }

      var statusEl = document.getElementById("repo-status-note");
      if (statusEl) {
        statusEl.textContent = "Connected to " + repoUrl;
      }
    }

    var email = typeof config.contactEmail === "string" ? config.contactEmail.trim() : "";
    var emailRow = document.getElementById("optional-email-card");
    if (email && emailRow) {
      emailRow.hidden = false;
      var emailLink = emailRow.querySelector("[data-contact-email]");
      if (emailLink) {
        emailLink.setAttribute("href", "mailto:" + email);
        emailLink.textContent = email;
      }
    }
  }

  /**
   * Responsive mobile navigation drawer.
   */
  function initMobileMenu() {
    var toggle = document.getElementById("menu-toggle");
    var nav = document.getElementById("site-nav");
    if (!toggle || !nav) return;

    function closeMenu() {
      nav.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    }

    toggle.addEventListener("click", function () {
      var isOpen = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", String(isOpen));
    });

    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && nav.classList.contains("is-open")) {
        closeMenu();
        toggle.focus();
      }
    });

    document.addEventListener("click", function (event) {
      if (
        nav.classList.contains("is-open") &&
        !nav.contains(event.target) &&
        !toggle.contains(event.target)
      ) {
        closeMenu();
      }
    });
  }

  /**
   * Accessible tabbed documentation panels with hash deep-linking.
   */
  function initDocTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll("[data-doc-tab]"));
    var panels = Array.prototype.slice.call(document.querySelectorAll("[data-doc-panel]"));
    if (!tabs.length || !panels.length) return;

    function activateTab(tabName, updateHash) {
      tabs.forEach(function (tab) {
        var isTarget = tab.getAttribute("data-doc-tab") === tabName;
        tab.classList.toggle("is-active", isTarget);
        tab.setAttribute("aria-selected", String(isTarget));
      });

      panels.forEach(function (panel) {
        var isTarget = panel.getAttribute("data-doc-panel") === tabName;
        panel.classList.toggle("is-active", isTarget);
        panel.hidden = !isTarget;
      });

      if (updateHash && window.history && window.history.replaceState) {
        window.history.replaceState(null, "", "#docs-" + tabName);
      }
    }

    tabs.forEach(function (tab, index) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-doc-tab"), true);
      });

      tab.addEventListener("keydown", function (event) {
        var nextIndex = null;
        if (event.key === "ArrowDown" || event.key === "ArrowRight") {
          nextIndex = (index + 1) % tabs.length;
        } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
          nextIndex = (index - 1 + tabs.length) % tabs.length;
        }

        if (nextIndex !== null) {
          event.preventDefault();
          var targetTab = tabs[nextIndex];
          activateTab(targetTab.getAttribute("data-doc-tab"), true);
          targetTab.focus();
        }
      });
    });

    var hash = window.location.hash;
    if (hash && hash.indexOf("#docs-") === 0) {
      var requested = hash.replace("#docs-", "");
      var exists = tabs.some(function (t) {
        return t.getAttribute("data-doc-tab") === requested;
      });
      if (exists) {
        activateTab(requested, false);
        var docsSection = document.getElementById("documentation");
        if (docsSection) {
          docsSection.scrollIntoView();
        }
      }
    }
  }

  /**
   * Copy code snippets and optional email to clipboard.
   */
  function initCopyButtons() {
    function showCopiedFeedback(button) {
      var original = button.textContent;
      button.textContent = "Copied";
      button.classList.add("is-copied");
      window.setTimeout(function () {
        button.textContent = original;
        button.classList.remove("is-copied");
      }, 1800);
    }

    function copyText(text, button) {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          showCopiedFeedback(button);
        });
        return;
      }

      var textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "absolute";
      textarea.style.left = "-9999px";
      document.body.appendChild(textarea);
      textarea.select();
      try {
        document.execCommand("copy");
        showCopiedFeedback(button);
      } finally {
        document.body.removeChild(textarea);
      }
    }

    document.querySelectorAll("[data-copy-target]").forEach(function (button) {
      button.addEventListener("click", function () {
        var targetId = button.getAttribute("data-copy-target");
        var targetEl = targetId ? document.getElementById(targetId) : null;
        if (targetEl) {
          copyText(targetEl.textContent, button);
        }
      });
    });

    document.querySelectorAll("[data-copy-email]").forEach(function (button) {
      button.addEventListener("click", function () {
        var emailEl = document.querySelector("[data-contact-email]");
        if (emailEl) {
          copyText(emailEl.textContent.trim(), button);
        }
      });
    });
  }

  /**
   * Lightweight scroll spy and section reveal animations.
   */
  function initScrollEffects() {
    var revealEls = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window && revealEls.length) {
      var revealObserver = new IntersectionObserver(
        function (entries, observer) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12 }
      );

      revealEls.forEach(function (el) {
        revealObserver.observe(el);
      });
    } else {
      revealEls.forEach(function (el) {
        el.classList.add("is-visible");
      });
    }

    var navLinks = Array.prototype.slice.call(document.querySelectorAll(".nav-link"));
    var sections = navLinks
      .map(function (link) {
        var href = link.getAttribute("href");
        return href && href.charAt(0) === "#" ? document.querySelector(href) : null;
      })
      .filter(Boolean);

    if ("IntersectionObserver" in window && sections.length) {
      var navObserver = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              var id = entry.target.getAttribute("id");
              navLinks.forEach(function (link) {
                link.classList.toggle(
                  "is-active",
                  link.getAttribute("href") === "#" + id
                );
              });
            }
          });
        },
        { rootMargin: "-35% 0px -55% 0px" }
      );

      sections.forEach(function (section) {
        navObserver.observe(section);
      });
    }
  }

  applySiteConfig();
  initMobileMenu();
  initDocTabs();
  initCopyButtons();
  initScrollEffects();
})();
