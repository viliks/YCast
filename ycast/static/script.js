/* ============================================================
   YCast Station Manager - script.js
   ============================================================ */

'use strict';

// ── State ────────────────────────────────────────────────────
const FILTER_STORAGE_KEY = 'ycast_filters_v1';
const SETTINGS_STORAGE_KEY = 'ycast_settings_v1';
let appSettings = { forceHttps: false };
let directoryData = [];  // [{name, url, icon, description}]
let bookmarkData = [];   // [{name, url, icon, description}]
let currentStreamUrl = '';

// ── Init ─────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
    loadSettings();
    initControls();
    initPlayer();
    restoreFiltersAndLoad();
    loadBookmarks();
});

// ── Directory Panel ──────────────────────────────────────────

function initControls() {
    const srcSel = document.getElementById('idRequestSrc');
    const paramIn = document.getElementById('idLanOrCountSelect');
    const stSearch = document.getElementById('stationsearch');
    const catIn = document.getElementById('idcategory');
    const bmSearch = document.getElementById('bmsearch');

    srcSel.addEventListener('change', () => {
        const cat = srcSel.value;
        if (cat === 'language' || cat === 'country') {
            paramIn.disabled = false;
            paramIn.value = '';
            fetchParamList(cat);
        } else {
            paramIn.disabled = true;
            paramIn.value = '';
            loadDirectoryStations(cat, '');
        }
        saveFilters();
    });

    paramIn.addEventListener('input', () => {
        saveFilters();
    });

    paramIn.addEventListener('change', () => {
        saveFilters();
        if (paramIn.value) {
            loadDirectoryStations(srcSel.value, paramIn.value);
        }
    });

    paramIn.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && paramIn.value) {
            saveFilters();
            loadDirectoryStations(srcSel.value, paramIn.value);
        }
    });

    stSearch.addEventListener('input', () => {
        filterList('stationList', stSearch.value, 'stationcount');
        saveFilters();
    });

    catIn.addEventListener('input', () => {
        applyBookmarkFilters();
        saveFilters();
    });

    bmSearch.addEventListener('input', () => {
        applyBookmarkFilters();
        saveFilters();
    });

    // Modal
    document.getElementById('btnAddStation').addEventListener('click', () => openModal('add'));
    document.getElementById('modalClose').addEventListener('click', closeModal);
    document.getElementById('modalCancelBtn').addEventListener('click', closeModal);
    document.getElementById('modalSaveBtn').addEventListener('click', saveModalStation);
    bindModalBackdropClose('stationModal', closeModal);

    // Settings Modal
    document.getElementById('btnSettings').addEventListener('click', openSettingsModal);
    document.getElementById('settingsModalClose').addEventListener('click', closeSettingsModal);
    document.getElementById('settingsCancelBtn').addEventListener('click', closeSettingsModal);
    document.getElementById('settingsSaveBtn').addEventListener('click', saveSettingsModal);
    bindModalBackdropClose('settingsModal', closeSettingsModal);

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeModal();
            closeSettingsModal();
        }
    });
}

function bindModalBackdropClose(modalId, closeFn) {
    const backdrop = document.getElementById(modalId);
    let mouseDownOnBackdrop = false;

    backdrop.addEventListener('mousedown', (e) => {
        mouseDownOnBackdrop = (e.target === e.currentTarget);
    });

    backdrop.addEventListener('click', (e) => {
        if (mouseDownOnBackdrop && e.target === e.currentTarget) {
            closeFn();
        }
        mouseDownOnBackdrop = false;
    });
}

// ── Fetch directory stations ─────────────────────────────────

function loadDirectoryStations(category, param) {
    let url = `api/stations?category=${encodeURIComponent(category)}`;
    if (param) {
        if (category === 'language') url += `&language=${encodeURIComponent(param.toLowerCase())}`;
        if (category === 'country') url += `&country=${encodeURIComponent(param)}`;
    }

    setListLoading('stationList');

    fetch(url)
        .then(r => r.json())
        .then(data => renderDirectoryList(data))
        .catch(() => setListError('stationList', 'Could not load stations.'));
}

