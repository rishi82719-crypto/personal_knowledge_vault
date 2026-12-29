(() => {
  "use strict";

  // ==================== APPLICATION STATE ====================
  const state = {
    user: null,
    authMode: "login", // "login" | "register"
    notes: [],
    selectedNoteId: null,
    selectedNote: null,
    relatedNotes: [],
    tags: [],
    categories: [],
    filters: {
      view: "active", // "active" | "pinned" | "bookmarked" | "archived"
      q: "",
      tag: "",
      category: "",
      from: "",
      to: "",
      page: 1,
      limit: 10,
    },
    pagination: {
      page: 1,
      limit: 10,
      total: 0,
      total_pages: 1,
      has_next: false,
      has_prev: false,
    },
    editorFlags: {
      is_pinned: false,
      is_bookmarked: false,
      is_archived: false,
    },
  };

  // ==================== DOM REFERENCES ====================
  const dom = {
    // Cursor
    cursorGlow: document.getElementById("cursor-glow"),
    cursorRing: document.getElementById("cursor-ring"),
    cursorDot: document.getElementById("cursor-dot"),
    toastContainer: document.getElementById("toast-container"),

    // Auth
    authView: document.getElementById("auth-view"),
    tabLogin: document.getElementById("tab-login"),
    tabRegister: document.getElementById("tab-register"),
    authForm: document.getElementById("auth-form"),
    authEmail: document.getElementById("auth-email"),
    authPassword: document.getElementById("auth-password"),
    authError: document.getElementById("auth-error"),
    authSubmitBtn: document.getElementById("auth-submit-btn"),
    demoButtons: document.querySelectorAll(".demo-fill-btn"),

    // Workspace & Topbar
    workspaceView: document.getElementById("workspace-view"),
    userEmailDisplay: document.getElementById("user-email-display"),
    btnNewNote: document.getElementById("btn-new-note"),
    btnExportMd: document.getElementById("btn-export-md"),
    btnExportJson: document.getElementById("btn-export-json"),
    btnLogout: document.getElementById("btn-logout"),

    // Sidebar
    navItems: document.querySelectorAll(".nav-item"),
    filterFrom: document.getElementById("filter-from"),
    filterTo: document.getElementById("filter-to"),
    categoryList: document.getElementById("category-list"),
    tagList: document.getElementById("tag-list"),
    btnClearFilters: document.getElementById("btn-clear-filters"),

    // Notes List
    searchInput: document.getElementById("search-input"),
    btnSearchClear: document.getElementById("btn-search-clear"),
    resultsCount: document.getElementById("results-count"),
    activeFilterPill: document.getElementById("active-filter-pill"),
    notesList: document.getElementById("notes-list"),
    btnPrevPage: document.getElementById("btn-prev-page"),
    pageIndicator: document.getElementById("page-indicator"),
    btnNextPage: document.getElementById("btn-next-page"),

    // Editor
    noteEditorForm: document.getElementById("note-editor-form"),
    editorModeBadge: document.getElementById("editor-mode-badge"),
    editorTimestamps: document.getElementById("editor-timestamps"),
    togglePin: document.getElementById("toggle-pin"),
    toggleBookmark: document.getElementById("toggle-bookmark"),
    toggleArchive: document.getElementById("toggle-archive"),
    noteTitle: document.getElementById("note-title"),
    noteCategory: document.getElementById("note-category"),
    noteTags: document.getElementById("note-tags"),
    noteBody: document.getElementById("note-body"),
    editorError: document.getElementById("editor-error"),
    btnSaveNote: document.getElementById("btn-save-note"),
    btnResetEditor: document.getElementById("btn-reset-editor"),
    btnDeleteNote: document.getElementById("btn-delete-note"),

    // Related
    relatedSection: document.getElementById("related-section"),
    relatedList: document.getElementById("related-list"),
  };

  // ==================== UTILITIES ====================
  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function formatDate(timestamp) {
    if (!timestamp) return "";
    const parsed = new Date(timestamp.replace(" ", "T") + "Z");
    if (Number.isNaN(parsed.getTime())) return timestamp;
    return parsed.toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }

  function showToast(message, type = "success") {
    const toast = document.createElement("div");
    toast.className = `toast${type === "error" ? " toast-error" : type === "info" ? " toast-info" : ""}`;
    toast.textContent = message;
    dom.toastContainer.appendChild(toast);

    window.setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(8px)";
      toast.style.transition = "opacity 200ms ease, transform 200ms ease";
      window.setTimeout(() => toast.remove(), 220);
    }, 3200);
  }

  function setInlineError(el, message) {
    if (!message) {
      el.textContent = "";
      el.classList.add("hidden");
      return;
    }
    el.textContent = message;
    el.classList.remove("hidden");
  }

  async function apiRequest(url, options = {}) {
    const config = {
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    };

    const response = await fetch(url, config);
    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      if (response.status === 401 && state.user) {
        state.user = null;
        showAuthView();
      }
      throw new Error(data.error || `Request failed (${response.status})`);
    }
    return data;
  }

  // ==================== 3D CURSOR & TILT ENGINE ====================
  function initCursorEngine() {
    const isCoarsePointer = window.matchMedia("(pointer: coarse)").matches;
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (isCoarsePointer || prefersReducedMotion) return;

    let mouseX = -500;
    let mouseY = -500;
    let ringX = -500;
    let ringY = -500;
    let glowX = -500;
    let glowY = -500;
    let rafId = null;

    const interactiveSelector =
      "button, a, input, textarea, .note-card, .related-card, .chip, .nav-item, .toggle-chip";

    function animate() {
      ringX += (mouseX - ringX) * 0.2;
      ringY += (mouseY - ringY) * 0.2;
      glowX += (mouseX - glowX) * 0.1;
      glowY += (mouseY - glowY) * 0.1;

      dom.cursorDot.style.transform = `translate3d(${mouseX - 3.5}px, ${mouseY - 3.5}px, 0)`;
      dom.cursorRing.style.transform = `translate3d(${ringX - dom.cursorRing.offsetWidth / 2}px, ${
        ringY - dom.cursorRing.offsetHeight / 2
      }px, 0)`;
      dom.cursorGlow.style.transform = `translate3d(${glowX - 170}px, ${glowY - 170}px, 0)`;

      rafId = window.requestAnimationFrame(animate);
    }

    document.addEventListener("mousemove", (event) => {
      mouseX = event.clientX;
      mouseY = event.clientY;
      if (!document.body.classList.contains("cursor-active")) {
        document.body.classList.add("cursor-active");
      }
      if (!rafId) {
        ringX = mouseX;
        ringY = mouseY;
        glowX = mouseX;
        glowY = mouseY;
        rafId = window.requestAnimationFrame(animate);
      }

      const target = event.target instanceof Element ? event.target.closest(interactiveSelector) : null;
      dom.cursorRing.classList.toggle("is-hovering", Boolean(target));
    });

    document.addEventListener("mouseleave", () => {
      document.body.classList.remove("cursor-active");
    });

    document.addEventListener("mousedown", () => {
      dom.cursorRing.classList.add("is-pressed");
    });

    document.addEventListener("mouseup", () => {
      dom.cursorRing.classList.remove("is-pressed");
    });
  }

  function bindTiltSurface(element, maxAngle = 8) {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion || !element) return;

    const configuredMax = Number(element.dataset.tiltMax) || maxAngle;

    element.addEventListener("mousemove", (event) => {
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height) return;

      const relX = (event.clientX - rect.left) / rect.width;
      const relY = (event.clientY - rect.top) / rect.height;

      const rotateY = (relX - 0.5) * (configuredMax * 2);
      const rotateX = (0.5 - relY) * (configuredMax * 2);

      element.style.transform = `perspective(950px) rotateX(${rotateX.toFixed(
        2
      )}deg) rotateY(${rotateY.toFixed(2)}deg) scale3d(1.015, 1.015, 1.015)`;
      element.style.setProperty("--glare-x", `${(relX * 100).toFixed(1)}%`);
      element.style.setProperty("--glare-y", `${(relY * 100).toFixed(1)}%`);
      element.style.setProperty("--glare-opacity", "1");
    });

    element.addEventListener("mouseleave", () => {
      element.style.transform = "perspective(950px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)";
      element.style.setProperty("--glare-opacity", "0");
    });
  }

  // ==================== AUTH VIEW ====================
  function setAuthMode(mode) {
    state.authMode = mode;
    const isLogin = mode === "login";

    dom.tabLogin.classList.toggle("active", isLogin);
    dom.tabLogin.setAttribute("aria-selected", String(isLogin));
    dom.tabRegister.classList.toggle("active", !isLogin);
    dom.tabRegister.setAttribute("aria-selected", String(!isLogin));

    dom.authSubmitBtn.textContent = isLogin ? "Enter Vault" : "Create Account";
    dom.authPassword.setAttribute("autocomplete", isLogin ? "current-password" : "new-password");
    setInlineError(dom.authError, "");
  }

  function showAuthView() {
    dom.workspaceView.classList.add("hidden");
    dom.authView.classList.remove("hidden");
    setInlineError(dom.authError, "");
  }

  function showWorkspaceView() {
    dom.authView.classList.add("hidden");
    dom.workspaceView.classList.remove("hidden");
    dom.userEmailDisplay.textContent = state.user ? state.user.email : "";
  }

  async function handleAuthSubmit(event) {
    event.preventDefault();
    setInlineError(dom.authError, "");

    const email = dom.authEmail.value.trim();
    const password = dom.authPassword.value;
    const endpoint = state.authMode === "login" ? "/api/auth/login" : "/api/auth/register";

    dom.authSubmitBtn.disabled = true;
    try {
      const data = await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      state.user = data.user;
      dom.authPassword.value = "";
      showToast(data.message || "Welcome to your vault.");
      await enterWorkspace();
    } catch (err) {
      setInlineError(dom.authError, err.message);
    } finally {
      dom.authSubmitBtn.disabled = false;
    }
  }

  async function handleLogout() {
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } catch (_) {
      // Clear client state even if session already expired
    }
    state.user = null;
    state.notes = [];
    state.selectedNoteId = null;
    state.selectedNote = null;
    state.relatedNotes = [];
    showAuthView();
    showToast("Logged out securely.", "info");
  }

  // ==================== DATA LOADING ====================
  function buildNotesQueryString() {
    const params = new URLSearchParams();
    const f = state.filters;

    if (f.view === "archived") {
      params.set("archived", "true");
    } else {
      params.set("archived", "false");
    }
    if (f.view === "pinned") {
      params.set("pinned", "true");
    }
    if (f.view === "bookmarked") {
      params.set("bookmarked", "true");
    }

    if (f.q) params.set("q", f.q);
    if (f.tag) params.set("tag", f.tag);
    if (f.category) params.set("category", f.category);
    if (f.from) params.set("from", f.from);
    if (f.to) params.set("to", f.to);

    params.set("page", String(f.page));
    params.set("limit", String(f.limit));
    return params.toString();
  }

  async function loadSidebarMetadata() {
    const [tagsData, categoriesData] = await Promise.all([
      apiRequest("/api/tags"),
      apiRequest("/api/categories"),
    ]);
    state.tags = tagsData.tags || [];
    state.categories = categoriesData.categories || [];
    renderSidebarChips();
  }

  async function loadNotes({ autoSelectFirst = false } = {}) {
    const query = buildNotesQueryString();
    const data = await apiRequest(`/api/notes?${query}`);
    state.notes = data.notes || [];
    state.pagination = data.pagination || state.pagination;

    renderNotesList();
    renderPagination();
    renderFilterSummary();

    if (autoSelectFirst) {
      if (state.notes.length > 0) {
        await selectNote(state.notes[0].id);
      } else {
        startNewNoteDraft();
      }
    }
  }

  async function enterWorkspace() {
    resetFiltersState();
    showWorkspaceView();
    try {
      await Promise.all([
        loadSidebarMetadata(),
        loadNotes({ autoSelectFirst: true }),
      ]);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function selectNote(noteId) {
    try {
      const data = await apiRequest(`/api/notes/${noteId}`);
      state.selectedNoteId = data.note.id;
      state.selectedNote = data.note;
      state.relatedNotes = data.related || [];
      populateEditor(data.note);
      renderRelatedNotes();
      highlightSelectedCard();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // ==================== RENDERING ====================
  function renderSidebarChips() {
    // Categories
    if (state.categories.length === 0) {
      dom.categoryList.innerHTML = '<span class="editor-timestamps">No categories yet</span>';
    } else {
      dom.categoryList.innerHTML = state.categories
        .map((cat) => {
          const isActive =
            state.filters.category.toLowerCase() === cat.name.toLowerCase();
          return `
            <button type="button" class="chip${isActive ? " active" : ""}" data-category="${escapeHtml(
            cat.name
          )}">
              <span>${escapeHtml(cat.name)}</span>
              <span class="chip-count">${cat.note_count}</span>
            </button>
          `;
        })
        .join("");
    }

    // Tags
    if (state.tags.length === 0) {
      dom.tagList.innerHTML = '<span class="editor-timestamps">No tags yet</span>';
    } else {
      dom.tagList.innerHTML = state.tags
        .map((tag) => {
          const isActive = state.filters.tag === tag.name;
          return `
            <button type="button" class="chip${isActive ? " active" : ""}" data-tag="${escapeHtml(
            tag.name
          )}">
              <span>#${escapeHtml(tag.name)}</span>
              <span class="chip-count">${tag.note_count}</span>
            </button>
          `;
        })
        .join("");
    }
  }

  function renderFilterSummary() {
    const total = state.pagination.total || 0;
    dom.resultsCount.textContent = `${total} ${total === 1 ? "note" : "notes"}`;

    const parts = [];
    if (state.filters.view !== "active") parts.push(state.filters.view);
    if (state.filters.category) parts.push(`cat:${state.filters.category}`);
    if (state.filters.tag) parts.push(`#${state.filters.tag}`);
    if (state.filters.from || state.filters.to) parts.push("date filter");

    if (parts.length > 0) {
      dom.activeFilterPill.textContent = parts.join(" • ");
      dom.activeFilterPill.classList.remove("hidden");
    } else {
      dom.activeFilterPill.classList.add("hidden");
    }
  }

  function renderNotesList() {
    if (state.notes.length === 0) {
      dom.notesList.innerHTML = `
        <div class="empty-state">
          No notes match the current search or filters.<br />
          Try resetting filters or creating a new note.
        </div>
      `;
      return;
    }

    dom.notesList.innerHTML = state.notes
      .map((note) => {
        const isSelected = note.id === state.selectedNoteId;
        const badges = [];
        if (note.is_pinned) badges.push('<span class="badge badge-pin">Pin</span>');
        if (note.is_bookmarked) badges.push('<span class="badge badge-bookmark">Saved</span>');
        if (note.is_archived) badges.push('<span class="badge badge-archive">Archived</span>');

        const tagsHtml = (note.tags || [])
          .slice(0, 4)
          .map((t) => `<span class="tag-pill">#${escapeHtml(t)}</span>`)
          .join("");

        return `
          <article
            class="note-card tilt-surface${isSelected ? " active" : ""}"
            data-note-id="${note.id}"
            data-tilt-max="7"
            tabindex="0"
          >
            <div class="tilt-glare" aria-hidden="true"></div>
            <div class="note-card-header tilt-layer-1">
              <h3 class="note-card-title">${escapeHtml(note.title)}</h3>
              <div class="note-card-badges">${badges.join("")}</div>
            </div>
            <p class="note-card-excerpt tilt-layer-1">${escapeHtml(
              note.body || "No body content yet."
            )}</p>
            <div class="note-card-meta tilt-layer-1">
              <span>${escapeHtml(note.category)}</span>
              <span>${escapeHtml(formatDate(note.updated_at))}</span>
            </div>
            ${
              tagsHtml
                ? `<div class="note-card-tags tilt-layer-1">${tagsHtml}</div>`
                : ""
            }
          </article>
        `;
      })
      .join("");

    dom.notesList.querySelectorAll(".note-card").forEach((card) => {
      bindTiltSurface(card, 7);
    });
  }

  function highlightSelectedCard() {
    dom.notesList.querySelectorAll(".note-card").forEach((card) => {
      const id = Number(card.dataset.noteId);
      card.classList.toggle("active", id === state.selectedNoteId);
    });
  }

  function renderPagination() {
    const { page, total_pages, has_prev, has_next } = state.pagination;
    dom.pageIndicator.textContent = `Page ${page} of ${total_pages}`;
    dom.btnPrevPage.disabled = !has_prev;
    dom.btnNextPage.disabled = !has_next;
  }

  function renderRelatedNotes() {
    if (!state.selectedNoteId || state.relatedNotes.length === 0) {
      dom.relatedSection.classList.add("hidden");
      dom.relatedList.innerHTML = "";
      return;
    }

    dom.relatedSection.classList.remove("hidden");
    dom.relatedList.innerHTML = state.relatedNotes
      .map((item) => {
        const sharedInfo =
          item.shared_tags && item.shared_tags.length > 0
            ? `Shared tags: ${item.shared_tags.map((t) => "#" + t).join(", ")}`
            : `Shared keywords: ${(item.shared_keywords || []).join(", ")}`;
        return `
          <button
            type="button"
            class="related-card tilt-surface"
            data-related-id="${item.id}"
            data-tilt-max="6"
          >
            <div class="tilt-glare" aria-hidden="true"></div>
            <div class="related-card-title tilt-layer-1">${escapeHtml(item.title)}</div>
            <div class="related-card-meta tilt-layer-1">${escapeHtml(sharedInfo)}</div>
          </button>
        `;
      })
      .join("");

    dom.relatedList.querySelectorAll(".related-card").forEach((card) => {
      bindTiltSurface(card, 6);
    });
  }

  // ==================== EDITOR OPERATIONS ====================
  function syncEditorToggleButtons() {
    dom.togglePin.setAttribute("aria-pressed", String(state.editorFlags.is_pinned));
    dom.togglePin.textContent = state.editorFlags.is_pinned ? "Pinned" : "Pin";

    dom.toggleBookmark.setAttribute(
      "aria-pressed",
      String(state.editorFlags.is_bookmarked)
    );
    dom.toggleBookmark.textContent = state.editorFlags.is_bookmarked
      ? "Bookmarked"
      : "Bookmark";

    dom.toggleArchive.setAttribute(
      "aria-pressed",
      String(state.editorFlags.is_archived)
    );
    dom.toggleArchive.textContent = state.editorFlags.is_archived
      ? "Archived"
      : "Archive";
  }

  function populateEditor(note) {
    setInlineError(dom.editorError, "");
    dom.editorModeBadge.textContent = `EDITING #${note.id}`;
    dom.editorModeBadge.classList.add("editing");
    dom.editorTimestamps.textContent = `Updated ${formatDate(note.updated_at)}`;

    dom.noteTitle.value = note.title || "";
    dom.noteCategory.value = note.category || "General";
    dom.noteTags.value = (note.tags || []).join(", ");
    dom.noteBody.value = note.body || "";

    state.editorFlags = {
      is_pinned: Boolean(note.is_pinned),
      is_bookmarked: Boolean(note.is_bookmarked),
      is_archived: Boolean(note.is_archived),
    };
    syncEditorToggleButtons();

    dom.btnSaveNote.textContent = "Update Note";
    dom.btnDeleteNote.classList.remove("hidden");
  }

  function startNewNoteDraft() {
    state.selectedNoteId = null;
    state.selectedNote = null;
    state.relatedNotes = [];

    setInlineError(dom.editorError, "");
    dom.editorModeBadge.textContent = "NEW NOTE";
    dom.editorModeBadge.classList.remove("editing");
    dom.editorTimestamps.textContent = "Unsaved draft";

    dom.noteTitle.value = "";
    dom.noteCategory.value = "General";
    dom.noteTags.value = "";
    dom.noteBody.value = "";

    state.editorFlags = {
      is_pinned: false,
      is_bookmarked: false,
      is_archived: false,
    };
    syncEditorToggleButtons();

    dom.btnSaveNote.textContent = "Save Note";
    dom.btnDeleteNote.classList.add("hidden");
    renderRelatedNotes();
    highlightSelectedCard();
    dom.noteTitle.focus();
  }

  function parseTagInput(raw) {
    return raw
      .split(",")
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean);
  }

  async function handleSaveNote(event) {
    event.preventDefault();
    setInlineError(dom.editorError, "");

    const payload = {
      title: dom.noteTitle.value,
      body: dom.noteBody.value,
      category: dom.noteCategory.value.trim() || "General",
      tags: parseTagInput(dom.noteTags.value),
      is_pinned: state.editorFlags.is_pinned,
      is_bookmarked: state.editorFlags.is_bookmarked,
      is_archived: state.editorFlags.is_archived,
    };

    dom.btnSaveNote.disabled = true;
    try {
      let savedNote;
      if (state.selectedNoteId) {
        const res = await apiRequest(`/api/notes/${state.selectedNoteId}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        savedNote = res.note;
        showToast("Note updated.");
      } else {
        const res = await apiRequest("/api/notes", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        savedNote = res.note;
        showToast("Note created.");
      }

      await Promise.all([loadSidebarMetadata(), loadNotes()]);
      await selectNote(savedNote.id);
    } catch (err) {
      setInlineError(dom.editorError, err.message);
    } finally {
      dom.btnSaveNote.disabled = false;
    }
  }

  async function handleToggleFlag(flagKey) {
    const nextValue = !state.editorFlags[flagKey];
    state.editorFlags[flagKey] = nextValue;
    syncEditorToggleButtons();

    if (!state.selectedNoteId) {
      return;
    }

    try {
      const res = await apiRequest(`/api/notes/${state.selectedNoteId}`, {
        method: "PATCH",
        body: JSON.stringify({ [flagKey]: nextValue }),
      });
      state.selectedNote = res.note;
      populateEditor(res.note);
      await loadNotes();

      const labelMap = {
        is_pinned: nextValue ? "Note pinned." : "Note unpinned.",
        is_bookmarked: nextValue ? "Note bookmarked." : "Bookmark removed.",
        is_archived: nextValue ? "Note archived." : "Note restored from archive.",
      };
      showToast(labelMap[flagKey]);
    } catch (err) {
      state.editorFlags[flagKey] = !nextValue;
      syncEditorToggleButtons();
      showToast(err.message, "error");
    }
  }

  async function handleDeleteNote() {
    if (!state.selectedNoteId) return;
    const confirmed = window.confirm(
      "Permanently delete this note? This action cannot be undone."
    );
    if (!confirmed) return;

    dom.btnDeleteNote.disabled = true;
    try {
      await apiRequest(`/api/notes/${state.selectedNoteId}`, {
        method: "DELETE",
      });
      showToast("Note deleted permanently.", "info");
      startNewNoteDraft();
      await Promise.all([
        loadSidebarMetadata(),
        loadNotes({ autoSelectFirst: true }),
      ]);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      dom.btnDeleteNote.disabled = false;
    }
  }

  // ==================== FILTERS & EXPORT ====================
  function resetFiltersState() {
    state.filters = {
      view: "active",
      q: "",
      tag: "",
      category: "",
      from: "",
      to: "",
      page: 1,
      limit: 10,
    };
    dom.searchInput.value = "";
    dom.btnSearchClear.classList.add("hidden");
    dom.filterFrom.value = "";
    dom.filterTo.value = "";
    dom.navItems.forEach((item) => {
      item.classList.toggle("active", item.dataset.view === "active");
    });
  }

  function triggerExport(format) {
    window.location.href = `/api/export?format=${encodeURIComponent(format)}`;
    showToast(`Exporting notes as ${format.toUpperCase()}...`, "info");
  }

  // ==================== EVENT LISTENERS ====================
  function bindEvents() {
    // Auth events
    dom.tabLogin.addEventListener("click", () => setAuthMode("login"));
    dom.tabRegister.addEventListener("click", () => setAuthMode("register"));
    dom.authForm.addEventListener("submit", handleAuthSubmit);

    dom.demoButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        setAuthMode("login");
        dom.authEmail.value = btn.dataset.email || "";
        dom.authPassword.value = "password123";
        dom.authSubmitBtn.focus();
      });
    });

    // Topbar actions
    dom.btnNewNote.addEventListener("click", startNewNoteDraft);
    dom.btnExportMd.addEventListener("click", () => triggerExport("md"));
    dom.btnExportJson.addEventListener("click", () => triggerExport("json"));
    dom.btnLogout.addEventListener("click", handleLogout);

    // Sidebar views
    dom.navItems.forEach((btn) => {
      btn.addEventListener("click", async () => {
        state.filters.view = btn.dataset.view || "active";
        state.filters.page = 1;
        dom.navItems.forEach((item) =>
          item.classList.toggle("active", item === btn)
        );
        await loadNotes();
      });
    });

    // Date filters
    dom.filterFrom.addEventListener("change", async () => {
      state.filters.from = dom.filterFrom.value;
      state.filters.page = 1;
      await loadNotes();
    });

    dom.filterTo.addEventListener("change", async () => {
      state.filters.to = dom.filterTo.value;
      state.filters.page = 1;
      await loadNotes();
    });

    // Category & Tag chip delegation
    dom.categoryList.addEventListener("click", async (event) => {
      const chip = event.target.closest(".chip");
      if (!chip) return;
      const clicked = chip.dataset.category || "";
      state.filters.category =
        state.filters.category.toLowerCase() === clicked.toLowerCase() ? "" : clicked;
      state.filters.page = 1;
      renderSidebarChips();
      await loadNotes();
    });

    dom.tagList.addEventListener("click", async (event) => {
      const chip = event.target.closest(".chip");
      if (!chip) return;
      const clicked = chip.dataset.tag || "";
      state.filters.tag = state.filters.tag === clicked ? "" : clicked;
      state.filters.page = 1;
      renderSidebarChips();
      await loadNotes();
    });

    dom.btnClearFilters.addEventListener("click", async () => {
      resetFiltersState();
      renderSidebarChips();
      await loadNotes();
    });

    // Debounced search
    let searchTimer = null;
    dom.searchInput.addEventListener("input", () => {
      const val = dom.searchInput.value.trim();
      dom.btnSearchClear.classList.toggle("hidden", !val);
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(async () => {
        state.filters.q = val;
        state.filters.page = 1;
        await loadNotes();
      }, 240);
    });

    dom.btnSearchClear.addEventListener("click", async () => {
      dom.searchInput.value = "";
      dom.btnSearchClear.classList.add("hidden");
      state.filters.q = "";
      state.filters.page = 1;
      await loadNotes();
    });

    // Notes list selection
    dom.notesList.addEventListener("click", (event) => {
      const card = event.target.closest(".note-card");
      if (!card) return;
      selectNote(Number(card.dataset.noteId));
    });

    dom.notesList.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      const card = event.target.closest(".note-card");
      if (!card) return;
      event.preventDefault();
      selectNote(Number(card.dataset.noteId));
    });

    // Related notes selection
    dom.relatedList.addEventListener("click", (event) => {
      const card = event.target.closest(".related-card");
      if (!card) return;
      selectNote(Number(card.dataset.relatedId));
    });

    // Pagination
    dom.btnPrevPage.addEventListener("click", async () => {
      if (!state.pagination.has_prev) return;
      state.filters.page -= 1;
      await loadNotes();
    });

    dom.btnNextPage.addEventListener("click", async () => {
      if (!state.pagination.has_next) return;
      state.filters.page += 1;
      await loadNotes();
    });

    // Editor form & toggles
    dom.noteEditorForm.addEventListener("submit", handleSaveNote);
    dom.btnResetEditor.addEventListener("click", startNewNoteDraft);
    dom.btnDeleteNote.addEventListener("click", handleDeleteNote);

    dom.togglePin.addEventListener("click", () => handleToggleFlag("is_pinned"));
    dom.toggleBookmark.addEventListener("click", () => handleToggleFlag("is_bookmarked"));
    dom.toggleArchive.addEventListener("click", () => handleToggleFlag("is_archived"));
  }

  // ==================== BOOTSTRAP ====================
  async function init() {
    initCursorEngine();
    document.querySelectorAll(".auth-card.tilt-surface").forEach((el) => {
      bindTiltSurface(el, 6);
    });
    bindEvents();

    try {
      const me = await apiRequest("/api/auth/me");
      if (me.authenticated && me.user) {
        state.user = me.user;
        await enterWorkspace();
      } else {
        showAuthView();
      }
    } catch (_) {
      showAuthView();
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})()