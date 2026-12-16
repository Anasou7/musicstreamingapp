const $ = (id) => document.getElementById(id);

const NOTE_SVG = `<svg class="note" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3" fill="currentColor"/><circle cx="18" cy="16" r="3" fill="currentColor"/></svg>`;
const PLAY_SVG = `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.14v13.72a1 1 0 0 0 1.5.86l11-6.86a1 1 0 0 0 0-1.72l-11-6.86A1 1 0 0 0 8 5.14z"/></svg>`;
const PAUSE_SVG = `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>`;
const VOLUME_SVG = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H2v6h4l5 4V5z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg>`;
const MUTED_SVG = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H2v6h4l5 4V5z" fill="currentColor"/><path d="m16 9 6 6"/><path d="m22 9-6 6"/></svg>`;

const PALETTES = [
  ['#1ed760', '#0a5c2d'],
  ['#8e44ad', '#341f4f'],
  ['#e67e22', '#6b3410'],
  ['#2980b9', '#123a5c'],
  ['#e84393', '#5c1738'],
  ['#f1c40f', '#6b5605'],
  ['#16a085', '#0b3d34'],
  ['#e74c3c', '#5e1c16'],
];

const state = {
  username: null,
  tracks: [],
  view: 'home',
  search: '',
  currentIndex: -1,
  isPlaying: false,
  shuffle: false,
  repeat: false,
  volume: 0.8,
};

const audio = new Audio();
audio.preload = 'auto';

let toastTimer = null;

function paletteFor(index) {
  return PALETTES[Math.abs(index) % PALETTES.length];
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[ch]));
}

async function requestJSON(url, options = {}) {
  const response = await fetch(url, { credentials: 'same-origin', ...options });
  let data = null;
  try {
    data = await response.json();
  } catch (e) {
    data = null;
  }
  return { ok: response.ok, status: response.status, data };
}

function showToast(message) {
  const el = $('toast');
  el.textContent = message;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3500);
}

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

function formatTime(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00';
  const total = Math.floor(seconds);
  const minutes = Math.floor(total / 60);
  const secs = total % 60;
  return `${minutes}:${String(secs).padStart(2, '0')}`;
}

function setRangeFill(el, percent) {
  el.style.setProperty('--fill', `${Math.max(0, Math.min(100, percent))}%`);
}

function setCover(el, index) {
  if (index === null || index < 0) {
    el.style.background = 'linear-gradient(135deg, #333, #1a1a1a)';
  } else {
    const [c1, c2] = paletteFor(index);
    el.style.background = `linear-gradient(135deg, ${c1}, ${c2})`;
  }
  el.innerHTML = NOTE_SVG;
}

/* ============ Rendering ============ */

function filteredTracks() {
  const query = state.search.trim().toLowerCase();
  const indexed = state.tracks.map((track, index) => ({ ...track, index }));
  if (!query) return indexed;
  return indexed.filter((track) =>
    track.title.toLowerCase().includes(query) || track.file.toLowerCase().includes(query)
  );
}

function syncNav() {
  document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.view === state.view);
  });
}

function updateHero() {
  const query = state.search.trim();
  if (state.view === 'home') {
    $('hero-eyebrow').textContent = 'HOME';
    $('view-title').textContent = greeting();
    $('view-sub').textContent = `Welcome back, ${state.username || ''}. Your local library is ready to stream.`;
    $('shelf-title').textContent = 'Your tracks';
  } else {
    $('hero-eyebrow').textContent = 'SEARCH';
    $('view-title').textContent = query ? `Results for “${query}”` : 'Search your library';
    $('view-sub').textContent = 'Find something to play from your local library.';
    $('shelf-title').textContent = query ? 'Search results' : 'Browse all';
  }
}

function updateEmptyState(visibleCount) {
  const empty = $('empty-state');
  if (visibleCount > 0) {
    empty.classList.add('hidden');
    return;
  }
  empty.classList.remove('hidden');
  if (state.tracks.length === 0) {
    $('empty-title').textContent = 'Your library is empty';
    $('empty-text').textContent = 'Add WAV files to the v1/media folder, then reload the page.';
  } else {
    $('empty-title').textContent = 'No tracks found';
    $('empty-text').textContent = 'Try a different search term.';
  }
}