function renderDirectoryList(stations) {
    directoryData = stations || [];
    const list = document.getElementById('stationList');
    list.innerHTML = '';

    if (!stations || stations.length === 0) {
        list.appendChild(emptyState('No stations found.'));
        updateCount('stationcount', 0, 0);
        return;
    }

    stations.forEach(station => {
        const li = document.createElement('li');
        const iconUrl = resolveUrl(station.icon);
        const streamUrl = resolveUrl(station.url);
        li.dataset.search = (station.name + ' ' + (station.description || '')).toUpperCase();
        li.dataset.json = JSON.stringify(station);

        li.innerHTML = `
            <div class="station-card">
                ${stationIcon(iconUrl)}
                <div class="station-card-info">
                    <div class="station-card-name">${escHtml(station.name)}</div>
                    <div class="station-card-meta">${escHtml(station.description || '')}</div>
                </div>
                <div class="station-card-actions">
                    <button class="btn btn-play btn-icon" data-stream-url="${escHtml(streamUrl)}" title="Play station" aria-label="Play ${escHtml(station.name)}">▶</button>
                    <button class="btn btn-add btn-icon" title="Add to Bookmarks">＋</button>
                </div>
            </div>`;

        li.querySelector('.btn-play').addEventListener('click', (e) => {
            e.stopPropagation();
            togglePlayStation(station);
        });

        li.querySelector('.btn-add').addEventListener('click', (e) => {
            e.stopPropagation();
            addToBookmarks(station);
        });

        list.appendChild(li);
    });

    syncPlayButtons();
    filterList('stationList', document.getElementById('stationsearch').value, 'stationcount');
}

// ── Bookmarks panel ──────────────────────────────────────────

function loadBookmarks() {
    fetch('api/bookmarks?category=')
        .then(r => r.json())
        .then(data => {
            bookmarkData = data || [];
            renderBookmarkList(bookmarkData);
            rebuildCategoryLists();
        })
        .catch(() => setListError('bookmarkList', 'Could not load bookmarks.'));
}

function renderBookmarkList(stations) {
    const list = document.getElementById('bookmarkList');
    list.innerHTML = '';

    if (!stations || stations.length === 0) {
        list.appendChild(emptyState('No bookmarks yet. Click ＋ on a station.'));
        updateCount('bmcount', 0, 0);
        return;
    }

    stations.forEach((station, idx) => {
        const li = buildBookmarkItem(station, idx);
        list.appendChild(li);
    });

    syncPlayButtons();
    applyBookmarkFilters();
}

function buildBookmarkItem(station, idx) {
    const li = document.createElement('li');
    const iconUrl = resolveUrl(station.icon);
    const streamUrl = resolveUrl(station.url);
    li.dataset.search = (station.name + ' ' + (station.description || '') + ' ' + (station.url || '')).toUpperCase();
    li.dataset.category = station.description || '';
    li.dataset.idx = idx;

    li.innerHTML = `
        <div class="station-card">
            ${stationIcon(iconUrl)}
            <div class="station-card-info">
                <div class="station-card-name">${escHtml(station.name)}</div>
                <div class="station-card-meta">
                    <span class="category-badge">${escHtml(station.description || 'Uncategorized')}</span>
                </div>
            </div>
            <div class="station-card-actions">
                <button class="btn btn-play btn-icon" data-stream-url="${escHtml(streamUrl)}" title="Play station" aria-label="Play ${escHtml(station.name)}">▶</button>
                <button class="btn btn-ghost btn-icon" title="Edit station" aria-label="Edit ${escHtml(station.name)}">✏️</button>
                <button class="btn btn-delete btn-icon" title="Remove bookmark" aria-label="Remove ${escHtml(station.name)}">🗑</button>
            </div>
        </div>`;

    li.querySelector('.btn-play').addEventListener('click', (e) => {
        e.stopPropagation();
        togglePlayStation(station);
    });

    li.querySelector('.btn-ghost').addEventListener('click', (e) => {
        e.stopPropagation();
        openModal('edit', station, idx);
    });

    li.querySelector('.btn-delete').addEventListener('click', (e) => {
        e.stopPropagation();
        deleteBookmark(idx, li);
    });

    return li;
}

// ── Add / Delete / Edit bookmarks ────────────────────────────

function addToBookmarks(station) {
    const category = document.getElementById('idcategory').value.trim() || 'Others';

    // Avoid duplicates
    const exists = bookmarkData.some(b =>
        b.name === station.name && b.url === station.url
    );
    if (exists) {
        showToast('Already in bookmarks', 'error');
        return;
    }

    const bookmark = { ...station, description: category };
    bookmarkData.push(bookmark);
    persistBookmarks();
    renderBookmarkList(bookmarkData);
    rebuildCategoryLists();
    showToast(`Added: ${station.name}`, 'success');
}

