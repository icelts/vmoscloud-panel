async function fetchJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `HTTP ${response.status}`);
  }
  return response.json();
}

const ENV_HELP = {
  "VMOS_ACCESS_KEY_ID": "VMOS API \u7684 AccessKey ID\uff0c\u7528\u4e8e\u7b7e\u540d\u9274\u6743\u3002",
  "VMOS_SECRET_ACCESS_KEY": "VMOS API \u7684 SecretKey\uff0c\u7528\u4e8e\u7b7e\u540d\u9274\u6743\uff08\u6ce8\u610f\u4fdd\u5bc6\uff09\u3002",
  "VMOS_PAD_CODE": "\u4e91\u624b\u673a\u5b9e\u4f8b\u7f16\u53f7\uff08\u8bbe\u5907 ID\uff09\u3002",
  "VMOS_HOST": "VMOS API \u57df\u540d\uff0c\u9ed8\u8ba4 api.vmoscloud.com\u3002",
  "VMOS_TIMEOUT_S": "API \u8bf7\u6c42\u8d85\u65f6\u65f6\u95f4\uff08\u79d2\uff09\u3002",
  "VMOS_COUNTRY_CODE": "\u4e00\u952e\u65b0\u673a\u56fd\u5bb6\u7801\uff08ISO \u4e24\u4f4d\uff09\uff0c\u5f71\u54cd SIM \u56fd\u5bb6\u3002",
  "VMOS_REAL_PHONE_TEMPLATE_ID": "\u6307\u5b9a\u771f\u673a\u6a21\u677f ID\uff1b\u4e3a\u7a7a\u5219\u4e0d\u6307\u5b9a\u3002",
  "VMOS_REPLACEMENT_REAL_ADI_FLAG": "\u771f\u673a\u968f\u673a\u6a21\u677f\u5f00\u5173\uff1atrue \u65f6\u7531\u670d\u52a1\u7aef\u968f\u673a\u9009\u6a21\u677f\u3002",
  "VMOS_EXCLUDE_REAL_PHONE_TEMPLATE_IDS": "\u968f\u673a\u6a21\u677f\u65f6\u9700\u6392\u9664\u7684\u6a21\u677f ID \u5217\u8868\uff08\u9017\u53f7\u5206\u9694\uff09\u3002",
  "VMOS_TARGET_APP_URL": "\u76ee\u6807\u5e94\u7528\u4e0b\u8f7d URL\uff08\u4e3a\u7a7a\u5219\u4ece\u4e91\u6587\u4ef6\u89e3\u6790\uff09\u3002",
  "VMOS_TARGET_APP_NAME": "\u4e91\u6587\u4ef6\u4e2d\u76ee\u6807\u5e94\u7528\u540d\u79f0\uff0c\u7528\u4e8e\u89e3\u6790\u4e0b\u8f7d\u5730\u5740\u3002",
  "VMOS_TARGET_APP_PACKAGE": "\u76ee\u6807\u5e94\u7528\u5305\u540d\uff1b\u542f\u52a8/\u89e3\u6790\u65f6\u4f18\u5148\u4f7f\u7528\u3002",
  "VMOS_AUTOO_URL": "autoo \u5e94\u7528\u4e0b\u8f7d URL\uff08\u4e3a\u7a7a\u5219\u4ece\u4e91\u6587\u4ef6\u89e3\u6790\uff09\u3002",
  "VMOS_AUTOO_APP_NAME": "\u4e91\u6587\u4ef6\u4e2d autoo \u5e94\u7528\u540d\u79f0\u3002",
  "VMOS_AUTOO_PACKAGE": "autoo \u5e94\u7528\u5305\u540d\u3002",
  "VMOS_AUTOO_CONFIG_PATH": "autoo \u914d\u7f6e\u5199\u5165\u7684\u8bbe\u5907\u8def\u5f84\u3002",
  "VMOS_PROXY_API_TEMPLATE": "\u4ee3\u7406 API \u6a21\u677f URL\uff0c\u4f7f\u7528 {token} \u5360\u4f4d\u3002",
  "VMOS_PROXY_TOKEN": "\u4ee3\u7406 API \u7684 token\u3002",
  "VMOS_PROXY_HOST": "\u56fa\u5b9a\u4ee3\u7406\u4e3b\u673a\uff08\u586b\u5199\u5219\u4e0d\u8d70\u4ee3\u7406 API\uff09\u3002",
  "VMOS_PROXY_PORT": "\u56fa\u5b9a\u4ee3\u7406\u7aef\u53e3\u3002",
  "VMOS_PROXY_ACCOUNT": "\u56fa\u5b9a\u4ee3\u7406\u8d26\u53f7\u3002",
  "VMOS_PROXY_PASSWORD": "\u56fa\u5b9a\u4ee3\u7406\u5bc6\u7801\u3002",
  "VMOS_PROXY_TYPE": "\u4ee3\u7406\u534f\u8bae\u504f\u597d\uff08http/https/socks\uff09\u3002",
  "VMOS_PROXY_MODE": "\u4ee3\u7406\u6a21\u5f0f\uff1aproxy \u6216 direct\u3002",
  "VMOS_PROXY_NAME": "VMOS \u5185\u4ee3\u7406\u914d\u7f6e\u540d\u79f0\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_PROXY_METHOD": "\u4ee3\u7406\u8bbe\u7f6e\u65b9\u5f0f\uff1aset_proxy \u6216 smart_ip\u3002",
  "VMOS_PROXY_RESET_URL": "\u91cd\u7f6e\u4ee3\u7406 IP \u7684 URL\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_COUNTRY": "\u667a\u80fd IP \u56fd\u5bb6\u4ee3\u7801\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_IP": "\u667a\u80fd IP \u56fa\u5b9a IP\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_LOC": "\u667a\u80fd IP \u5b9a\u4f4d\u5750\u6807\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_CITY": "\u667a\u80fd IP \u57ce\u5e02\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_REGION": "\u667a\u80fd IP \u5dde/\u7701\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_TIMEZONE": "\u667a\u80fd IP \u65f6\u533a\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_SMART_IP_WAIT_S": "\u667a\u80fd IP \u8bbe\u7f6e\u540e\u7b49\u5f85\u79d2\u6570\u518d\u67e5\u4efb\u52a1\u72b6\u6001\u3002",
  "VMOS_SMART_IP_IGNORE_FAIL": "\u667a\u80fd IP \u5931\u8d25\u662f\u5426\u5ffd\u7565\uff08true/false\uff09\u3002",
  "VMOS_SKIP_SMART_IP_CHECK": "\u8df3\u8fc7\u667a\u80fd IP \u53ef\u7528\u6027\u68c0\u6d4b\u3002",
  "VMOS_SWITCH_PROXY": "\u662f\u5426\u5728\u6d41\u7a0b\u4e2d\u5207\u6362\u4ee3\u7406\u3002",
  "VMOS_PROXY_MIN_INTERVAL_S": "\u4ee3\u7406\u83b7\u53d6/\u91cd\u7f6e\u6700\u5c0f\u95f4\u9694\uff08\u79d2\uff09\u3002",
  "VMOS_PROXY_TIMEOUT_S": "\u4ee3\u7406 API \u8bf7\u6c42\u8d85\u65f6\uff08\u79d2\uff09\u3002",
  "VMOS_PANEL_URL": "\u9762\u677f\u56de\u8c03\u57fa\u7840\u5730\u5740\uff08\u8bbe\u5907\u56de\u8c03\u5230\u8fd9\u91cc\uff09\u3002",
  "VMOS_CALLBACK_PATH": "\u56de\u8c03\u8def\u5f84\uff08\u62fc\u5230 VMOS_PANEL_URL\uff09\u3002",
  "VMOS_CALLBACK_TOKEN": "\u56de\u8c03\u9274\u6743 token\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_CALLBACK_EVENT": "\u7b49\u5f85\u7684\u56de\u8c03\u4e8b\u4ef6\u540d\uff08\u5982 done\uff09\u3002",
  "VMOS_POLL_INTERVAL_S": "\u4efb\u52a1/\u72b6\u6001\u8f6e\u8be2\u95f4\u9694\uff08\u79d2\uff09\u3002",
  "VMOS_READY_TIMEOUT_S": "\u7b49\u5f85\u5b9e\u4f8b\u5c31\u7eea\u8d85\u65f6\uff08\u79d2\uff09\u3002",
  "VMOS_NEW_PHONE_TIMEOUT_S": "\u4e00\u952e\u65b0\u673a\u4efb\u52a1\u8d85\u65f6\uff08\u79d2\uff09\u3002",
  "VMOS_INSTALL_TIMEOUT_S": "\u5e94\u7528\u5b89\u88c5\u4efb\u52a1\u8d85\u65f6\uff08\u79d2\uff09\u3002",
  "VMOS_LOOP_DELAY_S": "\u6bcf\u8f6e\u5faa\u73af\u7ed3\u675f\u540e\u7684\u5ef6\u8fdf\uff08\u79d2\uff09\u3002",
  "VMOS_MAX_CYCLES": "\u6700\u5927\u5faa\u73af\u6b21\u6570\uff0c0 \u8868\u793a\u65e0\u9650\u5faa\u73af\u3002",
  "VMOS_LIST_CLOUD_FILES": "\u542f\u52a8\u65f6\u662f\u5426\u5217\u51fa\u4e91\u6587\u4ef6\u3002",
  "VMOS_CLOUD_FILES_LIMIT": "\u4e91\u6587\u4ef6\u65e5\u5fd7\u8f93\u51fa\u4e0a\u9650\u6761\u6570\u3002",
  "VMOS_SKIP_AUTOO_WAIT": "\u662f\u5426\u8df3\u8fc7 autoo \u56de\u8c03\u7b49\u5f85\u3002",
  "VMOS_LANGUAGE": "\u7cfb\u7edf\u8bed\u8a00\u8bbe\u7f6e\uff08\u5982 en\uff09\u3002",
  "VMOS_LANGUAGE_COUNTRY": "\u7cfb\u7edf\u8bed\u8a00\u56fd\u5bb6/\u5730\u533a\uff08\u5982 US\uff09\u3002",
  "VMOS_DEVICES_FILE": "\u591a\u8bbe\u5907\u914d\u7f6e JSON \u6587\u4ef6\u8def\u5f84\uff08\u53ef\u9009\uff09\u3002",
  "VMOS_ADB_WRITE_RETRIES": "\u5199\u5165 autoo \u914d\u7f6e\u7684\u91cd\u8bd5\u6b21\u6570\u3002",
  "VMOS_ADB_WRITE_RETRY_DELAY_S": "\u5199\u5165\u5931\u8d25\u540e\u7684\u521d\u59cb\u91cd\u8bd5\u5ef6\u8fdf\uff08\u79d2\uff09\u3002",
  "VMOS_ADB_WRITE_RETRY_MAX_DELAY_S": "\u91cd\u8bd5\u5ef6\u8fdf\u7684\u6700\u5927\u503c\uff08\u79d2\uff09\u3002",
};