function renderTracks() {
  const list = filteredTracks();
  $('track-count').textContent = `${list.length} ${list.length === 1 ? 'track' : 'tracks'}`;
  updateEmptyState(list.length);
  $('track-grid').innerHTML = list.map((track) => {
    const [c1, c2] = paletteFor(track.index);
    const active = track.index === state.currentIndex;
    const playing = active && state.isPlaying;
    const icon = playing ? PAUSE_SVG : PLAY_SVG;
    const action = playing ? 'Pause' : 'Play';
    return `<article class="card ${active ? 'active' : ''}" data-index="${track.index}" role="button" tabindex="0" aria-label="${action} ${escapeHtml(track.title)}">
      <div class="cover" style="background: linear-gradient(135deg, ${c1}, ${c2})">
        ${NOTE_SVG}
        <button class="card-play" type="button" tabindex="-1" aria-label="${action} ${escapeHtml(track.title)}">${icon}</button>
      </div>
      <div class="card-title">${escapeHtml(track.title)}</div>
      <div class="card-sub">${escapeHtml(track.artist || 'MusicStream')} · WAV</div>
    </article>`;
  }).join('');
}

function renderLibrary() {
  $('library-count').textContent = String(state.tracks.length);
  const list = $('sidebar-library');
  if (!state.tracks.length) {
    list.innerHTML = '<li class="lib-empty">No tracks yet</li>';
    return;
  }
  list.innerHTML = state.tracks.map((track, index) => {
    const [c1, c2] = paletteFor(index);
    const active = index === state.currentIndex;
    const eq = active && state.isPlaying
      ? '<span class="eq" aria-hidden="true"><i></i><i></i><i></i></span>'
      : '';
    return `<li><button class="lib-track ${active ? 'active' : ''}" type="button" data-index="${index}">
      <span class="lib-cover" style="background: linear-gradient(135deg, ${c1}, ${c2})">${NOTE_SVG}</span>
      <span class="lib-info">
        <span class="lib-title">${escapeHtml(track.title)}</span>
        <span class="lib-sub">WAV · Local</span>
      </span>
      ${eq}
    </button></li>`;
  }).join('');
}

/* ============ Playback ============ */

function syncPlaybackUI() {
  const btn = $('play-btn');
  btn.innerHTML = state.isPlaying ? PAUSE_SVG : PLAY_SVG;
  btn.title = state.isPlaying ? 'Pause' : 'Play';
  btn.setAttribute('aria-label', state.isPlaying ? 'Pause' : 'Play');
}

function updateNowPlaying() {
  const track = state.tracks[state.currentIndex];
  if (!track) return;
  $('player-title').textContent = track.title;
  $('player-artist').textContent = `${track.artist || 'MusicStream'} · WAV`;
  setCover($('player-cover'), state.currentIndex);
}

function resetPlayerUI() {
  $('player-title').textContent = 'Nothing playing';
  $('player-artist').textContent = 'Select a track to start streaming';
  setCover($('player-cover'), null);
  updateProgress();
  syncPlaybackUI();
}

function updateProgress() {
  const duration = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
  const current = audio.currentTime || 0;
  $('current-time').textContent = formatTime(current);
  $('duration').textContent = formatTime(duration);
  const fraction = duration > 0 ? Math.min(1, current / duration) : 0;
  $('progress').value = String(Math.round(fraction * 1000));
  setRangeFill($('progress'), fraction * 100);
}

function updateVolumeUI() {
  const value = Number($('volume').value);
  setRangeFill($('volume'), value);
  $('mute-btn').innerHTML = audio.muted || value === 0 ? MUTED_SVG : VOLUME_SVG;
  $('mute-btn').title = audio.muted ? 'Unmute' : 'Mute';
  $('mute-btn').setAttribute('aria-label', audio.muted ? 'Unmute' : 'Mute');
}

function playTrack(index) {
  const track = state.tracks[index];
  if (!track) return;
  state.currentIndex = index;
  audio.src = `/api/stream/${encodeURIComponent(track.file)}`;
  audio.volume = state.volume;
  updateNowPlaying();
  updateProgress();
  renderTracks();
  renderLibrary();
  const promise = audio.play();
  if (promise && promise.catch) {
    promise.catch((err) => {
      if (err && err.name === 'AbortError') return;
      showToast('Could not play this track. Is the audio server running?');
      state.isPlaying = false;
      syncPlaybackUI();
      renderTracks();
      renderLibrary();
    });
  }
}

function togglePlay() {
  if (state.currentIndex === -1) {
    if (state.tracks.length) playTrack(0);
    return;
  }
  if (audio.paused) {
    const promise = audio.play();
    if (promise && promise.catch) {
      promise.catch((err) => {
        if (err && err.name !== 'AbortError') showToast('Could not resume playback.');
      });
    }
  } else {
    audio.pause();
  }
}

