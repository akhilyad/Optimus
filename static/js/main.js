/**
 * Optimus - AI Job Copilot
 * Main JavaScript
 */

// ============================================================
// SOCKET.IO - Real-time updates
// ============================================================
let socket;

function initSocket() {
  try {
    socket = io();

    socket.on('connect', () => {
      console.log('[Optimus] Connected to server');
    });

    socket.on('activity_log', (data) => {
      prependActivityLog(data);
    });

    socket.on('scrape_status', (data) => {
      const btn = document.getElementById('scrapeBtn');
      const spinner = document.getElementById('scrapingSpinner');

      if (data.status === 'started') {
        if (btn) btn.disabled = true;
        if (spinner) spinner.classList.remove('d-none');
        showToast('Job scraping started...', 'info');
      } else if (data.status === 'complete') {
        if (btn) btn.disabled = false;
        if (spinner) spinner.classList.add('d-none');
        showToast(data.message, 'success');
        // Reload to show new jobs
        setTimeout(() => {
          if (window.location.pathname === '/' || window.location.pathname.includes('/jobs')) {
            location.reload();
          }
        }, 2000);
      } else if (data.status === 'error') {
        if (btn) btn.disabled = false;
        if (spinner) spinner.classList.add('d-none');
        showToast('Scraping error: ' + data.message, 'error');
      }
    });

    socket.on('scrape_progress', (data) => {
      showToast(`Found ${data.new} of ${data.total} jobs...`, 'info');
    });

    socket.on('apply_status', (data) => {
      if (data.status === 'success') {
        showToast(data.message || 'Application submitted!', 'success');
      } else if (data.status === 'failed' || data.status === 'error') {
        showToast(data.message || 'Application failed', 'warning');
      }
    });

    socket.on('autopilot_status', (data) => {
      updateAutopilotUI(data.active);
      showToast(data.message, data.active ? 'success' : 'info');
    });

    socket.on('autopilot_progress', (data) => {
      const msg = data.success
        ? `Applied to ${data.job_title} at ${data.company}`
        : `Failed: ${data.job_title} at ${data.company}`;
      showToast(msg, data.success ? 'success' : 'warning');
    });

  } catch (e) {
    console.warn('[Optimus] Socket.IO not available:', e);
  }
}

// ============================================================
// TOAST NOTIFICATIONS
// ============================================================
function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toastContainer');
  if (!container) return;

  const icons = {
    success: 'check-circle-fill',
    error: 'exclamation-circle-fill',
    warning: 'exclamation-triangle-fill',
    info: 'info-circle-fill'
  };

  const colors = {
    success: '#34d399',
    error: '#f87171',
    warning: '#fbbf24',
    info: '#60a5fa'
  };

  const toast = document.createElement('div');
  toast.className = `toast-custom ${type}`;
  toast.innerHTML = `
    <i class="bi bi-${icons[type] || icons.info}" style="color:${colors[type]};font-size:16px;flex-shrink:0"></i>
    <span style="flex:1;font-size:13px">${message}</span>
    <button onclick="this.parentElement.remove()" style="background:none;border:none;color:#64748b;padding:0;font-size:14px;cursor:pointer">
      <i class="bi bi-x-lg"></i>
    </button>
  `;

  container.appendChild(toast);
  setTimeout(() => toast.remove(), duration);
}

// ============================================================
// JOB SCRAPING
// ============================================================
function triggerScrape() {
  const btn = document.getElementById('scrapeBtn');
  const spinner = document.getElementById('scrapingSpinner');

  if (btn && btn.disabled) return;
  if (btn) btn.disabled = true;
  if (spinner) spinner.classList.remove('d-none');

  fetch('/api/scrape', { method: 'POST' })
    .then(r => r.json())
    .then(data => {
      if (!data.success) {
        showToast(data.message, 'warning');
        if (btn) btn.disabled = false;
        if (spinner) spinner.classList.add('d-none');
      }
    })
    .catch(err => {
      showToast('Failed to start scraping', 'error');
      if (btn) btn.disabled = false;
      if (spinner) spinner.classList.add('d-none');
    });
}

// ============================================================
// JOB ACTIONS
// ============================================================
function saveJob(jobId, btnEl) {
  fetch(`/jobs/${jobId}/save`, { method: 'POST' })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        const icon = btnEl.querySelector('i');
        if (icon) {
          icon.className = 'bi bi-bookmark-fill';
        }
        showToast('Job saved!', 'success');
      }
    });
}