const ENV_HINT_EMPTY = "\u8bf7\u8f93\u5165\u53c2\u6570\u540d\u4ee5\u663e\u793a\u8bf4\u660e\u3002";
const ENV_HINT_UNKNOWN = "\u672a\u627e\u5230\u8be5\u53c2\u6570\u7684\u8bf4\u660e\uff0c\u8bf7\u786e\u8ba4\u540d\u79f0\u6216\u6dfb\u52a0\u8bf4\u660e\u3002";

function normalizeEnvKey(value) {
  return (value || '').trim().toUpperCase();
}

function envHelpText(key) {
  if (!key) {
    return ENV_HINT_EMPTY;
  }
  return ENV_HELP[key] || ENV_HINT_UNKNOWN;
}

function updateEnvRowHint(row) {
  if (!row) {
    return;
  }
  const keyInput = row.querySelector('input[name="env_key"]');
  const hint = row.querySelector('[data-env-hint]');
  if (!hint) {
    return;
  }
  const key = normalizeEnvKey(keyInput ? keyInput.value : '');
  hint.textContent = envHelpText(key);
}

function bindLogScrollButtons(container) {
  if (!container) return;
  const logView = container.querySelector('.log-view');
  const upBtn = container.querySelector('[data-action="scroll-up"]');
  const downBtn = container.querySelector('[data-action="scroll-down"]');
  if (!logView || (!upBtn && !downBtn)) {
    return;
  }
  const scrollAmount = () => Math.max(80, Math.floor(logView.clientHeight * 0.8));
  if (upBtn) {
    upBtn.addEventListener('click', () => {
      logView.scrollTop = Math.max(0, logView.scrollTop - scrollAmount());
    });
  }
  if (downBtn) {
    downBtn.addEventListener('click', () => {
      logView.scrollTop = Math.min(logView.scrollHeight, logView.scrollTop + scrollAmount());
    });
  }
}