function deleteBookmark(idx, liElem) {
    liElem.style.transition = 'opacity 0.2s, transform 0.2s';
    liElem.style.opacity = '0';
    liElem.style.transform = 'translateX(16px)';
    setTimeout(() => {
        bookmarkData.splice(idx, 1);
        persistBookmarks();
        renderBookmarkList(bookmarkData);
        rebuildCategoryLists();
        showToast('Bookmark removed', 'success');
    }, 200);
}

function persistBookmarks() {
    fetch('api/bookmarks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(bookmarkData)
    })
        .then(r => r.json())
        .catch(() => showToast('Save failed', 'error'));
}

// ── Filtering ─────────────────────────────────────────────────

function filterList(listId, query, countId) {
    const list = document.getElementById(listId);
    const items = Array.from(list.querySelectorAll('li[data-search]'));
    const q = query.toUpperCase();
    let visible = 0;

    items.forEach(li => {
        const match = !q || li.dataset.search.includes(q);
        li.hidden = !match;
        if (match) visible++;
    });

    if (countId) updateCount(countId, visible, items.length);
}

function applyBookmarkFilters() {
    const cat = document.getElementById('idcategory').value.trim().toLowerCase();
    const query = document.getElementById('bmsearch').value.trim().toUpperCase();
    const list = document.getElementById('bookmarkList');
    const items = Array.from(list.querySelectorAll('li[data-category]'));
    let visible = 0;

    items.forEach(li => {
        const catMatch = !cat || li.dataset.category.toLowerCase() === cat;
        const searchMatch = !query || li.dataset.search.includes(query);
        const match = catMatch && searchMatch;
        li.hidden = !match;
        if (match) visible++;
    });

    updateCount('bmcount', visible, items.length);
}

// ── Filter Persistence (localStorage) ─────────────────────────

function saveFilters() {
    const state = {
        requestSrc: document.getElementById('idRequestSrc').value,
        lanOrCount: document.getElementById('idLanOrCountSelect').value,
        stationSearch: document.getElementById('stationsearch').value,
        bookmarkCategory: document.getElementById('idcategory').value,
        bookmarkSearch: document.getElementById('bmsearch').value
    };
    try {
        localStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify(state));
    } catch {
        // Ignore storage errors (e.g. private browsing or quota exceeded)
    }
}

