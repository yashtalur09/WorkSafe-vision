(() => {
  const byId = (id) => document.getElementById(id);

  function setAudioSrcWithLang(audioEl, langSelectEl) {
    if (!audioEl) return;
    const lang = langSelectEl ? (langSelectEl.value || 'en') : 'en';

    const sourceEl = audioEl.querySelector('source');
    const raw = sourceEl?.getAttribute('src') || audioEl.getAttribute('src') || '';
    if (!raw) return;

    // Replace or append lang=...
    let base = raw;
    if (/[?&]lang=/.test(base)) {
      base = base.replace(/([?&])lang=[^&]+/, '$1lang=' + encodeURIComponent(lang));
    } else {
      base = `${base}${base.includes('?') ? '&' : '?'}lang=${encodeURIComponent(lang)}`;
    }

    // Keep the <source> tag in sync so using native audio controls also works.
    if (sourceEl) sourceEl.setAttribute('src', base);

    // Bust caches on the actual audio element src.
    audioEl.src = `${base}${base.includes('?') ? '&' : '?'}ts=${Date.now()}`;
    audioEl.load();
  }

  // Voice (image/video pages)
  const playVoiceBtn = byId('playVoiceBtn');
  const voiceAudio = byId('voiceAudio');
  const voiceLang = byId('voiceLang');
  if (playVoiceBtn && voiceAudio) {
    playVoiceBtn.addEventListener('click', async () => {
      try {
        voiceAudio.pause();
        voiceAudio.currentTime = 0;
        // Reload src to ensure fresh content and avoid stale caches.
        setAudioSrcWithLang(voiceAudio, voiceLang);
        await voiceAudio.play();
      } catch {
        // ignore
      }
    });

    if (voiceLang) {
      voiceLang.addEventListener('change', () => {
        try {
          voiceAudio.pause();
          voiceAudio.currentTime = 0;
        } catch {
          // ignore
        }
        setAudioSrcWithLang(voiceAudio, voiceLang);
      });
    }

    // If playback fails (e.g., translation model missing), show a helpful hint.
    voiceAudio.addEventListener('error', () => {
      // Avoid spamming alerts in live polling or repeated clicks; only for the explicit image/video player.
      // eslint-disable-next-line no-alert
      alert('Voice audio failed to load. If you selected Hindi, ensure the offline English→Hindi translation model is installed in models/translate/.');
    }, { once: true });
  }

  // Video loader
  const videoForm = byId('videoForm');
  const loader = byId('loader');
  if (videoForm && loader) {
    videoForm.addEventListener('submit', () => {
      loader.hidden = false;
    });
  }

  // Live controls
  const startBtn = byId('startCam');
  const stopBtn = byId('stopCam');
  const feed = byId('liveFeed');
  const pill = byId('livePill');
  const statusBox = byId('liveStatus');
  const workersBox = byId('liveWorkers');
  const liveVoiceAudio = byId('liveVoiceAudio');
  const playLiveVoiceBtn = byId('playLiveVoiceBtn');
  const liveVoiceLang = byId('liveVoiceLang');

  let pollTimer = null;
  let lastSpokenLabel = 'Safe';

  async function playLiveVoice(overallLabel) {
    if (!liveVoiceAudio) return;
    const label = overallLabel || '—';
    if (label !== 'Warning' && label !== 'Critical') return;

    try {
      // Prevent overlap: stop any current audio first.
      liveVoiceAudio.pause();
      liveVoiceAudio.currentTime = 0;

      const lang = liveVoiceLang ? (liveVoiceLang.value || 'en') : 'en';
      liveVoiceAudio.src = `/voice/instruction?mode=live&lang=${encodeURIComponent(lang)}&ts=${Date.now()}`;
      await liveVoiceAudio.play();
    } catch {
      // ignore autoplay/play errors
    }
  }

  async function pollStatus() {
    if (!pill || !statusBox) return;
    try {
      const res = await fetch('/live/status', { cache: 'no-store' });
      const data = await res.json();
      const label = data.label || '—';
      pill.textContent = `Status: ${label}`;
      pill.classList.remove('pill--ok', 'pill--danger');
      statusBox.classList.remove('alert--ok', 'alert--danger');

      // reset warning styles
      pill.classList.remove('pill--warn');
      statusBox.classList.remove('alert--warn');

      if (data.running) {
        if (label === 'Critical') {
          pill.classList.add('pill--danger');
          statusBox.classList.add('alert--danger');
          statusBox.textContent = (data.incident_explanation && data.incident_explanation.length)
            ? `Critical: ${data.incident_explanation}`
            : 'Critical: possible emergency (fallen/unsafe).';
        } else if (label === 'Warning') {
          pill.classList.add('pill--warn');
          statusBox.classList.add('alert--warn');
          statusBox.textContent = (data.incident_explanation && data.incident_explanation.length)
            ? `Warning: ${data.incident_explanation}`
            : 'Warning: PPE missing or risky posture detected.';
        } else {
          pill.classList.add('pill--ok');
          statusBox.classList.add('alert--ok');
          statusBox.textContent = 'Safe: no PPE violations / risky posture detected.';
        }

        // Auto-speak only when transitioning into Critical (avoid per-frame repetition).
        // Warning remains manual via the Play button.
        if (label === 'Critical' && label !== lastSpokenLabel) {
          lastSpokenLabel = label;
          playLiveVoice(label);
        }
        if (label === 'Safe') {
          lastSpokenLabel = 'Safe';
        }
      } else {
        statusBox.textContent = 'Camera stopped.';
        lastSpokenLabel = 'Safe';
      }

      if (workersBox) {
        const workers = Array.isArray(data.workers) ? data.workers : [];
        if (workers.length === 0) {
          workersBox.innerHTML = '<div class="muted">No workers detected.</div>';
        } else {
          workersBox.innerHTML = workers
            .map((w) => {
              const st = w.status || 'Safe';
              const badge = st === 'Critical' ? 'badge--danger' : st === 'Warning' ? 'badge--warn' : 'badge--ok';
              const missing = (w.missing && w.missing.length) ? w.missing.join(', ') : 'None';
              const posture = w.posture || 'Unknown';
              return `
                <div class="worker">
                  <div class="worker__top">
                    <div class="worker__title">Worker ${w.id}</div>
                    <div class="badge ${badge}">${st}</div>
                  </div>
                  <div class="worker__row"><span class="muted">Posture</span><span>${posture}</span></div>
                  <div class="worker__row"><span class="muted">Missing PPE</span><span>${missing}</span></div>
                </div>
              `;
            })
            .join('');
        }
      }
    } catch {
      // ignore
    }
  }

  async function startCamera() {
    if (!feed) return;
    const res = await fetch('/live/start', { method: 'POST' });
    const data = await res.json();
    if (!data.running) {
      alert('Could not start camera. Is it already in use?');
      return;
    }
    // Bust cache so refresh doesn't keep stale connection
    feed.src = `/live/stream?ts=${Date.now()}`;
    await pollStatus();
    if (!pollTimer) pollTimer = window.setInterval(pollStatus, 500);
  }

  async function stopCamera() {
    await fetch('/live/stop', { method: 'POST' });
    if (feed) feed.src = '';
    await pollStatus();
    if (pollTimer) {
      window.clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  if (startBtn) startBtn.addEventListener('click', startCamera);
  if (stopBtn) stopBtn.addEventListener('click', stopCamera);
  if (playLiveVoiceBtn) playLiveVoiceBtn.addEventListener('click', () => playLiveVoice(lastSpokenLabel));

  // If on live page, load initial status
  if (pill || statusBox) {
    pollStatus();
  }
})();
