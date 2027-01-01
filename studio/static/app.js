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
    growthTab: 'analytics',
    research: null,
    channelQuery: '',
    playbooks: null,
    activePlaybook: 'checklist',
    retentionResult: null,
    retentionEpisode: null,
    system: null,
    settingsTestResult: null,
    cloud: null,
    cloudVoice: 'jett',
    lowRam: (() => {
      try {
        return localStorage.getItem('studio_low_ram') !== '0';
      } catch (_) {
        return true;
      }
    })(),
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
      const labels = { library: 'Episodes', growth: 'Research & Growth', audio: 'Sound Library', system: 'System & Setup' };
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
    for (const v of ['library', 'episode', 'growth', 'audio', 'system']) {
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
    const hasSample = Boolean(ep.artifacts && ep.artifacts['sample.mp4']);
    const planMode = ep.mode === 'automated' ? 'automated' : 'ready-made';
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
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning, text: 'Plan Storyboard & Assets', onClick: () => startJob({ action: 'auto', mode: planMode, episode: ep.id, until: 'shots' }) }),
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning, text: 'Split Lines', onClick: () => startJob({ action: 'lines', episode: ep.id }) }),
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning, text: 'Record Voice (Jett)', onClick: () => startJob({ action: 'run', episode: ep.id, until: 'voice' }) }),
          el('button', { type: 'button', class: 'btn btn-primary btn-sm', disabled: isRunning, text: 'Render & Mix Film', onClick: () => startJob({ action: 'run', episode: ep.id }) }),
          hasSample
            ? el('button', { type: 'button', class: 'btn btn-sage btn-sm', disabled: isRunning, text: 'Build Upload Kit', onClick: () => startJob({ action: 'auto', mode: planMode, episode: ep.id, until: '' }) })
            : null,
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
        (() => {
          const ramChk = el('input', {
            type: 'checkbox',
            checked: state.lowRam,
            onChange: e => {
              state.lowRam = Boolean(e.target.checked);
              try {
                localStorage.setItem('studio_low_ram', state.lowRam ? '1' : '0');
              } catch (_) {}
              toast(state.lowRam ? 'Low-RAM mode enabled (1 worker, identical quality)' : 'Standard worker mode enabled');
            },
          });
          ramChk.checked = state.lowRam;
          return el(
            'div',
            { class: 'ram-toggle-bar' },
            el('label', { class: 'check-row', style: 'margin:0;' }, ramChk, el('span', { class: 'tiny', text: 'Low-RAM mode (1 worker, saves ~2–3 GB · identical 1080p quality)' })),
            el('span', { class: 'tiny muted', text: 'On by default for 16 GB laptops' }),
          );
        })(),
        state.job && state.job.logs && state.job.logs.length
          ? el('pre', { class: 'log-box', id: 'job-log-box', text: state.job.logs.join('\n') })
          : el('p', { class: 'muted tiny', text: 'Live progress logs appear here when you run a step. Finished voice lines and rendered shots are always kept.' }),
      ),
    );

    const cloud = state.cloud;
    const isDesktop = Boolean(state.system && state.system.desktop_mode);
    const cloudAuth = Boolean(cloud && cloud.gh_authenticated);
    const cloudBadgeText = !cloud
      ? 'Checking GitHub…'
      : cloudAuth
        ? (cloud.is_private === false ? 'Public repo · Unlimited free minutes' : cloud.is_private === true ? 'Private repo · Uses monthly minutes' : 'GitHub connected')
        : '~80 MB laptop RAM · Setup needed';
    const cloudBadgeCls = cloudAuth
      ? (cloud.is_private === true ? 'badge-amber' : 'badge-sage')
      : 'badge-amber';
    const hasRelease = Boolean(cloud && Array.isArray(cloud.releases) && cloud.releases.some(r => r && r.tagName === ep.id));
    const setupHint = (cloud && cloud.setup_hint) || 'Add a GitHub token in System & Setup.';
    const cloudPanel = el(
      'div',
      { class: 'panel stack-sm' },
      el(
        'div',
        { class: 'panel-head', style: 'margin-bottom:0;' },
        el(
          'div',
          {},
          el('h3', { text: 'Cloud render (GitHub Actions)' }),
          el('span', { class: 'tiny muted', text: 'Runs Jett voice & 1080p rendering on GitHub servers while your laptop uses ~80 MB RAM.' }),
        ),
        el('span', { class: `badge ${cloudBadgeCls}`, text: cloudBadgeText }),
      ),
      !cloudAuth && cloud
        ? el(
            'div',
            { class: 'ram-toggle-bar' },
            el('span', { class: 'tiny soft', text: setupHint }),
            el(
              'div',
              { class: 'action-row' },
              el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Configure GitHub Token in Settings', onClick: () => switchView('system') }),
              !isDesktop && setupHint.includes('gh')
                ? el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Copy command', onClick: () => navigator.clipboard.writeText(setupHint).then(() => toast('Copied setup command', 'ok')) })
                : null,
            ),
          )
        : null,
      el(
        'div',
        { class: 'action-row' },
        el(
          'select',
          {
            class: 'input',
            style: 'width:auto;padding:5px 8px;font-size:12px;',
            onChange: e => { state.cloudVoice = e.target.value; },
          },
          el('option', { value: 'jett', selected: state.cloudVoice === 'jett', text: 'Jett voice (6× parallel, ~30m)' }),
          el('option', { value: 'fast', selected: state.cloudVoice === 'fast', text: 'Fast CPU voice (Kokoro, ~2–3m)' }),
        ),
        el('button', {
          type: 'button',
          class: 'btn btn-primary btn-sm',
          disabled: isRunning || !cloudAuth,
          text: 'Render in Cloud (GitHub Actions)',
          onClick: () => startJob({ action: 'cloud_render', mode: planMode, episode: ep.id, voice: state.cloudVoice }),
        }),
        hasRelease || cloudAuth
          ? el('button', {
              type: 'button',
              class: `btn btn-sm ${hasRelease ? 'btn-sage' : ''}`,
              disabled: isRunning || !cloudAuth,
              text: hasRelease ? 'Download Finished Film' : 'Check / Download Release',
              onClick: () => startJob({ action: 'cloud_download', episode: ep.id }),
            })
          : null,
        el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Refresh Cloud', onClick: () => loadCloud(true) }),
      ),
      cloud && cloud.error
        ? el('p', { class: 'tiny', style: 'margin:0;color:var(--brick);', text: `GitHub status notice: ${cloud.error}` })
        : null,
      cloud && Array.isArray(cloud.runs) && cloud.runs.length
        ? el(
            'div',
            { class: 'cloud-run-list' },
            ...cloud.runs.slice(0, 4).map(run => {
              const st = run.conclusion || run.status || 'queued';
              const badgeCls = st === 'success' ? 'badge-sage' : st === 'failure' || st === 'cancelled' ? 'badge-amber' : 'badge-accent';
              const safeUrl = typeof run.url === 'string' && run.url.startsWith('https://github.com/') ? run.url : '';
              return el(
                'div',
                { class: 'cloud-run-row' },
                el(
                  'div',
                  { class: 'action-row' },
                  el('span', { class: `badge ${badgeCls}`, text: st }),
                  el('strong', { text: run.displayTitle || 'make-video.yml' }),
                  run.createdAt ? el('span', { class: 'tiny muted mono', text: String(run.createdAt).slice(0, 16).replace('T', ' ') }) : null,
                ),
                safeUrl
                  ? el('a', { href: safeUrl, target: '_blank', rel: 'noopener noreferrer', class: 'tiny', style: 'color:var(--accent);font-weight:600;', text: 'View run ↗' })
                  : null,
              );
            }),
          )
        : null,
      el('p', { class: 'muted tiny', style: 'margin:0;', text: 'Note: Cloud render pushes safe script/storyboard text to the public films branch (never performance.json, secrets, backups, or media).' }),
    );
    if (isDesktop) {
      wrap.insertBefore(cloudPanel, wrap.firstChild);
    } else {
      wrap.appendChild(cloudPanel);
    }

    if (Array.isArray(d.checklist) && d.checklist.length) {
      const doneCount = d.checklist.filter(c => c.ok).length;
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el(
            'div',
            { class: 'panel-head', style: 'margin-bottom:0;' },
            el('div', {}, el('h3', { text: `Production checklist (${doneCount}/${d.checklist.length} ready)` }), el('span', { class: 'tiny muted', text: 'Cut-paper animated documentary readiness' })),
            el('button', {
              type: 'button',
              class: 'btn btn-ghost btn-sm',
              text: 'Open Full Checklist',
              onClick: () => {
                state.growthTab = 'playbooks';
                state.activePlaybook = 'checklist';
                switchView('growth');
              },
            }),
          ),
          el(
            'div',
            { class: 'checklist-grid' },
            ...d.checklist.map(item =>
              el(
                'div',
                { class: 'checklist-row' },
                el('div', { class: 'checklist-row-meta' }, el('span', { class: 'checklist-row-title', text: item.label }), el('span', { class: 'tiny muted', text: item.detail || '' })),
                el('span', { class: `badge ${item.ok ? 'badge-sage' : 'badge-amber'}`, text: item.ok ? 'Ready' : 'Pending' }),
              ),
            ),
          ),
        ),
      );
    }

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

    /* --- YouTube SEO & Metadata (seo.json) --- */
    const seo = d.seo_json || {};
    const titleVal = seo.title || ep.title || '';
    const seoCounter = el('span', { class: `seo-counter ${titleVal.length > 60 ? 'over' : ''}`, text: `${titleVal.length}/60` });
    const seoTitle = el('input', {
      type: 'text',
      class: 'input input-sm',
      value: titleVal,
      placeholder: 'Compelling YouTube title (aim <= 60 chars)',
      onInput: e => {
        const len = e.target.value.length;
        seoCounter.textContent = `${len}/60`;
        seoCounter.classList.toggle('over', len > 60);
      },
    });
    const seoKeywords = el('input', {
      type: 'text',
      class: 'input input-sm',
      value: (seo.target_keywords || []).join(', '),
      placeholder: 'corporate fraud documentary, accounting scandal',
    });
    const seoTags = el('input', {
      type: 'text',
      class: 'input input-sm',
      value: (seo.tags || []).join(', '),
      placeholder: 'comma-separated tags for YouTube Studio',
    });
    const seoDesc = el('textarea', {
      class: 'input mono',
      rows: 6,
      value: seo.description || uk.title_description || '',
      placeholder: 'First 2 lines hold the hook + target keyword, followed by chapters, attribution, and AI-voice disclosure.',
    });
    const seoPinned = el('input', {
      type: 'text',
      class: 'input input-sm',
      value: seo.pinned_comment || '',
      placeholder: 'Question to spark viewer comments & next-video ideas',
    });
    const seoThumb = el('input', {
      type: 'text',
      class: 'input input-sm',
      value: seo.thumbnail_idea || '',
      placeholder: 'Short thumbnail concept (2–4 words + visual contrast)',
    });

    function buildSeoPayload() {
      const splitList = raw => raw.split(',').map(x => x.trim()).filter(Boolean);
      return {
        title: seoTitle.value.trim(),
        target_keywords: splitList(seoKeywords.value),
        tags: splitList(seoTags.value),
        description: seoDesc.value.trim(),
        pinned_comment: seoPinned.value.trim(),
        thumbnail_idea: seoThumb.value.trim(),
      };
    }

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'YouTube SEO & metadata (seo.json)' }), el('span', { class: 'tiny muted', text: 'Separate from say.json (which is strictly Jett pronunciation).' })),
          el(
            'div',
            { class: 'action-row' },
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Ask Ultron to optimize SEO', onClick: () => quickUltron(`Inspect ${ep.id} with episode_insights and docs/KEYWORDS.md, then propose an improved seo.json (title <=60 chars, strong first-2-line description, target_keywords, tags, pinned_comment, thumbnail_idea) using edit_episode_file.`) }),
            el('button', {
              type: 'button',
              class: 'btn btn-ghost btn-sm',
              text: 'Copy for YouTube',
              onClick: () => {
                const p = buildSeoPayload();
                const clip = `TITLE\n${p.title}\n\nDESCRIPTION\n${p.description}\n\nTAGS\n${p.tags.join(', ')}\n\nPINNED COMMENT\n${p.pinned_comment}`;
                navigator.clipboard.writeText(clip).then(() => toast('SEO pack copied', 'ok'));
              },
            }),
            el('button', {
              type: 'button',
              class: 'btn btn-primary btn-sm',
              text: 'Save SEO',
              onClick: async () => {
                try {
                  const res = await api(`/api/episodes/${encodeURIComponent(ep.id)}/seo`, {
                    method: 'POST',
                    body: JSON.stringify({ seo: buildSeoPayload(), export_upload: true }),
                  });
                  d.seo_json = res.seo;
                  toast('SEO saved & exported to upload/', 'ok');
                } catch (err) {
                  toast(err.message, 'error');
                }
              },
            }),
          ),
        ),
        el('div', { class: 'field' }, el('div', { style: 'display:flex;justify-content:space-between;align-items:center;' }, el('span', { text: 'Video title' }), seoCounter), seoTitle),
        el('div', { class: 'field-row' }, el('label', { class: 'field' }, el('span', { text: 'Target keywords (comma-separated)' }), seoKeywords), el('label', { class: 'field' }, el('span', { text: 'Tags (comma-separated)' }), seoTags)),
        el('label', { class: 'field' }, el('span', { text: 'Description' }), seoDesc),
        el('div', { class: 'field-row' }, el('label', { class: 'field' }, el('span', { text: 'Pinned comment' }), seoPinned), el('label', { class: 'field' }, el('span', { text: 'Thumbnail idea' }), seoThumb)),
      ),
    );

    /* --- YouTube Performance (Local Only) --- */
    const perf = d.performance_json || {};
    const pfDate = el('input', { type: 'date', class: 'input input-sm', value: perf.published_date || '' });
    const pfUrl = el('input', { type: 'url', class: 'input input-sm', value: perf.youtube_url || '', placeholder: 'https://youtube.com/watch?v=...' });
    const pfViews = el('input', { type: 'number', min: '0', class: 'input input-sm', value: perf.views ?? '', placeholder: '0' });
    const pfCtr = el('input', { type: 'number', min: '0', max: '100', step: '0.1', class: 'input input-sm', value: perf.ctr_pct ?? '', placeholder: '6.5' });
    const pfRet = el('input', { type: 'number', min: '0', max: '100', step: '0.1', class: 'input input-sm', value: perf.avg_view_pct ?? '', placeholder: '48.0' });
    const pfSubs = el('input', { type: 'number', min: '0', class: 'input input-sm', value: perf.subs_gained ?? '', placeholder: '0' });
    const pfRev = el('input', { type: 'number', min: '0', step: '0.01', class: 'input input-sm', value: perf.revenue_usd ?? '', placeholder: '0.00' });
    const pfNotes = el('textarea', { class: 'input', rows: 2, value: perf.notes || '', placeholder: 'What thumbnail/hook won? Any sponsor notes?' });

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'YouTube performance' }), el('span', { class: 'badge', style: 'margin-top:4px;', text: 'Local only · never pushed to GitHub' })),
          el('button', {
            type: 'button',
            class: 'btn btn-primary btn-sm',
            text: 'Save Metrics',
            onClick: async () => {
              try {
                const res = await api(`/api/episodes/${encodeURIComponent(ep.id)}/performance`, {
                  method: 'POST',
                  body: JSON.stringify({
                    performance: {
                      published_date: pfDate.value,
                      youtube_url: pfUrl.value.trim(),
                      views: pfViews.value,
                      ctr_pct: pfCtr.value,
                      avg_view_pct: pfRet.value,
                      subs_gained: pfSubs.value,
                      revenue_usd: pfRev.value,
                      notes: pfNotes.value.trim(),
                    },
                  }),
                });
                d.performance_json = res.performance;
                state.research = null;
                toast('Metrics saved locally', 'ok');
              } catch (err) {
                toast(err.message, 'error');
              }
            },
          }),
        ),
        el('div', { class: 'field-row' }, el('label', { class: 'field' }, el('span', { text: 'Published date' }), pfDate), el('label', { class: 'field' }, el('span', { text: 'YouTube URL (https://)' }), pfUrl)),
        el(
          'div',
          { class: 'metric-grid' },
          el('label', { class: 'field' }, el('span', { text: 'Views' }), pfViews),
          el('label', { class: 'field' }, el('span', { text: 'CTR %' }), pfCtr),
          el('label', { class: 'field' }, el('span', { text: 'Avg View %' }), pfRet),
          el('label', { class: 'field' }, el('span', { text: 'Subs gained' }), pfSubs),
          el('label', { class: 'field' }, el('span', { text: 'Revenue ($)' }), pfRev),
        ),
        el('label', { class: 'field' }, el('span', { text: 'Performance notes' }), pfNotes),
      ),
    );

    /* --- Retention Drop-Off Analyzer --- */
    const retCurve = el('textarea', { class: 'input mono', rows: 5, placeholder: '0:00 100%\n0:30 68%\n1:15 54%\n2:00 50%\n3:10 39%' });
    const retTrans = el('textarea', { class: 'input mono', rows: 3, placeholder: 'Optional: paste YouTube transcript or SRT. Leave blank to auto-match voice/lines.json.' });
    const retOut = el('div', { class: 'stack-sm' });

    function renderRetResult(res) {
      clear(retOut);
      if (!res) return;
      retOut.appendChild(
        el(
          'div',
          { class: 'alert alert-ok' },
          `Analyzed ${res.points} points (${res.duration} total). End retention: ${res.end_pct}% · First 30s drop: -${res.intro_lost} pts${res.used_voice_lines ? ' · Matched voice/lines.json automatically' : ''}.`,
        ),
      );
      if (!res.drops.length) {
        retOut.appendChild(el('p', { class: 'muted tiny', style: 'margin:0;', text: 'No sharp drops after the opening 30 seconds — smooth retention slide.' }));
      }
      for (const dr of res.drops) {
        const whyIn = el('input', { type: 'text', class: 'input input-sm', placeholder: 'Why did viewers leave?' });
        const fixIn = el('input', { type: 'text', class: 'input input-sm', placeholder: 'Fix for next documentary' });
        retOut.appendChild(
          el(
            'div',
            { class: 'drop-card' },
            el('div', { style: 'display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;' }, el('strong', { text: `${dr.at} → ${dr.end}: ${dr.from_pct}% to ${dr.to_pct}% (-${dr.lost} pts)` }), el('span', { class: 'badge badge-brick', text: dr.ratio >= 1.5 ? `${dr.ratio}x usual slide` : 'Drop' })),
            dr.said ? el('div', { class: 'tiny soft mono', text: `Said: "${dr.said}"` }) : null,
            el(
              'div',
              { class: 'field-row' },
              whyIn,
              fixIn,
            ),
            el(
              'div',
              { class: 'action-row' },
              el('button', {
                type: 'button',
                class: 'btn btn-ghost btn-sm',
                text: 'Save Lesson to Retention Notes',
                onClick: async () => {
                  try {
                    await api('/api/retention/note', {
                      method: 'POST',
                      body: JSON.stringify({ title: ep.title || ep.id, at: dr.at, why: whyIn.value.trim(), fix: fixIn.value.trim() }),
                    });
                    state.playbooks = null;
                    toast('Lesson saved to docs/RETENTION_NOTES.md', 'ok');
                  } catch (err) {
                    toast(err.message, 'error');
                  }
                },
              }),
              el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Ask Ultron why', onClick: () => quickUltron(`In ${ep.id} around ${dr.at}–${dr.end}, retention dropped from ${dr.from_pct}% to ${dr.to_pct}%. Line spoken: "${dr.said}". Suggest why viewers left and a tighter fix.`) }),
            ),
          ),
        );
      }
      if (res.spikes && res.spikes.length) {
        retOut.appendChild(el('strong', { class: 'tiny soft', text: 'Rewatched spikes (viewers skipped back):' }));
        for (const sp of res.spikes) {
          retOut.appendChild(el('div', { class: 'spike-card tiny' }, el('strong', { text: `${sp.at} → ${sp.end} (+${sp.gained} pts)` }), sp.said ? el('div', { class: 'soft mono', text: `"${sp.said}"` }) : null));
        }
      }
    }

    if (state.retentionEpisode === ep.id && state.retentionResult) {
      renderRetResult(state.retentionResult);
    }

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'Retention drop-off analyzer' }), el('span', { class: 'tiny muted', text: 'Paste YouTube Studio curve points to pinpoint weak lines & save lessons to docs/RETENTION_NOTES.md.' })),
          el('button', {
            type: 'button',
            class: 'btn btn-primary btn-sm',
            text: 'Analyze Drop-Offs',
            onClick: async () => {
              try {
                const res = await api(`/api/episodes/${encodeURIComponent(ep.id)}/retention/analyze`, {
                  method: 'POST',
                  body: JSON.stringify({ curve: retCurve.value, transcript: retTrans.value }),
                });
                state.retentionEpisode = ep.id;
                state.retentionResult = res;
                renderRetResult(res);
              } catch (err) {
                toast(err.message, 'error');
              }
            },
          }),
        ),
        el('div', { class: 'field-row' }, el('label', { class: 'field' }, el('span', { text: 'Retention curve (time percent per line)' }), retCurve), el('label', { class: 'field' }, el('span', { text: 'Transcript / SRT (optional)' }), retTrans)),
        retOut,
      ),
    );

    /* --- Audience Feedback & Sequel Ideas (feedback.md) --- */
    const fbArea = el('textarea', {
      class: 'input',
      rows: 5,
      value: d.feedback_md || '',
      placeholder: '- Viewer asked for a follow-up on...\n- Confused around 3:20 when...\n- Top comment:',
    });
    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'Audience feedback & sequel ideas (feedback.md)' }), el('span', { class: 'tiny muted', text: 'Document viewer comments and questions to guide your next video.' })),
          el(
            'div',
            { class: 'action-row' },
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Ask Ultron for ideas', onClick: () => quickUltron(`Read feedback.md for ${ep.id} via episode_insights and suggest 3 strong sequel documentary angles and hook ideas.`) }),
            el('button', {
              type: 'button',
              class: 'btn btn-primary btn-sm',
              text: 'Save Feedback',
              onClick: async () => {
                try {
                  await api(`/api/episodes/${encodeURIComponent(ep.id)}/feedback`, {
                    method: 'POST',
                    body: JSON.stringify({ content: fbArea.value }),
                  });
                  d.feedback_md = fbArea.value;
                  toast('Audience feedback saved', 'ok');
                } catch (err) {
                  toast(err.message, 'error');
                }
              },
            }),
          ),
        ),
        fbArea,
      ),
    );

    if (uk.check_facts) {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'Fact-check checklist' }), el('pre', { class: 'check-item', style: 'margin:0;white-space:pre-wrap;font-family:var(--font-sans);font-size:13px;', text: uk.check_facts })));
    }

    host.appendChild(wrap);
  }

  /* ---------- Research & Growth ---------- */
  function renderGrowth() {
    const host = document.getElementById('view-growth');
    clear(host);

    host.appendChild(
      el(
        'div',
        { class: 'page-head' },
        el(
          'div',
          {},
          el('h1', { text: 'Research & growth' }),
          el('p', { text: 'Track what beats the algorithm, scan YouTube for breakout topics, and maintain your documentary playbooks.' }),
        ),
        el('button', {
          type: 'button',
          class: 'btn btn-ghost btn-sm',
          text: 'Refresh',
          onClick: () => loadGrowth(true),
        }),
      ),
    );

    const tabs = [
      ['analytics', 'Analytics & Winners'],
      ['research', 'YouTube Research'],
      ['playbooks', 'Strategy Playbooks'],
    ];
    host.appendChild(
      el(
        'div',
        { class: 'tab-bar', role: 'tablist' },
        ...tabs.map(([id, label]) =>
          el('button', {
            type: 'button',
            role: 'tab',
            class: `tab-btn ${state.growthTab === id ? 'active' : ''}`,
            text: label,
            onClick: () => {
              state.growthTab = id;
              renderGrowth();
            },
          }),
        ),
      ),
    );

    if (state.growthTab === 'analytics') renderGrowthAnalytics(host);
    else if (state.growthTab === 'research') renderGrowthResearch(host);
    else renderGrowthPlaybooks(host);
  }

  function renderGrowthAnalytics(host) {
    if (!state.research) {
      host.appendChild(el('div', { class: 'panel muted', text: 'Loading channel analytics…' }));
      return;
    }
    const { episodes = [], totals = {} } = state.research.analytics || {};
    const wrap = el('div', { class: 'stack-md' });

    wrap.appendChild(
      el(
        'div',
        { class: 'summary-row', style: 'margin-bottom:0;' },
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: Number(totals.total_views || 0).toLocaleString() }), el('div', { class: 'stat-label', text: 'Logged views (local)' })),
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: totals.avg_ctr != null ? `${totals.avg_ctr}%` : '—' }), el('div', { class: 'stat-label', text: 'Average CTR' })),
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: totals.avg_retention != null ? `${totals.avg_retention}%` : '—' }), el('div', { class: 'stat-label', text: 'Average retention' })),
        el('div', { class: 'stat-tile' }, el('div', { class: 'stat-value', text: Number(totals.total_subs || 0).toLocaleString() }), el('div', { class: 'stat-label', text: 'Subscribers gained' })),
      ),
    );

    const tb = el('tbody');
    for (const row of episodes) {
      const p = row.performance || {};
      tb.appendChild(
        el(
          'tr',
          { class: 'clickable-row', onClick: () => openEpisode(row.id) },
          el('td', {}, el('div', { class: 'mono tiny muted', text: row.id }), el('strong', { text: row.title || row.id })),
          el('td', { text: p.views != null ? p.views.toLocaleString() : '—' }),
          el('td', { text: p.ctr_pct != null ? `${p.ctr_pct}%` : '—' }),
          el('td', { text: p.avg_view_pct != null ? `${p.avg_view_pct}%` : '—' }),
          el('td', { text: p.subs_gained != null ? p.subs_gained.toLocaleString() : '—' }),
          el('td', {}, el('span', { class: `badge ${row.has_seo ? 'badge-sage' : 'badge-amber'}`, text: row.has_seo ? 'SEO set' : 'No SEO' })),
        ),
      );
    }

    wrap.appendChild(
      el(
        'div',
        { class: 'panel table-wrap stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'Episode performance tracker' }), el('span', { class: 'tiny muted', text: 'Click any row to open it and log metrics under Review & Upload (stored locally, never pushed).' })),
          el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: "Ask Ultron what's working", onClick: () => quickUltron('Call episode_status and read docs/RETENTION_NOTES.md and docs/KEYWORDS.md. Compare my episodes (including performance metrics, SEO, and feedback flags) and recommend what topic and format to make next.') }),
        ),
        el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Episode' }), el('th', { text: 'Views' }), el('th', { text: 'CTR' }), el('th', { text: 'Retention' }), el('th', { text: 'Subs' }), el('th', { text: 'SEO' }))), tb),
      ),
    );

    const notes = state.research.retention_notes || '';
    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('h3', { text: 'Recent retention lessons' }),
          el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Edit Retention Notes', onClick: () => { state.growthTab = 'playbooks'; state.activePlaybook = 'retention'; renderGrowth(); } }),
        ),
        notes
          ? el('pre', { class: 'check-item', style: 'margin:0;white-space:pre-wrap;font-family:var(--font-sans);font-size:13px;max-height:220px;overflow:auto;', text: notes })
          : el('p', { class: 'muted tiny', style: 'margin:0;', text: 'No retention lessons logged yet. Paste a YouTube retention curve inside any episode\'s Review & Upload tab.' }),
      ),
    );
    host.appendChild(wrap);
  }

  function renderGrowthResearch(host) {
    if (!state.research) {
      host.appendChild(el('div', { class: 'panel muted', text: 'Loading YouTube research…' }));
      return;
    }
    const r = state.research;
    const isRunning = state.job && state.job.status === 'running';
    const wrap = el('div', { class: 'stack-md' });

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: 'Live YouTube scanners' }), el('span', { class: 'tiny muted', text: 'Reads public YouTube pages with no API key (saves results under research/out/, gitignored).' })),
          el('span', { class: `badge ${r.yt_dlp_installed ? 'badge-sage' : 'badge-amber'}`, text: r.yt_dlp_installed ? 'yt-dlp ready' : 'yt-dlp missing' }),
        ),
        !r.yt_dlp_installed
          ? el('div', { class: 'alert alert-warn tiny', text: 'Optional install to enable live scans: python3 -m pip install --break-system-packages yt-dlp' })
          : null,
        el(
          'div',
          { class: 'action-row' },
          el('button', { type: 'button', class: 'btn btn-primary btn-sm', disabled: isRunning || !r.yt_dlp_installed, text: 'Scan Breakout Topics', onClick: () => startJob({ action: 'research_topics' }) }),
          el('button', { type: 'button', class: 'btn btn-sm', disabled: isRunning || !r.yt_dlp_installed, text: 'Audit Channels', onClick: () => startJob({ action: 'research_channels' }) }),
          isRunning && state.job.episode === 'research'
            ? el('button', { type: 'button', class: 'btn btn-danger btn-sm', text: 'Stop scan', onClick: stopJob })
            : null,
        ),
        state.job && state.job.episode === 'research' && state.job.logs && state.job.logs.length
          ? el('pre', { class: 'log-box', id: 'job-log-box', text: state.job.logs.join('\n') })
          : null,
      ),
    );

    const topics = r.topics_results || [];
    if (topics.length) {
      const tb = el('tbody');
      for (const row of topics) {
        tb.appendChild(
          el(
            'tr',
            {},
            el('td', {}, el('strong', { text: row.topic || '' }), row.its_title ? el('div', { class: 'tiny soft', text: row.its_title }) : null),
            el('td', { text: row.over_100k || '0' }),
            el('td', { text: row.best_views ? Number(row.best_views).toLocaleString() : '—' }),
            el('td', { text: row.best_small_channel_views ? `${Number(row.best_small_channel_views).toLocaleString()} (${row.its_subs || '?'} subs)` : '—' }),
            el('td', { style: 'text-align:right;' }, el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Use Topic', onClick: () => openNewFilmModal(row.topic || '') })),
          ),
        );
      }
      wrap.appendChild(el('div', { class: 'panel table-wrap stack-sm' }, el('h3', { text: `Breakout topics (${topics.length})` }), el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Topic' }), el('th', { text: '100K+ vids' }), el('th', { text: 'Best views' }), el('th', { text: 'Small-channel win' }), el('th'))), tb)));
    } else {
      wrap.appendChild(el('div', { class: 'panel stack-sm' }, el('h3', { text: 'Breakout topics' }), el('p', { class: 'muted tiny', style: 'margin:0;', text: 'No live topic scan saved yet. Click "Scan Breakout Topics" above (after installing yt-dlp) to find small channels breaking out this year.' })));
    }

    const q = state.channelQuery.trim().toLowerCase();
    const useAudit = Array.isArray(r.audit_results) && r.audit_results.length > 0;
    const rawChannels = useAudit
      ? r.audit_results.map(c => ({
          handle: c.handle || '',
          name: c.name || c.error || '',
          subs: c.subs,
          median: c.median,
          hit3x: c.hit3x,
          minutes: c.minutes,
        }))
      : (r.channels_benchmark || []).map(c => ({
          handle: c.handle || '',
          name: c.name || '',
          subs: c.subscribers ? Number(c.subscribers) : null,
          median: c.median_views ? Number(c.median_views) : null,
          hit3x: c.share_3x_median ? Number(c.share_3x_median) : null,
          minutes: c.median_minutes || '',
        }));
    const filteredChannels = rawChannels.filter(c => !q || `${c.handle} ${c.name}`.toLowerCase().includes(q));
    const chTb = el('tbody');
    for (const c of filteredChannels.slice(0, 100)) {
      chTb.appendChild(
        el(
          'tr',
          {},
          el('td', {}, el('strong', { text: c.name || c.handle }), el('div', { class: 'tiny mono muted', text: c.handle })),
          el('td', { text: c.subs != null && !Number.isNaN(c.subs) ? Number(c.subs).toLocaleString() : '—' }),
          el('td', { text: c.median != null && !Number.isNaN(c.median) ? Number(c.median).toLocaleString() : '—' }),
          el('td', { text: c.hit3x != null && !Number.isNaN(c.hit3x) ? `${Math.round(Number(c.hit3x) * 100)}%` : '—' }),
          el('td', { text: c.minutes ? `${c.minutes}m` : '—' }),
        ),
      );
    }

    wrap.appendChild(
      el(
        'div',
        { class: 'panel table-wrap stack-sm' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: `Competitor channels (${filteredChannels.length})` }), el('span', { class: 'tiny muted', text: useAudit ? 'Showing latest live audit (research/out/channels.json)' : `Showing bundled ${rawChannels.length}-channel benchmark (research/channels.csv)` })),
          el('input', {
            type: 'search',
            class: 'input input-sm',
            style: 'max-width:220px;',
            placeholder: 'Filter handle or name…',
            value: state.channelQuery,
            onInput: e => { state.channelQuery = e.target.value; renderGrowth(); },
          }),
        ),
        filteredChannels.length
          ? el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Channel' }), el('th', { text: 'Subs' }), el('th', { text: 'Median views' }), el('th', { text: '3× hit rate' }), el('th', { text: 'Length' }))), chTb)
          : el('p', { class: 'muted tiny', style: 'margin:0;', text: 'No matching channels.' }),
      ),
    );

    const topicsEditor = el('textarea', { class: 'input mono', rows: 7, value: r.topics_txt || '' });
    const channelsEditor = el('textarea', { class: 'input mono', rows: 7, value: r.channels_txt || '' });
    wrap.appendChild(
      el(
        'details',
        { class: 'details-box' },
        el('summary', { text: 'Edit research/topics.txt (search list)' }),
        el(
          'div',
          { class: 'stack-sm' },
          topicsEditor,
          el('div', {}, el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Save topics.txt', onClick: () => saveResearchList('topics', topicsEditor.value) })),
        ),
      ),
    );
    wrap.appendChild(
      el(
        'details',
        { class: 'details-box' },
        el('summary', { text: 'Edit research/channels.txt (channel audit list)' }),
        el(
          'div',
          { class: 'stack-sm' },
          channelsEditor,
          el('div', {}, el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Save channels.txt', onClick: () => saveResearchList('channels', channelsEditor.value) })),
        ),
      ),
    );
    host.appendChild(wrap);
  }

  function renderGrowthPlaybooks(host) {
    if (!state.playbooks) {
      host.appendChild(el('div', { class: 'panel muted', text: 'Loading strategy playbooks…' }));
      return;
    }
    const items = state.playbooks;
    const active = items.find(p => p.key === state.activePlaybook) || items[0];
    if (!active) return;

    const wrap = el('div', { class: 'stack-md' });
    wrap.appendChild(
      el(
        'div',
        { class: 'subtab-bar' },
        ...items.map(p =>
          el('button', {
            type: 'button',
            class: `pill-btn ${p.key === active.key ? 'active' : ''}`,
            text: p.title,
            onClick: () => { state.activePlaybook = p.key; renderGrowth(); },
          }),
        ),
      ),
    );

    const editor = el('textarea', { class: 'input mono', rows: 20, value: active.content || '', id: 'playbook-editor' });
    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el('div', {}, el('h3', { text: active.title }), el('span', { class: 'tiny mono muted', text: active.path })),
          el(
            'div',
            { class: 'action-row' },
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Ask Ultron to improve', onClick: () => quickUltron(`Read ${active.path} and propose concrete improvements tailored to a cut-paper animated finance documentary channel using edit_file.`) }),
            el('button', {
              type: 'button',
              class: 'btn btn-primary btn-sm',
              text: 'Save Playbook',
              onClick: async () => {
                try {
                  await api(`/api/playbooks/${encodeURIComponent(active.key)}`, {
                    method: 'POST',
                    body: JSON.stringify({ content: editor.value }),
                  });
                  active.content = editor.value;
                  if (active.key === 'retention') state.research = null;
                  toast(`${active.title} saved`, 'ok');
                } catch (err) {
                  toast(err.message, 'error');
                }
              },
            }),
          ),
        ),
        editor,
      ),
    );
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
      host.appendChild(el('div', { class: 'panel muted', text: 'Checking setup…' }));
      return;
    }

    const isDesktop = Boolean(s.desktop_mode);
    const cloudAuth = Boolean(state.cloud && state.cloud.gh_authenticated);
    const mem = s.memory_gb || {};

    host.appendChild(
      el(
        'div',
        { class: 'page-head' },
        el(
          'div',
          {},
          el('h1', { text: isDesktop ? 'Settings & Desktop Status' : 'System & Windows 11 setup' }),
          el('p', { text: isDesktop ? 'Native Windows app · keys stay privately in your Windows AppData folder.' : 'Crash-safe status check for running documentaries smoothly on a 16 GB RAM laptop.' }),
        ),
        el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Refresh', onClick: () => { state.settingsTestResult = null; loadSystem(); loadCloud(true); } }),
      ),
    );

    const wrap = el('div', { class: 'stack-md' });

    /* --- App Settings & Keys (Saved Privately on Your PC) --- */
    const gemInput = el('input', {
      type: 'password',
      class: 'input mono',
      autocomplete: 'off',
      placeholder: s.gemini_key_configured ? 'Saved — paste a new key to replace' : 'Paste AIza... key from Google AI Studio',
    });
    const ghInput = el('input', {
      type: 'password',
      class: 'input mono',
      autocomplete: 'off',
      placeholder: s.github_token_configured ? 'Saved — paste a new token to replace' : 'Paste fine-grained github_pat_... token',
    });
    const repoInput = el('input', {
      type: 'text',
      class: 'input mono',
      value: s.github_repo || 'ofekdepaauw-ui/longform-documentary-engine',
      placeholder: 'owner/repo',
    });
    const testOut = el('div', { class: 'stack-sm hidden' });

    function renderSettingsResult() {
      clear(testOut);
      const saved = state.settingsTestResult;
      if (!saved) {
        testOut.classList.add('hidden');
        return;
      }
      const items = [];
      if (saved.error) {
        items.push(el('div', { class: 'alert alert-error', text: saved.error }));
      } else {
        if (saved.gemini) items.push(el('div', { class: `alert ${saved.gemini.ok ? 'alert-ok' : 'alert-warn'}`, text: `Gemini: ${saved.gemini.message}` }));
        if (saved.github) items.push(el('div', { class: `alert ${saved.github.ok ? 'alert-ok' : 'alert-warn'}`, text: `GitHub: ${saved.github.message}` }));
      }
      if (items.length) {
        testOut.classList.remove('hidden');
        items.forEach(n => testOut.appendChild(n));
      } else {
        testOut.classList.add('hidden');
      }
    }
    renderSettingsResult();

    async function saveSettingsForm(extra = {}) {
      state.settingsTestResult = null;
      renderSettingsResult();
      try {
        const body = {
          github_repo: repoInput.value.trim(),
          test: true,
          ...extra,
        };
        if (gemInput.value.trim()) body.gemini_api_key = gemInput.value.trim();
        if (ghInput.value.trim()) body.github_token = ghInput.value.trim();
        const res = await api('/api/settings', { method: 'POST', body: JSON.stringify(body) });
        gemInput.value = '';
        ghInput.value = '';
        const t = res.tests || {};
        state.settingsTestResult = (t.gemini || t.github) ? t : null;
        renderSettingsResult();
        toast('Settings saved privately', 'ok');
        await Promise.all([loadSystem(), loadCloud(true), loadUltron()]);
      } catch (err) {
        state.settingsTestResult = { error: err.message };
        renderSettingsResult();
      }
    }

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-md' },
        el(
          'div',
          { class: 'panel-head', style: 'margin-bottom:0;' },
          el(
            'div',
            {},
            el('h3', { text: 'App Settings & Keys (Saved Privately on Your PC)' }),
            el('span', { class: 'tiny muted', text: 'Stored outside Git in your personal OS config folder. Raw keys are never sent back to the UI.' }),
          ),
          el('button', { type: 'button', class: 'btn btn-primary btn-sm', text: 'Save & Test Connections', onClick: () => saveSettingsForm() }),
        ),
        el(
          'div',
          { class: 'field' },
          el(
            'div',
            { style: 'display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;' },
            el('span', { text: 'Gemini API key' }),
            el(
              'div',
              { class: 'action-row' },
              el('span', { class: `badge ${s.gemini_key_configured ? 'badge-sage' : 'badge-amber'}`, text: s.gemini_key_configured ? 'Saved' : 'Not set' }),
              el('a', { href: 'https://aistudio.google.com/apikey', target: '_blank', rel: 'noopener noreferrer', class: 'tiny', style: 'color:var(--accent);font-weight:600;', text: 'Get free key ↗' }),
              s.gemini_key_configured ? el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Clear', onClick: () => saveSettingsForm({ clear_gemini: true, test: false }) }) : null,
            ),
          ),
          gemInput,
        ),
        el(
          'div',
          { class: 'field' },
          el(
            'div',
            { style: 'display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;' },
            el('span', { text: 'GitHub Access Token (for Cloud Render & Downloads)' }),
            el(
              'div',
              { class: 'action-row' },
              el('span', { class: `badge ${s.github_token_configured ? 'badge-sage' : 'badge-amber'}`, text: s.github_token_configured ? 'Saved' : 'Not set' }),
              el('a', { href: 'https://github.com/settings/personal-access-tokens/new', target: '_blank', rel: 'noopener noreferrer', class: 'tiny', style: 'color:var(--accent);font-weight:600;', text: 'Create token ↗' }),
              s.github_token_configured ? el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Clear', onClick: () => saveSettingsForm({ clear_github: true, test: false }) }) : null,
            ),
          ),
          ghInput,
          el('span', { class: 'tiny muted', text: 'Fine-grained token scope: select your repository only → Permissions: Contents (Read & write), Actions (Read & write).' }),
        ),
        el(
          'div',
          { class: 'field-row' },
          el('label', { class: 'field' }, el('span', { text: 'GitHub Repository (owner/repo)' }), repoInput),
          el('div', { class: 'field' }, el('span', { text: 'Workspace folder' }), el('div', { class: 'check-item mono tiny', style: 'padding:8px 10px;', text: s.workspace_dir || s.repo_root || '' })),
        ),
        testOut,
      ),
    );

    const checks = isDesktop
      ? [
          ['Documentary Studio Desktop', true, `v${s.studio_version || '1.3.0'} · native window (~80–120 MB RAM)`],
          ['Workspace folder', Boolean(s.workspace_dir), s.workspace_dir || ''],
          ['Gemini API key', s.gemini_key_configured, s.gemini_key_configured ? 'Configured (Ultron uses Gemini automatically — 0 MB local RAM)' : 'Paste your free key above'],
          ['Cloud Render (GitHub)', Boolean(cloudAuth || s.github_token_configured), cloudAuth ? `Connected to ${(state.cloud && state.cloud.repo) || s.github_repo}` : 'Paste your GitHub token above for 1-click cloud renders'],
          ['YouTube Research (yt-dlp)', Boolean(s.yt_dlp_installed), s.yt_dlp_installed ? 'Bundled & ready for live topic/channel scans' : 'Not available in this build'],
          ['Ultron local AI (Ollama — optional)', s.ollama_online, s.ollama_online ? `${s.ollama_models.length} model(s) online` : 'Optional — leave closed on 16 GB RAM when using Gemini'],
        ]
      : [
          ['Python', Boolean(s.python), s.python || 'Missing'],
          ['Narrator (Jett + ONNX scorer)', s.jett_installed, s.jett_installed ? 'Installed in ~/jett' : 'Run: bash setup.sh voice'],
          ['Node.js', Boolean(s.node), s.node || 'Run: bash setup.sh film'],
          ['ffmpeg / ffprobe', Boolean(s.ffmpeg && s.ffprobe), s.ffmpeg || 'Run: bash setup.sh'],
          ['Chromium renderer', s.chromium_installed, s.chromium_installed ? 'Ready' : 'Run: bash setup.sh film'],
          ['Cloud Render (GitHub)', Boolean(cloudAuth || s.github_token_configured), cloudAuth ? `Connected${state.cloud && state.cloud.repo ? ` to ${state.cloud.repo}` : ''}` : s.gh_installed ? 'Add token above or run: gh auth login' : 'Add a GitHub token above (or install gh CLI)'],
          ['YouTube Research (yt-dlp)', Boolean(s.yt_dlp_installed), s.yt_dlp_installed ? 'Ready for live topic & channel scans' : 'Optional — python3 -m pip install --break-system-packages yt-dlp'],
          ['Ultron local AI (Ollama)', s.ollama_online, s.ollama_online ? `${s.ollama_models.length} model(s) ready (close Ollama when using Gemini to free ~5.5 GB)` : 'Optional — leave closed on 16 GB RAM when using Gemini'],
          ['Gemini API key', s.gemini_key_configured, s.gemini_key_configured ? 'Configured (Ultron defaults to Gemini to save ~5.5 GB RAM)' : 'Paste your free key above or save in ~/.studio_secrets'],
        ];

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
    wrap.appendChild(el('div', { class: 'panel table-wrap' }, el('table', {}, el('thead', {}, el('tr', {}, el('th', { text: 'Component' }), el('th', { text: 'Status' }), el('th', { text: 'Details' }))), tb)));

    if (!isDesktop) {
      const wslCfg = '[wsl2]\nmemory=6GB\nswap=10GB\nprocessors=4\nnetworkingMode=mirrored\n';
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el(
            'div',
            { class: 'panel-head', style: 'margin-bottom:0;' },
            el('h3', { text: 'Recommended Windows 11 .wslconfig (16 GB RAM — Crash-Safe)' }),
            el('button', { type: 'button', class: 'btn btn-ghost btn-sm', text: 'Copy', onClick: () => navigator.clipboard.writeText(wslCfg).then(() => toast('Copied .wslconfig', 'ok')) }),
          ),
          el('p', { class: 'soft tiny', text: 'Save this file at C:\\Users\\<You>\\.wslconfig and run "wsl --shutdown" once. Hard-caps WSL2 at 6 GB so it cannot starve Windows 11 (~10 GB stays free for Windows and your browser).' }),
          el('pre', { class: 'check-item mono', style: 'margin:0;', text: wslCfg }),
          mem.MemTotal ? el('p', { class: 'muted tiny', text: `Detected here: ${mem.MemTotal} GB RAM (${mem.MemAvailable ?? '?'} GB free), ${mem.SwapTotal ?? 0} GB swap${s.wsl_detected ? ' · WSL2 detected' : ''}.` }) : null,
        ),
      );
    } else if (mem.MemTotal) {
      wrap.appendChild(
        el(
          'div',
          { class: 'panel stack-sm' },
          el('h3', { text: 'PC memory' }),
          el('p', { class: 'soft tiny', style: 'margin:0;', text: `Detected ${mem.MemTotal} GB total RAM (${mem.MemAvailable ?? '?'} GB free). Heavy voice & 1080p video rendering runs in GitHub Actions so this app stays around ~80–120 MB RAM.` }),
        ),
      );
    }

    wrap.appendChild(
      el(
        'div',
        { class: 'panel stack-sm' },
        el('h3', { text: isDesktop ? 'How Cloud Render keeps your laptop fast' : '16 GB RAM crash-prevention tips' }),
        el('p', {
          class: 'soft',
          style: 'margin:0;',
          text: isDesktop
            ? 'All script writing, SEO editing, Ultron coaching, and YouTube research run cleanly here on your PC. When you click Render in Cloud (GitHub Actions), GitHub records Jett and encodes the 1080p film on free public-repo servers while your laptop stays cool. Click Download Finished Film when it finishes.'
            : 'Use Cloud Render (GitHub Actions) inside any episode to keep laptop usage around ~80 MB RAM (free on public repos, identical 1080p quality). For local renders, keep Low-RAM mode checked (1 Chromium worker + isolated voice scorer saves ~2–3 GB) and close Ollama so Gemini handles Ultron with 0 MB laptop RAM (~5.5 GB saved). Clicking "Stop cleanly" always keeps finished voice lines and shots.',
        }),
      ),
    );
    host.appendChild(wrap);
  }

  /* ---------- Ultron v0.4 Sidebar ---------- */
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
          ['Optimize SEO', `Inspect ${epId} and docs/KEYWORDS.md, then propose an improved seo.json using edit_episode_file.`],
          ['Check voice', `Look at voice_low_scores and say_overrides in ${epId} and tell me what Jett struggled with.`],
          ['Suggest SFX', `Review ${epId} and recommend sound effects from library/sfx/manifest.json for the key beats.`],
        ]
      : [
          ['Status report', 'Use episode_status to summarize all films (including SEO/feedback/performance) and tell me which one to finish next.'],
          ['Winning strategy', 'Read docs/MONETIZATION.md, docs/RETENTION_NOTES.md, and call episode_status. Recommend what video to make next.'],
          ['SEO keywords', 'Read docs/KEYWORDS.md and suggest 5 high-CTR topic + title ideas (<= 60 chars) for our channel.'],
          ['Repo health', 'Check git_status and summarize the current workspace.'],
        ];
    for (const [label, prompt] of prompts) {
      chips.appendChild(el('button', { type: 'button', class: 'chip', text: label, onClick: () => quickUltron(prompt) }));
    }

    const msgs = document.getElementById('ultron-messages');
    const wasBottom = msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 60;
    clear(msgs);
    if (!u.messages || !u.messages.length) {
      msgs.appendChild(el('div', { class: 'ultron-empty', text: 'Ask Ultron to audit a script, inspect voice scores & checklist readiness, optimize seo.json, analyze feedback.md, update playbooks, or run safe studio steps. Nothing changes without your approval.' }));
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
    if (!state.cloud) loadCloud();
    try {
      state.episodeDetail = await api(`/api/episodes/${encodeURIComponent(epId)}`);
      renderEpisode();
      renderTopbar();
      await loadUltron();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function loadGrowth(force = false) {
    try {
      if (force || !state.research) {
        state.research = await api('/api/research');
      }
      if (force || !state.playbooks) {
        const pb = await api('/api/playbooks');
        state.playbooks = pb.playbooks || [];
      }
      if (state.view === 'growth') renderGrowth();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function saveResearchList(kind, content) {
    try {
      await api('/api/research/lists', { method: 'POST', body: JSON.stringify({ kind, content }) });
      if (state.research) {
        if (kind === 'topics') state.research.topics_txt = content;
        else state.research.channels_txt = content;
      }
      toast(`Saved research/${kind}.txt`, 'ok');
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function switchView(view) {
    state.view = view;
    if (view !== 'episode') state.currentEpisodeId = null;
    showActiveView();
    if (view === 'library') await loadEpisodes();
    if (view === 'growth') await loadGrowth();
    if (view === 'audio') {
      if (!state.audio) state.audio = await api('/api/library/audio').catch(() => null);
      renderAudioLibrary();
    }
    if (view === 'system') await loadSystem();
    await loadUltron();
  }

  async function loadCloud(force = false) {
    try {
      state.cloud = await api(`/api/cloud/status${force ? '?force=1' : ''}`);
      if (state.view === 'episode' && state.epTab === 'overview') renderEpisode();
      if (state.view === 'system') renderSystem();
    } catch (_) {
      /* keep prior state on transient network error */
    }
  }

  async function loadSystem() {
    try {
      state.system = await api('/api/system');
      if (state.view === 'system') renderSystem();
      if (!state.cloud) loadCloud();
    } catch (err) {
      toast(err.message, 'error');
    }
  }

  async function startJob(spec) {
    const payload = { ...spec };
    if (payload.low_ram === undefined) payload.low_ram = state.lowRam;
    try {
      state.job = await api('/api/jobs/start', { method: 'POST', body: JSON.stringify(payload) });
      toast(`Started: ${state.job.action}`, 'ok');
      renderTopbar();
      if (state.view === 'episode') renderEpisode();
      if (state.view === 'growth') renderGrowth();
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
      if (state.view === 'growth') renderGrowth();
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

  function openNewFilmModal(prefillTopic = '') {
    document.getElementById('new-film-error').classList.add('hidden');
    if (typeof prefillTopic === 'string' && prefillTopic.trim()) {
      state.newMode = 'automated';
      document.querySelectorAll('[data-new-mode]').forEach(b => b.classList.toggle('active', b.dataset.newMode === 'automated'));
      document.getElementById('new-fields-ready').classList.add('hidden');
      document.getElementById('new-fields-auto').classList.remove('hidden');
      document.getElementById('new-auto-topic').value = prefillTopic.trim();
    }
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
    document.getElementById('btn-new-film').addEventListener('click', () => openNewFilmModal());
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
              rounds: Number(document.getElementById('new-auto-rounds').value || 3),
              voice: document.getElementById('new-auto-voice').value || 'jett',
              links: document.getElementById('new-auto-links').value.trim(),
              no_ai: document.getElementById('new-auto-offline').checked,
              cloud: document.getElementById('new-auto-cloud').checked,
            }),
          });
          const useCloud = document.getElementById('new-auto-cloud').checked;
          state.job = res.job;
          closeNewFilmModal();
          toast(useCloud ? 'Cloud render queued on GitHub Actions!' : 'Automated writer started!', 'ok');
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
        if ((state.view === 'episode' && state.epTab === 'overview') || (state.view === 'growth' && j.episode === 'research')) {
          const box = document.getElementById('job-log-box');
          if (box && j.logs) {
            box.textContent = j.logs.join('\n');
            box.scrollTop = box.scrollHeight;
          } else if (state.view === 'growth') {
            renderGrowth();
          } else {
            renderEpisode();
          }
        }
        if (finished) {
          toast(`Job ${j.status}: ${j.action}`, j.status === 'done' ? 'ok' : j.status === 'waiting' ? '' : 'error');
          await loadEpisodes();
          if (j.episode === 'research') {
            await loadGrowth(true);
          } else {
            if (j.action && String(j.action).includes('cloud')) {
              await loadCloud(true);
            }
            if (state.view === 'episode' && state.currentEpisodeId) {
              state.episodeDetail = await api(`/api/episodes/${encodeURIComponent(state.currentEpisodeId)}`).catch(() => state.episodeDetail);
              renderEpisode();
            }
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