function nextTrack(auto = false) {
  if (!state.tracks.length) return;
  if (state.shuffle && state.tracks.length > 1) {
    let next = state.currentIndex;
    while (next === state.currentIndex) {
      next = Math.floor(Math.random() * state.tracks.length);
    }
    playTrack(next);
    return;
  }
  const next = state.currentIndex + 1;
  if (next < state.tracks.length) {
    playTrack(next);
    return;
  }
  if (auto && !state.repeat) {
    audio.pause();
    audio.currentTime = 0;
    state.isPlaying = false;
    updateProgress();
    syncPlaybackUI();
    renderTracks();
    renderLibrary();
    return;
  }
  playTrack(0);
}

function prevTrack() {
  if (!state.tracks.length) return;
  if (state.currentIndex === -1) {
    playTrack(0);
    return;
  }
  if (audio.currentTime > 3) {
    audio.currentTime = 0;
    return;
  }
  if (state.shuffle && state.tracks.length > 1) {
    let prev = state.currentIndex;
    while (prev === state.currentIndex) {
      prev = Math.floor(Math.random() * state.tracks.length);
    }
    playTrack(prev);
    return;
  }
  const prev = state.currentIndex - 1;
  playTrack(prev >= 0 ? prev : state.tracks.length - 1);
}

/* ============ Views ============ */

function activateView(view) {
  state.view = view;
  if (view === 'home') {
    state.search = '';
    $('search-input').value = '';
  }
  syncNav();
  updateHero();
  renderTracks();
  if (view === 'search') $('search-input').focus();
}

async function loadTracks() {
  try {
    const res = await requestJSON('/api/tracks');
    if (res.status === 401) {
      showLogin();
      return;
    }
    if (!res.ok || !res.data || !res.data.ok) {
      showToast((res.data && res.data.error) || 'Failed to load tracks.');
      return;
    }
    state.tracks = res.data.tracks || [];
    renderTracks();
    renderLibrary();
  } catch (err) {
    showToast('Network error while loading tracks.');
  }
}

async function showApp(username) {
  state.username = username;
  $('login-view').classList.add('hidden');
  $('app-view').classList.remove('hidden');
  $('topbar-user').textContent = username;
  $('sidebar-user').textContent = username;
  $('user-avatar').textContent = (username.charAt(0) || 'U').toUpperCase();
  state.view = 'home';
  state.search = '';
  $('search-input').value = '';
  syncNav();
  updateHero();
  renderLibrary();
  await loadTracks();
}

function showLogin() {
  audio.pause();
  audio.removeAttribute('src');
  try {
    audio.load();
  } catch (e) {
    /* ignore */
  }
  state.username = null;
  state.tracks = [];
  state.currentIndex = -1;
  state.isPlaying = false;
  state.search = '';
  state.view = 'home';
  state.shuffle = false;
  state.repeat = false;

  $('app-view').classList.add('hidden');
  $('login-view').classList.remove('hidden');
  $('login-password').value = '';
  $('login-error').textContent = '';
  $('login-username').value = '';
  $('track-grid').innerHTML = '';
  $('sidebar-library').innerHTML = '';
  $('library-count').textContent = '0';
  $('shuffle-btn').classList.remove('active');
  $('repeat-btn').classList.remove('active');
  $('shuffle-btn').setAttribute('aria-pressed', 'false');
  $('repeat-btn').setAttribute('aria-pressed', 'false');
  resetPlayerUI();
  setTimeout(() => $('login-username').focus(), 50);
}

/* ============ Events ============ */

$('login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const username = $('login-username').value.trim();
  const password = $('login-password').value;
  const errorEl = $('login-error');
  errorEl.textContent = '';

  if (!username || !password) {
    errorEl.textContent = 'Please enter your username and password.';
    return;
  }

  const button = $('login-btn');
  button.disabled = true;
  button.textContent = 'Logging in…';
  try {
    const res = await requestJSON('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok || !res.data || !res.data.ok) {
      errorEl.textContent = (res.data && res.data.error) || 'Unable to log in.';
      return;
    }
    $('login-password').value = '';
    await showApp(res.data.username);
  } catch (err) {
    errorEl.textContent = 'Network error. Is the web server running?';
  } finally {
    button.disabled = false;
    button.textContent = 'Log in';
  }
});