function hideJob(jobId, btnEl) {
  if (!confirm('Hide this job? It will be removed from your list.')) return;
  fetch(`/jobs/${jobId}/hide`, { method: 'POST' })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        const card = document.querySelector(`[data-job-id="${jobId}"]`);
        if (card) {
          card.style.opacity = '0';
          card.style.transform = 'scale(0.95)';
          card.style.transition = 'all 0.3s';
          setTimeout(() => card.remove(), 300);
        }
        showToast('Job hidden', 'info');
      }
    });
}

// ============================================================
// AUTOPILOT
// ============================================================
let autopilotActive = false;

function toggleAutopilot() {
  if (autopilotActive) {
    fetch('/api/autopilot/stop', { method: 'POST' })
      .then(r => r.json())
      .then(data => {
        showToast(data.message, 'info');
        updateAutopilotUI(false);
      });
  } else {
    fetch('/api/autopilot/start', { method: 'POST' })
      .then(r => r.json())
      .then(data => {
        if (data.success) {
          updateAutopilotUI(true);
          showToast(data.message, 'success');
        } else {
          showToast(data.message, 'warning');
        }
      });
  }
}

function updateAutopilotUI(active) {
  autopilotActive = active;

  const dot = document.getElementById('autopilotDot');
  const label = document.getElementById('autopilotLabel');
  const desc = document.getElementById('autopilotDesc');
  const icon = document.getElementById('autopilotIcon');
  const actionBtn = document.getElementById('autopilotActionBtn');

  if (dot) {
    dot.classList.toggle('active', active);
  }

  if (label) {
    label.textContent = active ? 'Autopilot Running' : 'Autopilot Off';
  }

  if (desc) {
    desc.textContent = active ? 'Applying to matching jobs...' : 'Click power to start';
  }

  if (icon) {
    icon.style.color = active ? '#34d399' : '';
  }

  if (actionBtn) {
    actionBtn.className = `action-btn ${active ? 'danger' : 'success'}`;
    const titleEl = actionBtn.querySelector('.action-title');
    if (titleEl) titleEl.textContent = active ? 'Stop Autopilot' : 'Start Autopilot';
  }
}

// ============================================================
// ACTIVITY LOG (real-time)
// ============================================================
function prependActivityLog(log) {
  const feed = document.getElementById('activityFeed');
  if (!feed) return;

  const item = document.createElement('div');
  item.className = `activity-item ${log.level}`;
  item.innerHTML = `
    <span class="activity-dot ${log.level}"></span>
    <div class="activity-content">
      <div class="activity-msg">${escapeHtml(log.message)}</div>
      <div class="activity-time">Just now</div>
    </div>
  `;

  feed.insertBefore(item, feed.firstChild);

  // Keep max 20 items
  while (feed.children.length > 20) {
    feed.removeChild(feed.lastChild);
  }
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.appendChild(document.createTextNode(text));
  return div.innerHTML;
}

// ============================================================
// SIDEBAR TOGGLE (mobile)
// ============================================================
function toggleSidebar() {
  const sidebar = document.getElementById('sidebar');
  if (sidebar) sidebar.classList.toggle('open');
}

// ============================================================
// OLLAMA STATUS CHECK
// ============================================================
function checkOllamaStatus() {
  fetch('/api/ollama/status')
    .then(r => r.json())
    .then(data => {
      const dot = document.querySelector('.ollama-dot');
      const text = document.querySelector('.ollama-text');

      if (dot) dot.classList.toggle('online', data.available);
      if (text) {
        text.textContent = data.available
          ? `AI Active (${data.models[0] || 'model'})`
          : 'AI Offline (templates)';
      }
    })
    .catch(() => {
      const text = document.querySelector('.ollama-text');
      if (text) text.textContent = 'AI Offline (templates)';
    });
}

// ============================================================
// NEW JOBS COUNT
// ============================================================
function updateNewJobsCount() {
  fetch('/api/stats')
    .then(r => r.json())
    .then(data => {
      const el = document.getElementById('new-jobs-count');
      if (el) {
        el.textContent = data.new_jobs || 0;
        el.style.display = data.new_jobs > 0 ? 'inline-flex' : 'none';
      }
    })
    .catch(() => {});
}

// ============================================================
// INITIALIZE
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
  initSocket();
  checkOllamaStatus();
  updateNewJobsCount();

  // Auto-refresh stats every 30 seconds
  setInterval(updateNewJobsCount, 30000);

  // Re-check Ollama every 60 seconds
  setInterval(checkOllamaStatus, 60000);

  // Tooltips
  const tooltips = document.querySelectorAll('[title]');
  tooltips.forEach(el => {
    if (typeof bootstrap !== 'undefined') {
      new bootstrap.Tooltip(el, { trigger: 'hover' });
    }
  });

  console.log('[Optimus] Initialized. Free AI Job Copilot ready.');
});