function loadSavedFilters() {
    try {
        const raw = localStorage.getItem(FILTER_STORAGE_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch {
        return null;
    }
}

function restoreFiltersAndLoad() {
    const saved = loadSavedFilters();
    const srcSel = document.getElementById('idRequestSrc');
    const paramIn = document.getElementById('idLanOrCountSelect');
    const stSearch = document.getElementById('stationsearch');
    const catIn = document.getElementById('idcategory');
    const bmSearch = document.getElementById('bmsearch');

    if (saved && typeof saved === 'object') {
        const validSrc = Array.from(srcSel.options).some(opt => opt.value === saved.requestSrc);
        if (validSrc) srcSel.value = saved.requestSrc;
        if (typeof saved.stationSearch === 'string') stSearch.value = saved.stationSearch;
        if (typeof saved.bookmarkCategory === 'string') catIn.value = saved.bookmarkCategory;
        if (typeof saved.bookmarkSearch === 'string') bmSearch.value = saved.bookmarkSearch;
    }

    const src = srcSel.value;
    if (src === 'language' || src === 'country') {
        const param = (saved && typeof saved.lanOrCount === 'string') ? saved.lanOrCount : '';
        paramIn.disabled = false;
        paramIn.value = param;
        fetchParamList(src);
        if (param.trim()) {
            loadDirectoryStations(src, param.trim());
        } else {
            const list = document.getElementById('stationList');
            list.innerHTML = '';
            list.appendChild(emptyState('Select a language or country…'));
            updateCount('stationcount', 0, 0);
        }
    } else {
        paramIn.disabled = true;
        paramIn.value = '';
        loadDirectoryStations(src, '');
    }
}

// ── Modal ─────────────────────────────────────────────────────

function openModal(mode, station = null, idx = null) {
    const modal = document.getElementById('stationModal');
    const title = document.getElementById('modalTitle');
    const modeInput = document.getElementById('modalMode');
    const nameInput = document.getElementById('modalName');
    const urlInput = document.getElementById('modalUrl');
    const catInput = document.getElementById('modalCategory');
    const iconInput = document.getElementById('modalIcon');
    const saveBtn = document.getElementById('modalSaveBtn');

    title.textContent = mode === 'add' ? 'Add Station' : 'Edit Station';
    modeInput.value = mode;
    nameInput.value = station?.name || '';
    urlInput.value = station?.url || '';
    catInput.value = station?.description || '';
    iconInput.value = station?.icon || '';
    saveBtn.dataset.editIdx = (idx !== null) ? idx : '';

    modal.classList.add('open');
    nameInput.focus();
}

function closeModal() {
    document.getElementById('stationModal').classList.remove('open');
}

function saveModalStation() {
    const mode = document.getElementById('modalMode').value;
    const name = document.getElementById('modalName').value.trim();
    const url = document.getElementById('modalUrl').value.trim();
    const category = document.getElementById('modalCategory').value.trim() || 'Others';
    const icon = document.getElementById('modalIcon').value.trim() || null;
    const editIdx = document.getElementById('modalSaveBtn').dataset.editIdx;

    if (!name || !url) {
        showToast('Name and URL are required', 'error');
        return;
    }

    const station = { name, url, icon, description: category };

    if (mode === 'edit' && editIdx !== '') {
        bookmarkData[parseInt(editIdx)] = station;
        showToast('Station updated', 'success');
    } else {
        const exists = bookmarkData.some(b => b.name === name && b.url === url);
        if (exists) { showToast('Already in bookmarks', 'error'); return; }
        bookmarkData.push(station);
        showToast(`Added: ${name}`, 'success');
    }

    persistBookmarks();
    renderBookmarkList(bookmarkData);
    rebuildCategoryLists();
    closeModal();
}

// ── Settings Modal & Persistence ──────────────────────────────

function loadSettings() {
    try {
        const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
        const parsed = raw ? JSON.parse(raw) : null;
        if (parsed && typeof parsed === 'object') {
            appSettings.forceHttps = Boolean(parsed.forceHttps);
        }
    } catch {
        // Ignore storage errors
    }
}

function saveSettings() {
    try {
        localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(appSettings));
    } catch {
        // Ignore storage errors
    }
}

function openSettingsModal() {
    document.getElementById('settingForceHttps').checked = Boolean(appSettings.forceHttps);
    document.getElementById('settingsModal').classList.add('open');
}

function closeSettingsModal() {
    document.getElementById('settingsModal').classList.remove('open');
}

function saveSettingsModal() {
    appSettings.forceHttps = document.getElementById('settingForceHttps').checked;
    saveSettings();
    if (directoryData.length > 0) {
        renderDirectoryList(directoryData);
    }
    if (bookmarkData.length > 0) {
        renderBookmarkList(bookmarkData);
    }
    closeSettingsModal();
    showToast('Settings saved', 'success');
}

function resolveUrl(url) {
    if (typeof url !== 'string') return url || '';
    const trimmed = url.trim();
    if (appSettings.forceHttps && /^http:\/\//i.test(trimmed)) {
        return 'https://' + trimmed.slice(7);
    }
    return trimmed;
}

// ── Category Datalists ────────────────────────────────────────

async function rebuildCategoryLists() {
    try {
        const response = await fetch('/api/all_categories');
        if (!response.ok) {
            throw new Error('Failed to fetch all categories');
        }
        const categories = (await response.json())
            .slice()
            .sort((a, b) => String(a).localeCompare(String(b), undefined, { sensitivity: 'base' }));
        const ids = ['categoryList', 'modalCategoryList'];

        ids.forEach(id => {
            const dl = document.getElementById(id);
            dl.innerHTML = '';
            categories.forEach(cat => {
                const opt = document.createElement('option');
                opt.value = cat;
                dl.appendChild(opt);
            });
        });
    } catch (error) {
        console.error("Error rebuilding category lists:", error);
        // Fallback or display error state if necessary
    }
}

// ── Param list (Language / Country) ──────────────────────────

function fetchParamList(category) {
    fetch(`api/paramlist?category=${encodeURIComponent(category)}`)
        .then(r => r.json())
        .then(data => {
            // Country order (priority_countries first, then alphabetical) is provided by the backend.
            const items = (category === 'country')
                ? data
                : data.slice().sort((a, b) =>
                    String(a.displayname || a.name).localeCompare(
                        String(b.displayname || b.name),
                        undefined,
                        { sensitivity: 'base' }
                    )
                );
            const dl = document.getElementById('listLangOrCountry');
            dl.innerHTML = '';
            items.forEach(item => {
                const opt = document.createElement('option');
                opt.value = item.name;
                dl.appendChild(opt);
            });
        })
        .catch(console.error);
}

// ── Audio Player ──────────────────────────────────────────────

function initPlayer() {
    const audio = document.getElementById('audioPlayer');
    const stopBtn = document.getElementById('playerStopBtn');

    stopBtn.addEventListener('click', stopPlayback);

    audio.addEventListener('pause', () => {
        syncPlayButtons();
    });

    audio.addEventListener('play', () => {
        syncPlayButtons();
    });

    audio.addEventListener('ended', () => {
        stopPlayback();
    });

    audio.addEventListener('error', () => {
        if (currentStreamUrl) {
            showToast('Stream playback failed in browser', 'error');
            stopPlayback();
        }
    });
}

function isHttpUrl(url) {
    return typeof url === 'string' && /^https?:\/\//i.test(url.trim());
}

function togglePlayStation(station) {
    const audio = document.getElementById('audioPlayer');
    const playerBar = document.getElementById('playerBar');
    const nameEl = document.getElementById('playerStationName');
    const url = resolveUrl(station?.url || '');

    if (!isHttpUrl(url)) {
        showToast('Invalid stream URL', 'error');
        return;
    }

    if (currentStreamUrl === url && !audio.paused) {
        stopPlayback();
        return;
    }

    currentStreamUrl = url;
    nameEl.textContent = station.name || 'Playing stream';
    nameEl.title = station.name || '';
    playerBar.hidden = false;
    document.getElementById('btnSettings').hidden = true;

    audio.src = url;
    audio.play()
        .then(() => {
            syncPlayButtons();
        })
        .catch(() => {
            showToast('Could not play stream in browser', 'error');
            stopPlayback();
        });
    syncPlayButtons();
}

function stopPlayback() {
    const audio = document.getElementById('audioPlayer');
    const playerBar = document.getElementById('playerBar');

    currentStreamUrl = '';
    audio.pause();
    audio.removeAttribute('src');
    audio.load();
    playerBar.hidden = true;
    document.getElementById('btnSettings').hidden = false;
    syncPlayButtons();
}

function syncPlayButtons() {
    const audio = document.getElementById('audioPlayer');
    const isPlaying = Boolean(currentStreamUrl) && !audio.paused;

    document.querySelectorAll('.btn-play').forEach(btn => {
        const active = isPlaying && btn.dataset.streamUrl === currentStreamUrl;
        btn.classList.toggle('is-playing', active);
        btn.textContent = active ? '⏹' : '▶';
        btn.title = active ? 'Stop playback' : 'Play station';
        const card = btn.closest('.station-card');
        if (card) card.classList.toggle('is-playing', active);
    });
}

// ── Helpers ───────────────────────────────────────────────────

function stationIcon(iconUrl) {
    if (iconUrl) {
        return `<img class="station-card-icon" src="${escHtml(iconUrl)}" alt="" loading="lazy"
                     onerror="this.outerHTML='<div class=&quot;station-card-icon-placeholder&quot;>📻</div>'">`;
    }
    return `<div class="station-card-icon-placeholder">📻</div>`;
}

function emptyState(text) {
    const li = document.createElement('li');
    li.innerHTML = `<div class="empty-state">
        <span class="empty-icon">📭</span>
        <span class="empty-text">${escHtml(text)}</span>
    </div>`;
    return li;
}

function setListLoading(listId) {
    const list = document.getElementById(listId);
    list.innerHTML = `<li class="loading-state"><span class="spinner"></span> Loading…</li>`;
}

function setListError(listId, msg) {
    const list = document.getElementById(listId);
    list.innerHTML = `<li class="empty-state">
        <span class="empty-icon">⚠️</span>
        <span class="empty-text">${escHtml(msg)}</span>
    </li>`;
}

function updateCount(id, visible, total) {
    const el = document.getElementById(id);
    if (el) el.textContent = visible === total ? total : `${visible}/${total}`;
}

function escHtml(str) {
    if (!str) return '';
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

let toastTimer = null;
function showToast(msg, type = 'info') {
    const el = document.getElementById('toast');
    el.textContent = msg;
    el.className = `toast show ${type}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.classList.remove('show'); }, 2800);
}