function createEnvRow(key = '', value = '') {
  const template = document.getElementById('envRowTemplate');
  if (!template) {
    return null;
  }
  const node = template.content.firstElementChild.cloneNode(true);
  const keyInput = node.querySelector('input[name="env_key"]');
  const valueInput = node.querySelector('input[name="env_value"]');
  if (keyInput) {
    keyInput.value = key;
  }
  if (valueInput) {
    valueInput.value = value;
  }
  return node;
}

function initEnvEditor(root) {
  const list = root.querySelector('[data-env-list]');
  const addBtn = root.querySelector('[data-action="add-env"]');
  if (!list || !addBtn) {
    return;
  }
  if (!list.querySelector('.env-row')) {
    const row = createEnvRow();
    if (row) {
      list.appendChild(row);
      updateEnvRowHint(row);
    }
  }
  list.querySelectorAll('.env-row').forEach(updateEnvRowHint);
  addBtn.addEventListener('click', () => {
    const row = createEnvRow();
    if (row) {
      list.appendChild(row);
      updateEnvRowHint(row);
    }
  });
  list.addEventListener('click', event => {
    const removeBtn = event.target.closest('[data-action="remove-env"]');
    if (!removeBtn) return;
    const row = removeBtn.closest('.env-row');
    if (row) {
      row.remove();
    }
  });
  list.addEventListener('input', event => {
    if (!event.target.matches('input[name="env_key"]')) {
      return;
    }
    const row = event.target.closest('.env-row');
    updateEnvRowHint(row);
  });
}

