'use strict';

(() => {
  const tokenMeta = document.querySelector('meta[name="studio-token"]');
  const CSRF_TOKEN = tokenMeta ? tokenMeta.getAttribute('content') : '';

  const state = {
    view: 'library',
    episodes: [],
    currentEpisodeId: null,
    episodeDetail: null,
    epTab: 'overview',
    job: { status: 'idle', logs: [] },
    checks: null,
    insights: null,
    audio: null,
    audioFilter: 'all',
    audioQuery: '',
    system: null,
    ultron: null,
    ultronOpen: true,
    newMode: 'ready-made',
    activeAudioUrl: '',
    activeAudioLabel: '',
  };

  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else if (k === 'dataset') Object.assign(node.dataset, v);
      else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
      else if (k === 'value') node.value = v;
      else if (v === true) node.setAttribute(k, '');
      else node.setAttribute(k, String(v));
    }
    for (const ch of children.flat()) {
      if (ch == null || ch === false) continue;
      node.appendChild(typeof ch === 'string' || typeof ch === 'number' ? document.createTextNode(String(ch)) : ch);
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function toast(message, kind = '') {
    const host = document.getElementById('toast-host');
    const item = el('div', { class: `toast ${kind}`, text: message });
    host.appendChild(item);
    setTimeout(() => item.remove(), 3600);
  }

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (options.method && options.method !== 'GET') {
      headers['X-Studio-Token'] = CSRF_TOKEN;
      headers['Content-Type'] = 'application/json';
    }
    const resp = await fetch(path, { ...options, headers });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || `Request failed (${resp.status})`);
    return data;
  }

  function currentSessionId() {
    return state.view === 'episode' && state.currentEpisodeId ? `ep-${state.currentEpisodeId}` : 'studio';
  }

  function episodeDotClass(ep) {
    if (ep.waiting_questions && ep.waiting_questions.length) return 'warn';
    if (ep.artifacts && ep.artifacts['upload/film.mp4']) return 'ready';
    return 'progress';
  }

  function stageData(ep) {
    const a = ep.artifacts || {};
    const voiceDone = Boolean(a['voice/voice.wav'] && (!ep.lines || ep.recorded_lines >= ep.lines));
    const voicePartial = !voiceDone && ep.recorded_lines > 0;
    return [
      ['Script', a['script.md'] && a['script.json'] ? 'done' : a['script.md'] ? 'partial' : ''],
      ['Voice', voiceDone ? 'done' : voicePartial ? 'partial' : ''],
      ['Visuals', a['scenes.js'] && a['picture.mp4'] ? 'done' : a['scenes.js'] ? 'partial' : ''],
      ['Mix', a['sample.mp4'] ? 'done' : a['sound.json'] ? 'partial' : ''],
      ['QC', a['sample.mp4'] && a['upload/film.mp4'] ? 'done' : ''],
      ['Upload', a['upload/film.mp4'] ? 'done' : ''],
    ];
  }

  function renderRail() {
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.view === state.view && state.view !== 'episode');
    });
    const host = document.getElementById('rail-episodes');
    clear(host);
    for (const ep of state.episodes) {
      host.appendChild(
        el(
          'button',
          {
            type: 'button',
            class: `rail-ep-btn ${state.view === 'episode' && state.currentEpisodeId === ep.id ? 'active' : ''}`,
            onClick: () => openEpisode(ep.id),
          },
          el('span', { class: `dot ${episodeDotClass(ep)}` }),
          el('span', { class: 'rail-ep-name', text: ep.id }),
        ),
      );
    }
  }

  function renderTopbar() {
    const left = document.getElementById('topbar-left');
    clear(left);
    if (state.view === 'episode' && state.currentEpisodeId) {
      const title = state.episodeDetail?.status?.title || state.currentEpisodeId;
      left.appendChild(
        el(
          'div',
          { class: 'breadcrumb' },
          el('button', { type: 'button', class: 'crumb-link', text: 'Episodes', onClick: () => switchView('library') }),
          el('span', { text: '/' }),
          el('strong', { text: title }),
        ),
      );
    } else {
      const labels = { library: 'Episodes', audio: 'Sound Library', system: 'System & Setup' };
      left.appendChild(el('div', { class: 'breadcrumb' }, el('strong', { text: labels[state.view] || 'Studio' })));
    }
    const chip = document.getElementById('topbar-job-chip');
    if (state.job && state.job.status === 'running') {
      chip.classList.remove('hidden');
      chip.textContent = `Running: ${state.job.action} (${state.job.episode})`;
    } else {
      chip.classList.add('hidden');
    }
    const toggleBtn = document.getElementById('btn-toggle-ultron');
    toggleBtn.setAttribute('aria-expanded', state.ultronOpen ? 'true' : 'false');
    document.getElementById('app-shell').classList.toggle('ultron-collapsed', !state.ultronOpen);
  }

  function showActiveView() {
    for (const v of ['library', 'episode', 'audio', 'system']) {
      document.getElementById(`view-${v}`).classList.toggle('hidden', state.view !== v);
    }
    renderRail();
    renderTopbar();
  }

  /* ---------- Episodes Library ---------- */
  function renderLibrary() {
    const host = document.getElementById('view-library');
    clear(host);
    const total = state.episodes.length;
    const readyCount = state.episodes.filter(e => e.artifacts?.['upload/film.mp4']).length;
    const waitingCount = state.episodes.filter(e => e.waiting_questions?.length).length;
    const totalWords = state.episodes.reduce((acc, e) => acc + (e.words || 0), 0);

    host.appendChild(
      el(
        'div',
        { class: 'page-head' },
        el(
          'div',
          {},
          el('h1', { text: 'Your documentaries' }),
          el('p', { text: 'Everything runs directly on your laptop with zero GitHub Actions minutes used. Pick a film to continue, or start a new one.' }),
        ),
        el('button', { type: 'button', class: 'btn btn-primary', text: '+ New Film', onClick: openNewFilmModal }),
      ),
    );

    if (state.job && state.job.status === 'running') {
      host.appendChild(
        el(
          'div',
          { class: 'alert alert-ok', style: 'margin-bottom:16px;display:flex;justify-content:space-between;align-items:center;gap:12px;' },
          el('span', { text: `In progress: ${state.job.action} on ${state.job.episode}. Only one heavy job runs at a time to keep your laptop responsive.` }),
          el('button', { type: 'button', class: 'btn btn-danger btn-sm', text: 'Stop safely', onClick: stopJob }),
        ),
      );
    }

    host.appendChild(
      el(
        'div',
        { class: 'summary-row' },
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: String(total) }), el('div', { class: 'stat-label', text: 'Total films' })),
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: String(readyCount) }), el('div', { class: 'stat-label', text: 'Ready to upload' })),
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: String(waitingCount) }), el('div', { class: 'stat-label', text: 'Waiting for answers' })),
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: totalWords.toLocaleString() }), el('div', { class: 'stat-label', text: 'Scripted words' })),
      ),
    );

    if (!state.episodes.length) {
      host.appendChild(
        el(
          'div',
          { class: 'panel' },
          el('h3', { text: 'No episodes yet' }),
          el('p', { class: 'soft', text: 'Click "+ New Film" to paste a finished script or write one automatically from a topic.' }),
        ),
      );
      return;
    }

    const grid = el('div', { class: 'episode-grid' });
    for (const ep of state.episodes) {
      const stages = stageData(ep);
      const badgeClass = ep.waiting_questions?.length ? 'badge-amber' : ep.artifacts?.['upload/film.mp4'] ? 'badge-sage' : 'badge-accent';
      const badgeText = ep.waiting_questions?.length ? 'Needs answer' : ep.artifacts?.['upload/film.mp4'] ? 'Upload ready' : ep.mode;
      grid.appendChild(
        el(
          'button',
          { type: 'button', class: 'ep-card', onClick: () => openEpisode(ep.id) },
          el(
            'div',
            { class: 'ep-card-top' },
            el(
              'div',
              {},
              el('div', { class: 'ep-card-id', text: ep.id }),
              el('div', { class: 'ep-card-title', text: ep.title || ep.id }),
            ),
            el('span', { class: `badge ${badgeClass}`, text: badgeText }),
          ),
          el(
            'div',
            { class: 'ep-stats' },
            el('span', { text: `${(ep.words || 0).toLocaleString()} words` }),
            el('span', { text: `${ep.recorded_lines || 0}/${ep.lines || 0} voice lines` }),
            ep.shots ? el('span', { text: `${ep.shots} shots` }) : null,
          ),
          el(
            'div',
            { class: 'stage-strip' },
            ...stages.map(([lbl, st]) =>
              el('div', { class: 'stage-seg' }, el('div', { class: `stage-bar ${st}` }), el('div', { class: 'stage-lbl', text: lbl })),
            ),
          ),
          el('div', { class: 'ep-next', text: `Next: ${ep.next_step}` }),
        ),
      );
    }
    host.appendChild(grid);
  }

  /* ---------- Episode Detail Studio ---------- */
  function renderEpisode() {
    const host = document.getElementById('view-episode');
    clear(host);
    const d = state.episodeDetail;
    if (!d) {
      host.appendChild(el('div', { class: 'panel muted', text: 'Loading episode…' }));
      return;
    }
    const ep = d.status;
    host.appendChild(
      el(
        'div',
        { class: 'page-head' },
        el(
          'div',
          {},
          el('div', { class: 'ep-card-id', text: `${ep.id} · ${ep.mode}` }),
          el('h1', { text: ep.title || ep.id }),
          el('p', { text: `Next step: ${ep.next_step}` }),
        ),
        el(
          'div',
          { class: 'action-row' },
          el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Run Checks', onClick: () => runChecks(ep.id) }),
          el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Ask Ultron to Review', onClick: () => quickUltron(`Review episode ${ep.id} with episode_insights and check_episode, and give me concrete improvement advice.`) }),
        ),
      ),
    );

    const stages = stageData(ep);
    host.appendChild(
      el(
        'div',
        { class: 'stage-strip', style: 'max-width:600px;margin-bottom:6px;' },
        ...stages.map(([lbl, st]) =>
          el('div', { class: 'stage-seg' }, el('div', { class: `stage-bar ${st}` }), el('div', { class: 'stage-lbl', text: lbl })),
        ),
      ),
    );

    const tabs = [
      ['overview', 'Overview & Run'],
      ['script', 'Script & Pronunciation'],
      ['sound', 'Storyboard & Sound'],
      ['review', 'Review & Upload'],
    ];
    host.appendChild(
      el(
        'div',
        { class: 'tab-bar', role: 'tablist' },
        ...tabs.map(([id, label]) =>
          el('button', {
            type: 'button',
            role: 'tab',
            class: `tab-btn ${state.epTab === id ? 'active' : ''}`,
            text: label,
            onClick: () => { state.epTab = id; renderEpisode(); },
          }),
        ),
      ),
    );

    if (state.epTab === 'overview') renderEpisodeOverview(host, d);
    else if (state.epTab === 'script') renderEpisodeScript(host, d);
    else if (state.epTab === 'sound') renderEpisodeSound(host, d);
    else if (state.epTab === 'review') renderEpisodeReview(host, d);
  }

  function renderEpisodeOverview(host, d) {
    const ep = d.status;
    const isRunning = state.job && state.job.status === 'running';
    const stillsInput = el('input', { type: 'text', class: 'input input-sm mono', placeholder: 'e.g. 1,5,12', value: '1,5,12', id: 'stills-spec-input', 'aria-label': 'Shot numbers for stills' });

    const wrap = el('div', { class: 'stack-md' });
    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el('div', { class: 'panel-head' }, el('h3', { text: 'Production pipeline' }), el('span', { class: 'tiny muted', text: 'One heavy job runs at a time on 16 GB RAM' })),
        el(
          'div',
          { class: 'action-row' },
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning, text: 'Split Lines', onClick: () => startJob({ action: 'lines', episode: ep.id }) }),
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning, text: 'Record Voice (Jett)', onClick: () => startJob({ action: 'run', episode: ep.id, until: 'voice' }) }),
          el('button', { type: 'button', class: 'btn btn-primary btn-sm', disabled: isRunning, text: 'Render & Mix Film', onClick: () => startJob({ action: 'run', episode: ep.id }) }),
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning, text: 'Quality Check', onClick: () => startJob({ action: 'qc', episode: ep.id }) }),
          el(
            'div',
            { class: 'stills-group' },
            stillsInput,
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', disabled: isRunning, text: 'Render Stills', onClick: () => startJob({ action: 'stills', episode: ep.id, stills: stillsInput.value }) }),
          ),
        ),
        isRunning
          ? el('div', { class: 'action-row' }, el('span', { class: 'badge badge-accent', text: `Running: ${state.job.action} (${state.job.episode})` }), el('button', { type: 'button', class: 'btn btn-danger btn-sm', text: 'Stop cleanly', onClick: stopJob }))
          : null,
        state.job && state.job.logs && state.job.logs.length
          ? el('pre', { class: 'log-box', id: 'job-log-box', text: state.job.logs.join('\n') })
          : el('p', { class: 'muted tiny', text: 'Live progress logs appear here when you run a step. Finished voice lines and rendered shots are always kept.' }),
      ),
    );

    if (d.waiting_questions && d.waiting_questions.length) {
      const qPanel = el('div', { class: 'panel stack-md' }, el('h3', { text: `Waiting questions (${d.waiting_questions.length})` }));
      for (const q of d.waiting_questions) {
        const replyArea = el('textarea', { class: 'input mono', rows: 4, placeholder: 'Paste the AI reply JSON here…' });
        qPanel.appendChild(
          el(
            'div',
            { class: 'alert alert-warn stack-sm' },
            el(
              'div',
              { class: 'panel-head', style: 'margin:0;' },
              el('strong', { text: q.name }),
              el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Copy prompt', onClick: () => navigator.clipboard.writeText(q.content).then(() => toast('Prompt copied', 'ok')) }),
            ),
            el('pre', { style: 'margin:0;max-height:140px;overflow:auto;font-size:11.5px;white-space:pre-wrap;', text: q.content }),
            replyArea,
            el('div', {}, el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Save Answer', onClick: () => saveAnswer(ep.id, q.stem, replyArea.value) })),
          ),
        );
      }
      wrap.appendChild(qPanel);
    }

    if (state.checks && state.checks.episode === ep.id) {
      const entries = Object.entries(state.checks.checks || {});
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el('h3', { text: 'Validator results' }),
          entries.length
            ? el(
                'div',
                { class: 'check-grid' },
                ...entries.map(([name, res]) =>
                  el(
                    'div',
                    { class: 'check-item' },
                    el('div', { style: 'display:flex;justify-content:space-between;align-items:center;' }, el('strong', { text: name }), el('span', { class: `badge ${res.ok ? 'badge-sage' : 'badge-brick'}`, text: res.ok ? 'Passed' : 'Issue' })),
                    el('pre', { text: res.output || '(no output)' }),
                  ),
                ),
              )
            : el('p', { class: 'muted tiny', text: 'No applicable checks yet for this episode.' }),
        ),
      );
    }

    if (d.grades_md) {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'Script grading log' }), el('pre', { class: 'check-item mono', style: 'margin:0;font-size:12px;white-space:pre-wrap;max-height:220px;overflow:auto;', text: d.grades_md })));
    }
    if (d.voice_report) {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'Voice naturalness report' }), el('pre', { class: 'check-item mono', style: 'margin:0;font-size:12px;white-space:pre-wrap;max-height:220px;overflow:auto;', text: d.voice_report })));
    }
    host.appendChild(wrap);
  }

  function renderEpisodeScript(host, d) {
    const ep = d.status;
    const editor = el('textarea', { class: 'input mono', rows: 18, value: d.script_md, id: 'script-editor' });
    const feedback = el('div', { class: 'hidden', id: 'script-feedback' });

    const wrap = el('div', { class: 'stack-md' });
    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'script.md' }), el('span', { class: 'tiny muted', text: `${ep.words} words · ${ep.chapters?.length || 0} chapters · Automatic backup created on every save` })),
          el(
            'div',
            { class: 'action-row' },
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Check Formatting', onClick: () => submitScript(ep.id, editor.value, true, feedback) }),
            el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Save Script', onClick: () => submitScript(ep.id, editor.value, false, feedback) }),
          ),
        ),
        editor,
        feedback,
      ),
    );

    const sayRows = Object.entries(d.say_json || {});
    const tableBody = el('tbody');
    function addSayRow(k = '', v = '') {
      const kIn = el('input', { type: 'text', class: 'input input-sm', value: k, placeholder: 'Written (e.g. Wirecard)' });
      const vIn = el('input', { type: 'text', class: 'input input-sm', value: v, placeholder: 'Spoken (e.g. Wire-card)' });
      const row = el(
        'tr',
        {},
        el('td', {}, kIn),
        el('td', {}, vIn),
        el('td', { style: 'width:40px;' }, el('button', { type: 'button', class: 'icon-btn', text: '×', title: 'Remove', onClick: () => row.remove() })),
      );
      tableBody.appendChild(row);
    }
    if (sayRows.length) sayRows.forEach(([k, v]) => addSayRow(k, v));
    else addSayRow();

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'Pronunciation overrides (say.json)' }), el('span', { class: 'tiny muted', text: 'Fix any name or acronym Jett mispronounces.' })),
          el(
            'div',
            { class: 'action-row' },
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: '+ Add row', onClick: () => addSayRow() }),
            el('button', {
              type: 'button',
              class: 'btn btn-primary btn-sm',
              text: 'Save Overrides',
              onClick: async () => {
                const payload = {};
                tableBody.querySelectorAll('tr').forEach(tr => {
                  const inputs = tr.querySelectorAll('input');
                  const k = inputs[0].value.trim();
                  const v = inputs[1].value.trim();
                  if (k && v) payload[k] = v;
                });
                try {
                  const res = await api(`/api/episodes/${ep.id}/say`, { method: 'POST', body: JSON.stringify({ say: payload }) });
                  d.say_json = res.say;
                  toast('Pronunciation overrides saved', 'ok');
                } catch (err) {
                  toast(err.message, 'error');
                }
              },
            }),
          ),
        ),
        el('div', { class: 'table-wrap' }, el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Written in script' }), el('th', { text: 'How Jett says it' }), el('th'))), tableBody)),
      ),
    );

    host.appendChild(wrap);
  }

  function renderEpisodeSound(host, d) {
    const wrap = el('div', { class: 'stack-md' });
    const shots = Array.isArray(d.shots_json) ? d.shots_json : [];
    const counts = {};
    for (const s of shots) {
      const k = s?.kind || 'other';
      counts[k] = (counts[k] || 0) + 1;
    }
    const sorted = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    const maxCount = sorted.length ? sorted[0][1] : 1;

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el('div', { class: 'panel-head', style: 'margin-bottom:0;' }, el('h3', { text: `Storyboard breakdown (${shots.length} shots)` }), el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Ask Ultron for SFX ideas', onClick: () => quickUltron(`Inspect ${d.status.id} and suggest better sound effects from library/sfx/manifest.json for key moments.`) })),
        sorted.length
          ? el(
              'div',
              { class: 'stack-sm' },
              ...sorted.map(([kind, n]) =>
                el(
                  'div',
                  { class: 'shot-bar-row' },
                  el('span', { class: 'mono', text: kind }),
                  el('div', { class: 'shot-bar-track' }, el('div', { class: 'shot-bar-fill', style: `width:${Math.round((n / maxCount) * 100)}%` })),
                  el('span', { class: 'muted', text: String(n) }),
                ),
              ),
            )
          : el('p', { class: 'muted tiny', text: 'No shots.json generated yet for this episode.' }),
      ),
    );

    if (d.sound_json) {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'sound.json' }), el('pre', { class: 'check-item mono', style: 'margin:0;max-height:280px;overflow:auto;font-size:12px;', text: d.sound_json })));
    }
    if (d.scenes_js) {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'scenes.js (read-only preview)' }), el('pre', { class: 'check-item mono', style: 'margin:0;max-height:260px;overflow:auto;font-size:11.5px;', text: d.scenes_js.slice(0, 12000) })));
    }
    host.appendChild(wrap);
  }

  function renderEpisodeReview(host, d) {
    const ep = d.status;
    const uk = d.upload_kit || {};
    const wrap = el('div', { class: 'stack-md' });
    const videoRel = uk.film || uk.sample;

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el('h3', { text: uk.film ? 'Final upload video (film.mp4)' : uk.sample ? 'Preview mix (sample.mp4)' : 'Video preview' }),
        videoRel
          ? el('video', { class: 'studio-video', controls: true, preload: 'metadata', src: `/media/episode/${encodeURIComponent(ep.id)}/${videoRel}` })
          : el('p', { class: 'muted tiny', text: 'No rendered video exists on this laptop yet. Run "Render & Mix Film" from the Overview tab when ready.' }),
      ),
    );

    if (uk.thumbnails && uk.thumbnails.length) {
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el('h3', { text: 'Thumbnails' }),
          el(
            'div',
            { class: 'media-grid' },
            ...uk.thumbnails.map(rel => {
              const url = `/media/episode/${encodeURIComponent(ep.id)}/${rel}`;
              return el('button', { type: 'button', class: 'thumb-card', onClick: () => openLightbox(url, rel) }, el('img', { src: url, alt: rel }), el('div', { class: 'thumb-cap', text: rel }));
            }),
          ),
        ),
      );
    }

    if (d.review_sheets && d.review_sheets.length) {
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el('h3', { text: 'Visual contact sheets' }),
          el(
            'div',
            { class: 'media-grid' },
            ...d.review_sheets.map(rel => {
              const url = `/media/episode/${encodeURIComponent(ep.id)}/${rel}`;
              return el('button', { type: 'button', class: 'thumb-card', onClick: () => openLightbox(url, rel) }, el('img', { src: url, alt: rel }), el('div', { class: 'thumb-cap', text: rel }));
            }),
          ),
        ),
      );
    }

    if (uk.title_description) {
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el('div', { class: 'panel-head', style: 'margin-bottom:0;' }, el('h3', { text: 'YouTube title & description' }), el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Copy', onClick: () => navigator.clipboard.writeText(uk.title_description).then(() => toast('Copied to clipboard', 'ok')) })),
          el('pre', { class: 'check-item mono', style: 'margin:0;white-space:pre-wrap;font-size:12px;', text: uk.title_description }),
        ),
      );
    }

    if (uk.check_facts) {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'Fact-check checklist' }), el('pre', { class: 'check-item', style: 'margin:0;white-space:pre-wrap;font-family:var(--font-sans);font-size:13px;', text: uk.check_facts })));
    }

    host.appendChild(wrap);
  }

  /* ---------- Sound Library ---------- */
  function renderAudioLibrary() {
    const host = document.getElementById('view-audio');
    clear(host);
    if (!state.audio) {
      host.appendChild(el('div', { class: 'panel muted', text: 'Loading sound library…' }));
      return;
    }
    const q = state.audioQuery.trim().toLowerCase();
    const sfx = (state.audio.sfx || []).filter(s => (!q || `${s.name} ${s.sound}`.toLowerCase().includes(q)));
    const music = (state.audio.music || []).filter(m => (!q || `${m.name} ${m.credit}`.toLowerCase().includes(q)));

    host.appendChild(
      el(
        'div',
        { class: 'page-head' },
        el(
          'div',
          {},
          el('h1', { text: 'Sound library' }),
          el('p', { text: `${state.audio.sfx.length} sound effects and ${state.audio.music.length} music tracks bundled locally. Click any row to audition it.` }),
        ),
        el('input', {
          type: 'search',
          class: 'input',
          style: 'max-width:260px;',
          placeholder: 'Search gavel, crowd, rain…',
          value: state.audioQuery,
          onInput: e => { state.audioQuery = e.target.value; renderAudioLibrary(); },
        }),
      ),
    );

    const tabs = el(
      'div',
      { class: 'tab-bar' },
      el('button', { type: 'button', class: `tab-btn ${state.audioFilter === 'all' ? 'active' : ''}`, text: 'All', onClick: () => { state.audioFilter = 'all'; renderAudioLibrary(); } }),
      el('button', { type: 'button', class: `tab-btn ${state.audioFilter === 'sfx' ? 'active' : ''}`, text: `Effects (${sfx.length})`, onClick: () => { state.audioFilter = 'sfx'; renderAudioLibrary(); } }),
      el('button', { type: 'button', class: `tab-btn ${state.audioFilter === 'music' ? 'active' : ''}`, text: `Music (${music.length})`, onClick: () => { state.audioFilter = 'music'; renderAudioLibrary(); } }),
    );
    host.appendChild(tabs);

    const wrap = el('div', { class: 'stack-md' });
    if (state.audioFilter !== 'music') {
      if (sfx.length) {
        const tb = el('tbody');
        for (const s of sfx) {
          tb.appendChild(
            el(
              'tr',
              {},
              el('td', {}, el('strong', { class: 'mono', text: s.name })),
              el('td', { class: 'soft', text: s.sound || '' }),
              el('td', {}, el('span', { class: `badge ${s.loop ? 'badge-accent' : ''}`, text: s.loop ? 'Loop' : 'One-shot' })),
              el('td', { class: 'muted', text: `${Number(s.dur_s || 0).toFixed(2)}s` }),
              el('td', { style: 'text-align:right;' }, el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Play', onClick: () => playAudio(`/media/library/sfx/${encodeURIComponent(s.file)}`, `SFX: ${s.name}`) })),
            ),
          );
        }
        wrap.appendChild(el('div', { class: 'panel table-wrap' }, el('h3', { style: 'margin-bottom:10px;', text: 'Sound effects' }), el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Name' }), el('th', { text: 'Category' }), el('th', { text: 'Type' }), el('th', { text: 'Length' }), el('th'))), tb)));
      } else {
        wrap.appendChild(el('div', { class: 'panel' }, el('h3', { style: 'margin-bottom:6px;', text: 'Sound effects' }), el('p', { class: 'muted tiny', style: 'margin:0;', text: 'No matching sound effects.' })));
      }
    }
    if (state.audioFilter !== 'sfx') {
      if (music.length) {
        const tb = el('tbody');
        for (const m of music) {
          tb.appendChild(
            el(
              'tr',
              {},
              el('td', {}, el('strong', { class: 'mono', text: m.name })),
              el('td', { class: 'soft tiny', text: m.credit || 'Credit in library/music/CREDITS.md' }),
              el('td', { class: 'muted', text: `${m.size_kb} KB` }),
              el('td', { style: 'text-align:right;' }, el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Play', onClick: () => playAudio(`/media/library/music/${encodeURIComponent(m.file)}`, `Music: ${m.name}`) })),
            ),
          );
        }
        wrap.appendChild(el('div', { class: 'panel table-wrap' }, el('h3', { style: 'margin-bottom:10px;', text: 'Music tracks' }), el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Track' }), el('th', { text: 'Attribution' }), el('th', { text: 'Size' }), el('th'))), tb)));
      } else {
        wrap.appendChild(el('div', { class: 'panel' }, el('h3', { style: 'margin-bottom:6px;', text: 'Music tracks' }), el('p', { class: 'muted tiny', style: 'margin:0;', text: 'No matching music tracks.' })));
      }
    }
    host.appendChild(wrap);

    if (state.activeAudioUrl) {
      host.appendChild(
        el(
          'div',
          { class: 'audio-bar' },
          el('strong', { class: 'tiny mono', text: state.activeAudioLabel }),
          el('audio', { controls: true, autoplay: true, src: state.activeAudioUrl }),
        ),
      );
    }
  }

  function playAudio(url, label) {
    state.activeAudioUrl = url;
    state.activeAudioLabel = label;
    renderAudioLibrary();
  }

  /* ---------- System & Setup ---------- */
  function renderSystem() {
    const host = document.getElementById('view-system');
    clear(host);
    const s = state.system;
    if (!s) {
      host.appendChild(el('div', { class: 'panel muted', text: 'Checking laptop setup…' }));
      return;
    }

    const checks = [
      ['Python', Boolean(s.python), s.python || 'Missing'],
      ['Narrator (Jett + ONNX scorer)', s.jett_installed, s.jett_installed ? 'Installed in ~/jett' : 'Run: bash setup.sh voice'],
      ['Node.js', Boolean(s.node), s.node || 'Run: bash setup.sh film'],
      ['ffmpeg / ffprobe', Boolean(s.ffmpeg && s.ffprobe), s.ffmpeg || 'Run: bash setup.sh'],
      ['Chromium renderer', s.chromium_installed, s.chromium_installed ? 'Ready' : 'Run: bash setup.sh film'],
      ['Ultron local AI (Ollama)', s.ollama_online, s.ollama_online ? `${s.ollama_models.length} model(s) ready` : 'Optional — install Ollama and pull qwen2.5-coder:7b'],
      ['Gemini API key', s.gemini_key_configured, s.gemini_key_configured ? 'Configured in environment (value hidden)' : 'Optional — export GEMINI_API_KEY'],
    ];

    const wslCfg = '[wsl2]\nmemory=12GB\nswap=8GB\nprocessors=4\n';
    const mem = s.memory_gb || {};

    host.appendChild(
      el(
        'div',
        { class: 'page-head' },
        el('div', {}, el('h1', { text: 'System & Windows 11 setup' }), el('p', { text: 'Local-only status check for running documentaries comfortably on a 16 GB RAM laptop.' })),
        el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Refresh', onClick: loadSystem }),
      ),
    );

    const tb = el('tbody');
    for (const [name, ok, detail] of checks) {
      tb.appendChild(
        el(
          'tr',
          {},
          el('td', {}, el('strong', { text: name })),
          el('td', {}, el('span', { class: `badge ${ok ? 'badge-sage' : 'badge-amber'}`, text: ok ? 'Ready' : 'Optional / missing' })),
          el('td', { class: 'soft tiny mono', text: detail }),
        ),
      );
    }

    const wrap = el('div', { class: 'stack-md' });
    wrap.appendChild(el('div', { class: 'panel table-wrap' }, el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Component' }), el('th', { text: 'Status' }), el('th', { text: 'Details' }))), tb)));

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('h3', { text: 'Recommended Windows 11 .wslconfig (16 GB RAM)' }),
          el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Copy', onClick: () => navigator.clipboard.writeText(wslCfg).then(() => toast('Copied .wslconfig', 'ok')) }),
        ),
        el('p', { class: 'soft tiny', text: 'Save this file at C:\\Users\\<You>\\.wslconfig and run "wsl --shutdown" once. It gives Jett enough memory to load smoothly while leaving ~4 GB for Windows.' }),
        el('pre', { class: 'check-item mono', style: 'margin:0;', text: wslCfg }),
        mem.MemTotal ? el('p', { class: 'muted tiny', text: `Detected here: ${mem.MemTotal} GB RAM (${mem.MemAvailable ?? '?'} GB free), ${mem.SwapTotal ?? 0} GB swap${s.wsl_detected ? ' · WSL2 detected' : ''}.` }) : null,
      ),
    );

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el('h3', { text: '16 GB RAM laptop tips' }),
        el('p', { class: 'soft', style: 'margin:0;', text: 'Close heavy browser tabs while Jett records (loading peaks near 11 GB). This app already enforces one heavy job at a time. When you need to pause, click "Stop cleanly"—every finished voice line and rendered shot is saved and skipped next time you press continue.' }),
      ),
    );
    host.appendChild(wrap);
  }

  /* ---------- Ultron v0.3 Sidebar ---------- */
  function renderUltron() {
    const u = state.ultron;
    if (!u) return;
    document.getElementById('ultron-session-label').textContent = u.session === 'studio' ? 'General studio session' : `Episode: ${u.session.slice(3)}`;

    document.getElementById('prov-ollama').classList.toggle('active', u.provider === 'ollama');
    document.getElementById('prov-gemini').classList.toggle('active', u.provider === 'gemini');

    const note = document.getElementById('ultron-privacy-note');
    note.classList.remove('cloud', 'offline');
    if (u.provider === 'gemini') {
      note.textContent = 'Uses GEMINI_API_KEY — read excerpts go to Google API';
      note.classList.add('cloud');
    } else if (u.ollama_online) {
      note.textContent = 'Private & offline on your laptop';
    } else {
      note.textContent = 'Ollama offline — start Ollama to chat locally';
      note.classList.add('offline');
    }

    const sel = document.getElementById('ultron-model-select');
    clear(sel);
    const options = u.provider === 'gemini'
      ? [u.model, u.default_gemini_model, 'gemini-flash-latest', 'gemini-3.5-flash-lite']
      : [u.model, ...(u.ollama_models || []), u.default_ollama_model];
    const unique = [...new Set(options.filter(Boolean))];
    for (const m of unique) sel.appendChild(el('option', { value: m, text: m, selected: m === u.model }));

    const chips = document.getElementById('ultron-chips');
    clear(chips);
    const epId = state.view === 'episode' && state.currentEpisodeId ? state.currentEpisodeId : '';
    const prompts = epId
      ? [
          ['Audit episode', `Inspect ${epId} using episode_insights and check_episode, then summarize the top 3 improvements.`],
          ['Check voice', `Look at voice_low_scores and say_overrides in ${epId} and tell me what Jett struggled with.`],
          ['Suggest SFX', `Review ${epId} and recommend sound effects from library/sfx/manifest.json for the key beats.`],
        ]
      : [
          ['Status report', 'Use episode_status to summarize all films and tell me which one to finish next.'],
          ['Repo health', 'Check git_status and summarize the current workspace.'],
        ];
    for (const [label, prompt] of prompts) {
      chips.appendChild(el('button', { type: 'button', class: 'chip', text: label, onClick: () => quickUltron(prompt) }));
    }

    const msgs = document.getElementById('ultron-messages');
    const wasBottom = msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 60;
    clear(msgs);
    if (!u.messages || !u.messages.length) {
      msgs.appendChild(el('div', { class: 'ultron-empty', text: 'Ask Ultron to audit a script, inspect voice scores, propose edits to script.md / say.json / sound.json (with a diff and backup), or run safe studio checks. Nothing changes without your approval.' }));
    } else {
      for (const m of u.messages) {
        if (m.role === 'user') msgs.appendChild(el('div', { class: 'msg msg-user', text: m.content }));
        else if (m.role === 'tool_note') msgs.appendChild(el('div', { class: 'msg-tool', text: m.content }));
        else msgs.appendChild(el('div', { class: 'msg msg-assistant', text: m.content }));
      }
    }
    if (wasBottom) msgs.scrollTop = msgs.scrollHeight;

    const act = document.getElementById('ultron-activity');
    if (u.busy && u.activity && u.activity.length) {
      act.classList.remove('hidden');
      act.textContent = u.activity[u.activity.length - 1];
    } else {
      act.classList.add('hidden');
    }

    const appCard = document.getElementById('ultron-approval');
    clear(appCard);
    if (u.pending_approval) {
      appCard.classList.remove('hidden');
      appCard.appendChild(el('div', { class: 'approval-header', text: u.pending_approval.header }));
      if (u.pending_approval.diff) {
        const diffEl = el('div', { class: 'diff-view' });
        for (const line of u.pending_approval.diff.split('\n')) {
          const cls = line.startsWith('+++') || line.startsWith('---') || line.startsWith('@@')
            ? 'diff-hunk'
            : line.startsWith('+')
              ? 'diff-add'
              : line.startsWith('-')
                ? 'diff-del'
                : 'diff-ctx';
          diffEl.appendChild(el('span', { class: cls, text: line }));
        }
        appCard.appendChild(diffEl);
      }
      appCard.appendChild(
        el(
          'div',
          { class: 'approval-actions' },
          el('button', { type: 'button', class: 'btn btn-danger btn-sm', text: 'Decline', onClick: () => decideApproval(u.pending_approval.id, false) }),
          el('button', { type: 'button', class: 'btn btn-sage btn-sm', text: 'Approve', onClick: () => decideApproval(u.pending_approval.id, true) }),
        ),
      );
    } else {
      appCard.classList.add('hidden');
    }

    const err = document.getElementById('ultron-error');
    if (u.error) {
      err.classList.remove('hidden');
      err.textContent = u.error;
    } else {
      err.classList.add('hidden');
    }
    document.getElementById('btn-ultron-send').disabled = Boolean(u.busy);
  }

  /* ---------- Actions ---------- */
  async function loadEpisodes() {
    try {
      const data = await api('/api/episodes');
      state.episodes = data.episodes || [];
      state.job = data.job || { status: 'idle', logs: [] };
      renderRail();
      renderTopbar();
      if (state.view === 'library') renderLibrary();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function openEpisode(epId) {
    state.currentEpisodeId = epId;
    state.view = 'episode';
    state.epTab = 'overview';
    state.episodeDetail = null;
    showActiveView();
    renderEpisode();
    try {
      state.episodeDetail = await api(`/api/episodes/${encodeURIComponent(epId)}`);
      renderEpisode();
      renderTopbar();
      await loadUltron();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function switchView(view) {
    state.view = view;
    if (view !== 'episode') state.currentEpisodeId = null;
    showActiveView();
    if (view === 'library') await loadEpisodes();
    if (view === 'audio') {
      if (!state.audio) state.audio = await api('/api/library/audio').catch(() => null);
      renderAudioLibrary();
    }
    if (view === 'system') await loadSystem();
    await loadUltron();
  }

  async function loadSystem() {
    try {
      state.system = await api('/api/system');
      if (state.view === 'system') renderSystem();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function startJob(spec) {
    try {
      state.job = await api('/api/jobs/start', { method: 'POST', body: JSON.stringify(spec) });
      toast(`Started: ${state.job.action}`, 'ok');
      renderTopbar();
      if (state.view === 'episode') renderEpisode();
      if (state.view === 'library') renderLibrary();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function stopJob() {
    try {
      state.job = await api('/api/jobs/stop', { method: 'POST', body: JSON.stringify({}) });
      toast('Job stopped cleanly.');
      renderTopbar();
      if (state.view === 'episode') renderEpisode();
      if (state.view === 'library') renderLibrary();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function runChecks(epId) {
    try {
      state.checks = await api(`/api/episodes/${encodeURIComponent(epId)}/checks`, { method: 'POST', body: JSON.stringify({}) });
      state.epTab = 'overview';
      renderEpisode();
      toast('Validators finished', 'ok');
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function submitScript(epId, text, dryRun, feedbackEl) {
    feedbackEl.className = 'alert hidden';
    try {
      const res = await api(`/api/episodes/${encodeURIComponent(epId)}/script`, { method: 'POST', body: JSON.stringify({ script: text, dry_run: dryRun }) });
      if (dryRun) {
        feedbackEl.className = `alert ${res.warnings.length ? 'alert-warn' : 'alert-ok'}`;
        feedbackEl.textContent = res.warnings.length ? `Warnings: ${res.warnings.join(' · ')}` : 'Script formatting looks clean.';
      } else {
        state.episodeDetail = await api(`/api/episodes/${encodeURIComponent(epId)}`);
        await loadEpisodes();
        toast('Script saved (backup created)', 'ok');
      }
    } catch (err) {
      feedbackEl.className = 'alert alert-error';
      feedbackEl.textContent = err.message;
    }
  }

  async function saveAnswer(epId, stem, content) {
    try {
      await api(`/api/episodes/${encodeURIComponent(epId)}/answer`, { method: 'POST', body: JSON.stringify({ stem, content }) });
      toast('Answer saved', 'ok');
      await openEpisode(epId);
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function loadUltron() {
    try {
      state.ultron = await api(`/api/ultron/state?session=${encodeURIComponent(currentSessionId())}`);
      renderUltron();
    } catch (_) {
      /* ignore transient polls */
    }
  }

  async function quickUltron(prompt) {
    state.ultronOpen = true;
    renderTopbar();
    try {
      state.ultron = await api('/api/ultron/chat', { method: 'POST', body: JSON.stringify({ session: currentSessionId(), message: prompt }) });
      renderUltron();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function decideApproval(id, allow) {
    try {
      await api('/api/ultron/approve', { method: 'POST', body: JSON.stringify({ approval_id: id, allow }) });
      await loadUltron();
      if (allow && state.view === 'episode' && state.currentEpisodeId) {
        setTimeout(() => openEpisode(state.currentEpisodeId), 900);
      }
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  function openNewFilmModal() {
    document.getElementById('new-film-error').classList.add('hidden');
    document.getElementById('modal-new-film').classList.remove('hidden');
  }

  function closeNewFilmModal() {
    document.getElementById('modal-new-film').classList.add('hidden');
  }

  function openLightbox(url, caption) {
    document.getElementById('lightbox-img').src = url;
    document.getElementById('lightbox-caption').textContent = caption;
    document.getElementById('modal-lightbox').classList.remove('hidden');
  }

  /* ---------- Event Wiring ---------- */
  function bindEvents() {
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.addEventListener('click', () => switchView(btn.dataset.view));
    });
    document.getElementById('btn-new-film').addEventListener('click', openNewFilmModal);
    document.getElementById('btn-close-modal').addEventListener('click', closeNewFilmModal);
    document.getElementById('btn-cancel-modal').addEventListener('click', closeNewFilmModal);
    document.getElementById('btn-close-lightbox').addEventListener('click', () => document.getElementById('modal-lightbox').classList.add('hidden'));
    document.getElementById('modal-lightbox').addEventListener('click', e => {
      if (e.target.id === 'modal-lightbox') document.getElementById('modal-lightbox').classList.add('hidden');
    });

    document.querySelectorAll('[data-new-mode]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.newMode = btn.dataset.newMode;
        document.querySelectorAll('[data-new-mode]').forEach(b => b.classList.toggle('active', b === btn));
        document.getElementById('new-fields-ready').classList.toggle('hidden', state.newMode !== 'ready-made');
        document.getElementById('new-fields-auto').classList.toggle('hidden', state.newMode !== 'automated');
      });
    });

    document.getElementById('form-new-film').addEventListener('submit', async e => {
      e.preventDefault();
      const errBox = document.getElementById('new-film-error');
      errBox.classList.add('hidden');
      try {
        if (state.newMode === 'ready-made') {
          const res = await api('/api/episodes/new', {
            method: 'POST',
            body: JSON.stringify({
              mode: 'ready-made',
              id: document.getElementById('new-ep-id').value.trim(),
              title: document.getElementById('new-ep-title').value.trim(),
              script: document.getElementById('new-ep-script').value,
            }),
          });
          closeNewFilmModal();
          toast('Film created!', 'ok');
          await loadEpisodes();
          await openEpisode(res.episode);
        } else {
          const res = await api('/api/episodes/new', {
            method: 'POST',
            body: JSON.stringify({
              mode: 'automated',
              topic: document.getElementById('new-auto-topic').value.trim(),
              minutes: Number(document.getElementById('new-auto-minutes').value || 10),
              rounds: Number(document.getElementById('new-auto-rounds').value || 5),
              links: document.getElementById('new-auto-links').value.trim(),
              no_ai: document.getElementById('new-auto-offline').checked,
            }),
          });
          state.job = res.job;
          closeNewFilmModal();
          toast('Automated writer started!', 'ok');
          await loadEpisodes();
        }
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove('hidden');
      }
    });

    document.getElementById('btn-toggle-ultron').addEventListener('click', () => {
      state.ultronOpen = !state.ultronOpen;
      renderTopbar();
    });
    document.getElementById('btn-ultron-close').addEventListener('click', () => {
      state.ultronOpen = false;
      renderTopbar();
    });

    for (const p of ['ollama', 'gemini']) {
      document.getElementById(`prov-${p}`).addEventListener('click', async () => {
        try {
          state.ultron = await api('/api/ultron/config', { method: 'POST', body: JSON.stringify({ provider: p }) });
          renderUltron();
          toast(`Ultron switched to ${p === 'gemini' ? 'Gemini' : 'Local Ollama'}`, 'ok');
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    }

    document.getElementById('ultron-model-select').addEventListener('change', async e => {
      try {
        state.ultron = await api('/api/ultron/config', { method: 'POST', body: JSON.stringify({ provider: state.ultron?.provider || 'ollama', model: e.target.value }) });
        renderUltron();
      } catch (err) {
        toast(err.message, 'error');
      }
    });

    document.getElementById('btn-ultron-clear').addEventListener('click', async () => {
      try {
        state.ultron = await api('/api/ultron/clear', { method: 'POST', body: JSON.stringify({ session: currentSessionId() }) });
        renderUltron();
        toast('Chat cleared');
      } catch (err) {
        toast(err.message, 'error');
      }
    });

    document.getElementById('ultron-form').addEventListener('submit', async e => {
      e.preventDefault();
      const input = document.getElementById('ultron-input');
      const text = input.value.trim();
      if (!text) return;
      input.value = '';
      await quickUltron(text);
    });
  }

  /* ---------- Polling ---------- */
  async function poll() {
    if (state.job && state.job.status === 'running') {
      try {
        const j = await api('/api/jobs/current');
        const finished = j.status !== 'running';
        state.job = j;
        renderTopbar();
        if (state.view === 'episode' && state.epTab === 'overview') {
          const box = document.getElementById('job-log-box');
          if (box && j.logs) {
            box.textContent = j.logs.join('\n');
            box.scrollTop = box.scrollHeight;
          } else {
            renderEpisode();
          }
        }
        if (finished) {
          toast(`Job ${j.status}: ${j.action}`, j.status === 'done' ? 'ok' : j.status === 'waiting' ? '' : 'error');
          await loadEpisodes();
          if (state.view === 'episode' && state.currentEpisodeId) {
            state.episodeDetail = await api(`/api/episodes/${encodeURIComponent(state.currentEpisodeId)}`).catch(() => state.episodeDetail);
            renderEpisode();
          }
        }
      } catch (_) {}
    }
    if (state.ultron && (state.ultron.busy || state.ultron.pending_approval)) {
      await loadUltron();
    }
  }

  async function init() {
    bindEvents();
    await loadEpisodes();
    await loadUltron();
    setInterval(poll, 1500);
  }

  init();
})();