document.querySelectorAll('.demo-accounts button').forEach((button) => {
  button.addEventListener('click', () => {
    $('login-username').value = button.dataset.user;
    $('login-password').value = button.dataset.pass;
    $('login-error').textContent = '';
    $('login-btn').focus();
  });
});

document.querySelectorAll('.nav-item').forEach((button) => {
  button.addEventListener('click', () => activateView(button.dataset.view));
});

$('search-input').addEventListener('input', (event) => {
  state.search = event.target.value;
  if (state.search.trim() && state.view !== 'search') {
    state.view = 'search';
    syncNav();
  }
  updateHero();
  renderTracks();
});

$('track-grid').addEventListener('click', (event) => {
  const card = event.target.closest('.card');
  if (!card) return;
  const index = Number(card.dataset.index);
  if (index === state.currentIndex) togglePlay();
  else playTrack(index);
});

$('track-grid').addEventListener('keydown', (event) => {
  if (event.key !== 'Enter' && event.key !== ' ') return;
  if (event.target.closest('button')) return;
  const card = event.target.closest('.card');
  if (!card) return;
  event.preventDefault();
  const index = Number(card.dataset.index);
  if (index === state.currentIndex) togglePlay();
  else playTrack(index);
});

$('sidebar-library').addEventListener('click', (event) => {
  const button = event.target.closest('.lib-track');
  if (!button) return;
  const index = Number(button.dataset.index);
  if (index === state.currentIndex) togglePlay();
  else playTrack(index);
});

$('play-btn').addEventListener('click', togglePlay);
$('prev-btn').addEventListener('click', prevTrack);
$('next-btn').addEventListener('click', () => nextTrack(false));

$('shuffle-btn').addEventListener('click', () => {
  state.shuffle = !state.shuffle;
  $('shuffle-btn').classList.toggle('active', state.shuffle);
  $('shuffle-btn').setAttribute('aria-pressed', String(state.shuffle));
});

$('repeat-btn').addEventListener('click', () => {
  state.repeat = !state.repeat;
  $('repeat-btn').classList.toggle('active', state.repeat);
  $('repeat-btn').setAttribute('aria-pressed', String(state.repeat));
});

$('mute-btn').addEventListener('click', () => {
  audio.muted = !audio.muted;
  updateVolumeUI();
});

$('volume').addEventListener('input', (event) => {
  const value = Number(event.target.value);
  state.volume = value / 100;
  audio.volume = state.volume;
  if (value > 0) audio.muted = false;
  updateVolumeUI();
});

$('progress').addEventListener('input', (event) => {
  const duration = audio.duration;
  if (!Number.isFinite(duration) || duration <= 0) return;
  const fraction = Number(event.target.value) / 1000;
  audio.currentTime = fraction * duration;
  setRangeFill($('progress'), fraction * 100);
  $('current-time').textContent = formatTime(audio.currentTime);
});

$('logout-btn').addEventListener('click', async () => {
  try {
    await requestJSON('/api/logout', { method: 'POST' });
  } catch (e) {
    /* ignore */
  }
  showLogin();
});

audio.addEventListener('play', () => {
  state.isPlaying = true;
  syncPlaybackUI();
  renderTracks();
  renderLibrary();
});

audio.addEventListener('pause', () => {
  state.isPlaying = false;
  syncPlaybackUI();
  renderTracks();
  renderLibrary();
});

audio.addEventListener('ended', () => nextTrack(true));
audio.addEventListener('timeupdate', updateProgress);
audio.addEventListener('loadedmetadata', updateProgress);
audio.addEventListener('durationchange', updateProgress);

audio.addEventListener('error', () => {
  if (!audio.getAttribute('src')) return;
  showToast('Playback error. Make sure the audio server is running and you are logged in.');
});

document.addEventListener('keydown', (event) => {
  if (event.code !== 'Space' || !state.username) return;
  const tag = document.activeElement && document.activeElement.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'BUTTON') return;
  event.preventDefault();
  togglePlay();
});

/* ============ Init ============ */

async function init() {
  audio.volume = state.volume;
  $('volume').value = String(Math.round(state.volume * 100));
  updateVolumeUI();
  updateProgress();
  syncPlaybackUI();

  try {
    const res = await requestJSON('/api/me');
    if (res.ok && res.data && res.data.ok) {
      await showApp(res.data.username);
    } else {
      showLogin();
    }
  } catch (err) {
    showLogin();
  }
}

init();