function collectEnv(root) {
  const env = {};
  const rows = root.querySelectorAll('.env-row');
  rows.forEach(row => {
    const keyInput = row.querySelector('input[name="env_key"]');
    const valueInput = row.querySelector('input[name="env_value"]');
    if (!keyInput) {
      return;
    }
    const key = (keyInput.value || '').trim();
    if (!key) {
      return;
    }
    env[key] = valueInput ? valueInput.value : '';
  });
  return env;
}

function initDashboard() {
  bindLogScrollButtons(document.querySelector('.dashboard'));
  const cards = Array.from(document.querySelectorAll('.device-card'));
  const logStream = document.getElementById('logStream');
  const logView = document.getElementById('logView');
  const logEmpty = document.getElementById('logEmpty');
  const clearBtn = document.getElementById('clearLogsBtn');
  const modal = document.getElementById('deviceModal');
  const newDeviceBtn = document.getElementById('newDeviceBtn');
  const closeModalBtn = document.getElementById('closeModalBtn');
  const deviceForm = document.getElementById('deviceForm');
  let logTimer = null;
  let selectedId = null;
  let logAfter = 0;

  function setSelected(card) {
    cards.forEach(item => item.classList.remove('selected'));
    if (card) {
      card.classList.add('selected');
      selectedId = card.dataset.deviceId;
    } else {
      selectedId = null;
    }
  }

  async function pollLogs() {
    if (!selectedId || !logStream) {
      return;
    }
    try {
      const autoScroll = logView
        ? logView.scrollTop + logView.clientHeight >= logView.scrollHeight - 20
        : true;
      const payload = await fetchJson(`/api/logs?device_id=${encodeURIComponent(selectedId)}&after=${logAfter}`);
      if (payload.lines && payload.lines.length) {
        logEmpty && (logEmpty.style.display = 'none');
        payload.lines.forEach(item => {
          logStream.textContent += `${item.text}\n`;
        });
        if (autoScroll && logView) {
          logView.scrollTop = logView.scrollHeight;
        }
        logAfter = payload.next || logAfter;
      }
    } catch (err) {
      console.warn(err);
    }
  }

  function startLogPolling() {
    if (logTimer) {
      clearInterval(logTimer);
    }
    logAfter = 0;
    if (logStream) {
      logStream.textContent = '';
    }
    if (logView) {
      logView.scrollTop = 0;
    }
    if (logEmpty) {
      logEmpty.style.display = 'block';
    }
    pollLogs();
    logTimer = setInterval(pollLogs, window.PANEL_POLL_INTERVAL || 1200);
  }

  async function refreshStatuses() {
    try {
      const payload = await fetchJson('/api/devices');
      payload.devices.forEach(device => {
        const card = document.querySelector(`.device-card[data-device-id="${device.id}"]`);
        if (!card) return;
        const badge = card.querySelector('.status-badge');
        if (badge) {
          badge.textContent = device.status;
          badge.classList.remove('running', 'stopped');
          badge.classList.add(device.status);
        }
        const meta = card.querySelector('.card-meta');
        if (meta) {
          meta.innerHTML = `<div>Last start: ${device.last_started_at || ''}</div><div>Last stop: ${device.last_stopped_at || ''}</div>`;
        }
      });
    } catch (err) {
      console.warn(err);
    }
  }

  cards.forEach(card => {
    card.addEventListener('click', event => {
      if (event.target.closest('button') || event.target.closest('a')) {
        return;
      }
      setSelected(card);
      startLogPolling();
    });
    card.querySelectorAll('button[data-action]').forEach(button => {
      button.addEventListener('click', async event => {
        event.stopPropagation();
        const action = button.dataset.action;
        const deviceId = card.dataset.deviceId;
        try {
          if (action === 'delete') {
            const confirmed = window.confirm(`Delete device ${deviceId}?`);
            if (!confirmed) return;
            await fetchJson(`/api/devices/${deviceId}`, { method: 'DELETE' });
            window.location.reload();
            return;
          }
          await fetchJson(`/api/devices/${deviceId}/${action}`, { method: 'POST' });
          refreshStatuses();
        } catch (err) {
          alert(`Action failed: ${err.message}`);
        }
      });
    });
  });

  if (cards.length) {
    setSelected(cards[0]);
    startLogPolling();
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', async () => {
      if (!selectedId) return;
      await fetchJson('/api/logs/clear', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id: selectedId }),
      });
      logAfter = 0;
      logStream.textContent = '';
      if (logView) {
        logView.scrollTop = 0;
      }
    });
  }

  if (newDeviceBtn && modal) {
    newDeviceBtn.addEventListener('click', () => {
      modal.classList.add('open');
    });
  }
  if (closeModalBtn && modal) {
    closeModalBtn.addEventListener('click', () => {
      modal.classList.remove('open');
    });
  }
  if (deviceForm) {
    initEnvEditor(deviceForm);
    deviceForm.addEventListener('submit', async event => {
      event.preventDefault();
      const formData = new FormData(deviceForm);
      const id = (formData.get('id') || '').trim();
      const name = (formData.get('name') || '').trim();
      const env = collectEnv(deviceForm);
      try {
        await fetchJson('/api/devices', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id, name, env }),
        });
        window.location.reload();
      } catch (err) {
        alert(`Create failed: ${err.message}`);
      }
    });
  }

  setInterval(refreshStatuses, 5000);
}

function initDevicePage() {
  bindLogScrollButtons(document.querySelector('.device-detail'));
  const logStream = document.getElementById('logStream');
  const logView = document.querySelector('.device-detail .log-view');
  const deviceId = window.PANEL_DEVICE_ID;
  if (!logStream || !deviceId) {
    return;
  }
  let logAfter = parseInt(logStream.dataset.logIndex || '0', 10) || 0;

  async function pollLogs() {
    try {
      const autoScroll = logView
        ? logView.scrollTop + logView.clientHeight >= logView.scrollHeight - 20
        : true;
      const payload = await fetchJson(`/api/logs?device_id=${encodeURIComponent(deviceId)}&after=${logAfter}`);
      if (payload.lines && payload.lines.length) {
        payload.lines.forEach(item => {
          logStream.textContent += `${item.text}\n`;
        });
        if (autoScroll && logView) {
          logView.scrollTop = logView.scrollHeight;
        }
        logAfter = payload.next || logAfter;
      }
    } catch (err) {
      console.warn(err);
    }
  }

  setInterval(pollLogs, window.PANEL_POLL_INTERVAL || 1200);
  pollLogs();

  document.querySelectorAll('button[data-action]').forEach(button => {
    button.addEventListener('click', async () => {
      const action = button.dataset.action;
      if (action === 'scroll-up' || action === 'scroll-down') {
        return;
      }
      try {
        if (action === 'delete') {
          const confirmed = window.confirm(`Delete device ${deviceId}?`);
          if (!confirmed) return;
          await fetchJson(`/api/devices/${deviceId}`, { method: 'DELETE' });
          window.location.href = '/';
          return;
        }
        if (action === 'sync-env') {
          const confirmed = window.confirm('Sync defaults into this device env?');
          if (!confirmed) return;
          await fetchJson(`/api/devices/${deviceId}/sync_env`, { method: 'POST' });
          window.location.reload();
          return;
        }
        await fetchJson(`/api/devices/${deviceId}/${action}`, { method: 'POST' });
      } catch (err) {
        alert(`Action failed: ${err.message}`);
      }
    });
  });

  const envForm = document.getElementById('envForm');
  if (envForm) {
    initEnvEditor(envForm);
    envForm.addEventListener('submit', async event => {
      event.preventDefault();
      const env = collectEnv(envForm);
      try {
        await fetchJson(`/api/devices/${deviceId}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ env }),
        });
        alert('Saved');
      } catch (err) {
        alert(`Save failed: ${err.message}`);
      }
    });
  }

  const clearBtn = document.getElementById('clearLogsBtn');
  if (clearBtn) {
    clearBtn.addEventListener('click', async () => {
      await fetchJson('/api/logs/clear', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id: deviceId }),
      });
      logStream.textContent = '';
      logAfter = 0;
      if (logView) {
        logView.scrollTop = 0;
      }
    });
  }
}

function initSettingsPage() {
  const importBtn = document.getElementById('importDefaultsBtn');
  if (!importBtn) {
    return;
  }
  const defaultsField = document.querySelector('textarea[name="defaults_json"]');
  importBtn.addEventListener('click', async () => {
    if (!defaultsField) return;
    const confirmed = window.confirm('Import from vmos.env and overwrite Defaults JSON?');
    if (!confirmed) return;
    try {
      const payload = await fetchJson('/api/defaults/import');
      if (payload.ok === false) {
        throw new Error(payload.error || 'Import failed');
      }
      defaultsField.value = JSON.stringify(payload.defaults || {}, null, 2);
    } catch (err) {
      alert(`Import failed: ${err.message}`);
    }
  });
}

document.addEventListener('DOMContentLoaded', () => {
  if (document.querySelector('.dashboard')) {
    initDashboard();
  }
  if (document.querySelector('.device-detail')) {
    initDevicePage();
  }
  if (document.querySelector('.settings')) {
    initSettingsPage();
  }
});
