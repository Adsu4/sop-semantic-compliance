// BrainVita • Semantic SOP Compliance Engine

let sessionId = null;
let ws = null;
let sopSteps = [
  "Phase 1: Initial Upsetting (Geometric Transformation: Cylinder to Disk) - Scene Composition: The environment is an industrial factory setting with dirt/ash floors. In the foreground is a large, dark-grey hydraulic forging press consisting of a lower flat anvil and a vertically moving upper hammer. Object State: The primary object is a metallic billet in an incandescent state (glowing bright orange/yellow, indicating extreme heat). Its initial geometry is a solid cylinder. Action Sequence: Human operators, using long metal tongs suspended by overhead chains, maneuver the glowing cylinder onto the lower anvil. The upper hammer translates downward repeatedly, applying immense compressive force to the top of the cylinder. Resulting State: The metal undergoes plastic deformation. Its vertical height significantly decreases while its radial diameter expands, transforming the geometry from a tall cylinder into a shorter, wider, solid disk.",
  "Phase 2: Piercing (Geometric Transformation: Solid Disk to Hollow Ring) - Scene Composition: The flattened, glowing disk remains positioned centrally on the anvil. Action Sequence: The operators use tongs to position a separate object—a dark, unheated metal conical punch—directly onto the top center of the glowing disk. The upper hammer descends, striking the punch and driving it completely through the vertical axis of the hot metal. Visual Artifacts: Concurrently, an operator sprays a liquid onto the impact zone. This results in the rapid generation of localized sparks and plumes of white steam due to rapid vaporization. Resulting State: The central mass of the disk is displaced, creating a through-hole. The geometry is now a thick-walled, hollow ring (torus-like or \"donut\" shape).",
  "Phase 3: Mid-Air Transportation (Spatial Translation) - Action Sequence: An operator inserts a long metal pole with a hooked end through the newly formed central hole of the glowing ring. Movement: The heavy ring is hoisted vertically off the anvil, suspended entirely mid-air by the chained pole. The operator physically traverses the factory floor, manually guiding the suspended, incandescent ring to a separate workstation in the background.",
  "Phase 4: Ring Rolling (Geometric Transformation: Expansion and Thinning) - Scene Composition: The new workstation is a large ring rolling machine featuring rotating mechanical components, specifically an inner mandrel and outer circular pressure rollers. Action Sequence: The glowing ring is disengaged from the transport pole and mounted onto the rolling machine, slotting the inner mandrel through its center. The machine activates, and the circular rollers begin to rotate rapidly, continuously squeezing the glowing metal. Visual Artifacts: A continuous stream of coolant liquid is sprayed onto the active rolling area. The interaction between the liquid and the extreme heat of the metal generates massive, billowing clouds of dense white steam that partially obscure the machine and the workpiece. Resulting State: Continuous rotational compression causes the hot metal ring to stretch outward. Its overall outer diameter increases significantly, while its wall thickness decreases. The object maintains its glowing orange state throughout.",
  "Phase 5: Discharge THE RED HOT IRON RING LIKE STRUCTURE forward, rolling INTO A TRACK TOWARDS an open, outdoor dirt yard in the background."
];
let completedData = {}; // maps step_index -> { image_b64, summary }

document.addEventListener('DOMContentLoaded', () => {
  renderDynamicSopList();
  setupWizard();
  setupDashboardControls();
  checkStatus();
});

function renderDynamicSopList() {
  const container = document.getElementById('sopDynamicList');
  if (!container) return;
  container.innerHTML = '';
  
  sopSteps.forEach((step, idx) => {
    const row = document.createElement('div');
    row.className = 'sop-input-row';
    
    row.innerHTML = `
      <div class="sop-input-number">${idx + 1}.</div>
      <input type="text" class="sop-input-field" value="${step.replace(/"/g, '&quot;')}" placeholder="Enter step description...">
      <button class="sop-btn-remove" title="Remove Step">✖</button>
    `;
    
    const input = row.querySelector('.sop-input-field');
    input.addEventListener('input', (e) => {
      sopSteps[idx] = e.target.value;
    });
    
    const btnRemove = row.querySelector('.sop-btn-remove');
    btnRemove.addEventListener('click', () => {
      sopSteps.splice(idx, 1);
      renderDynamicSopList();
    });
    
    container.appendChild(row);
  });
}

async function checkStatus() {
  try {
    const r = await fetch('/api/status');
    const d = await r.json();
    const lbl = document.getElementById('statusText');
    if (d.ollama_online) {
      lbl.innerText = `Semantic Engine Ready (${d.model})`;
    } else {
      lbl.innerText = `Ollama Offline`;
      lbl.style.color = 'var(--red-text)';
    }
  } catch (e) {
    console.warn('Status check failed', e);
  }
}

function setupWizard() {
  const btnUpload = document.getElementById('btnUploadVideo');
  const fileInput = document.getElementById('fileVideo');
  const btnWebcam = document.getElementById('btnLiveCCTV');
  const btnProceed = document.getElementById('btnProceed');
  const sourceText = document.getElementById('sourceSelectedText');

  btnUpload.addEventListener('click', () => fileInput.click());

  fileInput.addEventListener('change', async (e) => {
    if (e.target.files.length === 0) return;
    const file = e.target.files[0];
    sourceText.innerText = `Uploading ${file.name}...`;
    
    const formData = new FormData();
    formData.append('video', file);
    
    try {
      const r = await fetch('/api/upload-video', { method: 'POST', body: formData });
      const d = await r.json();
      sessionId = d.session_id;
      sourceText.innerText = `✓ Selected Video: ${file.name}`;
      btnProceed.disabled = false;
      document.getElementById('feedTitle').innerText = file.name;
    } catch (err) {
      sourceText.innerText = 'Upload failed.';
    }
  });

  btnWebcam.addEventListener('click', async () => {
    sourceText.innerText = `Connecting to WebCam...`;
    try {
      const r = await fetch('/api/use-webcam', { method: 'POST' });
      const d = await r.json();
      sessionId = d.session_id;
      sourceText.innerText = `✓ Selected Live CCTV (WebCam)`;
      btnProceed.disabled = false;
      document.getElementById('feedTitle').innerText = 'Live CCTV Feed';
    } catch (err) {
      sourceText.innerText = 'Failed to connect to webcam.';
    }
  });

  document.getElementById('btnAddSopStep').addEventListener('click', () => {
    sopSteps.push('');
    renderDynamicSopList();
    setTimeout(() => {
      const inputs = document.querySelectorAll('.sop-input-field');
      if (inputs.length > 0) inputs[inputs.length - 1].focus();
    }, 50);
  });

  btnProceed.addEventListener('click', async () => {
    if (!sessionId) return;
    
    // Filter out empty steps
    sopSteps = sopSteps.map(s => s.trim()).filter(s => s.length > 0);
    const sopText = sopSteps.join('\n');
    
    const formData = new FormData();
    formData.append('session_id', sessionId);
    formData.append('steps', sopText);
    
    const r = await fetch('/api/set-sop', { method: 'POST', body: formData });
    const d = await r.json();
    
    buildChecklistUI();
    
    document.getElementById('viewSetup').classList.remove('active');
    document.getElementById('viewDashboard').classList.add('active');
  });
}

function buildChecklistUI() {
  const container = document.getElementById('checklistContainer');
  container.innerHTML = '';
  
  sopSteps.forEach((step, idx) => {
    // Step row
    const item = document.createElement('div');
    item.className = 'sop-step-item';
    item.id = `step-item-${idx}`;
    
    if (idx === 0) item.classList.add('active');

    item.innerHTML = `
      <div class="step-expand-arrow" id="step-arrow-${idx}">▶</div>
      <div class="step-number">${String(idx + 1).padStart(2, '0')}</div>
      <div class="step-title">${step}</div>
      <div class="step-status" id="step-icon-${idx}">WAIT</div>
    `;
    
    // Click handler — works on ALL steps
    item.addEventListener('click', () => {
      const preview = document.getElementById(`step-preview-${idx}`);
      if (!preview) return;
      const isVisible = preview.classList.contains('visible');
      
      // Close all other previews
      document.querySelectorAll('.step-image-preview.visible').forEach(p => p.classList.remove('visible'));
      document.querySelectorAll('.sop-step-item.expanded').forEach(i => i.classList.remove('expanded'));
      
      if (!isVisible) {
        // Update preview content based on whether we have data
        const previewContent = document.getElementById(`step-preview-content-${idx}`);
        if (completedData[idx]) {
          // Show the captured frame
          previewContent.innerHTML = `
            <img src="data:image/jpeg;base64,${completedData[idx].image_b64}" alt="Captured frame"
                 style="width:100%; border: 2px inset; border-color: var(--xp-btn-shadow) var(--xp-btn-highlight) var(--xp-btn-highlight) var(--xp-btn-shadow);">
            <div class="step-image-caption">✔ ${completedData[idx].summary || 'Task verified successfully.'}</div>
          `;
        } else {
          // Show XP-style error dialog
          previewContent.innerHTML = `
            <div class="xp-error-box">
              <div class="xp-error-icon">✕</div>
              <div class="xp-error-body">
                <div class="xp-error-title">Frame Not Found</div>
                <div class="xp-error-msg">The system was unable to capture a verification frame for this task. This step has not been detected yet.</div>
              </div>
            </div>
          `;
        }
        preview.classList.add('visible');
        item.classList.add('expanded');
      }
    });
    
    container.appendChild(item);
    
    // Preview container (hidden by default)
    const preview = document.createElement('div');
    preview.className = 'step-image-preview';
    preview.id = `step-preview-${idx}`;
    preview.innerHTML = `<div id="step-preview-content-${idx}"></div>`;
    container.appendChild(preview);
  });
  
  updateProgressBadge();
}

function updateProgressBadge() {
  const doneCount = Object.keys(completedData).length;
  document.getElementById('progressText').innerText = `${doneCount} / ${sopSteps.length} Verified`;
}

function setupDashboardControls() {
  document.getElementById('btnStartEngine').addEventListener('click', () => {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      connectWebSocket(() => {
        ws.send(JSON.stringify({ action: 'start', session_id: sessionId, interval: 1.5 }));
      });
    } else {
      ws.send(JSON.stringify({ action: 'start', session_id: sessionId, interval: 1.5 }));
    }
    document.getElementById('btnStartEngine').disabled = true;
    document.getElementById('btnPauseEngine').disabled = false;
  });

  document.getElementById('btnPauseEngine').addEventListener('click', () => {
    if (ws) ws.send(JSON.stringify({ action: 'pause' }));
    document.getElementById('btnStartEngine').disabled = false;
    document.getElementById('btnPauseEngine').disabled = true;
  });

  document.getElementById('btnGenerateReport').addEventListener('click', generateReport);
  document.getElementById('btnCloseReport').addEventListener('click', () => {
    document.getElementById('reportModal').classList.remove('active');
  });
}

function connectWebSocket(onOpenCallback) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  ws = new WebSocket(`${protocol}//${window.location.host}/ws/scan`);

  ws.onopen = () => {
    console.log('WebSocket Connected');
    if (onOpenCallback) onOpenCallback();
  };
  
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    handleSocketMessage(msg);
  };
  
  ws.onclose = () => {
    console.log('WebSocket Closed');
  };
}

function handleSocketMessage(msg) {
  if (msg.type === 'FRAME_UPDATE') {
    const imgEl = document.getElementById('mainVideoFrame');
    if (msg.image_b64) {
      imgEl.src = `data:image/jpeg;base64,${msg.image_b64}`;
      imgEl.style.display = 'block';
    }
    
    const latencyEl = document.getElementById('latencyDisplay');
    if (latencyEl) latencyEl.innerText = `Latency: ${msg.elapsed_ms} ms`;
    
    const inference = msg.inference || 'Analyzing factory frame...';
    const currentSop = msg.current_sop || 'N/A';
    const comparison = msg.comparison || 'Evaluating...';
    const decision = msg.decision || 'Waiting...';
    const isMatch = Boolean(msg.is_match);
    
    const badgeClass = isMatch ? 'badge-match' : 'badge-nomatch';
    const badgeLabel = isMatch ? '✔ MATCH DETECTED' : '⏸ NO MATCH';
    
    addLogFeedItem({
      html: `
        <div class="semantic-log-card">
          <div class="semantic-log-section">
            <span class="semantic-log-label">1. Factory Frame Inference:</span>
            <span class="semantic-log-val-inference">${inference}</span>
          </div>
          <div class="semantic-log-section">
            <span class="semantic-log-label">2. Target SOP Step:</span>
            <span class="semantic-log-val-sop">${currentSop}</span>
          </div>
          <div class="semantic-log-section">
            <span class="semantic-log-label">3. Semantic Comparison:</span>
            <span class="semantic-log-val-comp">${comparison}</span>
          </div>
          <div class="semantic-log-result">
            <span class="${badgeClass}">${badgeLabel}</span>
            <span class="semantic-log-decision">${decision}</span>
          </div>
        </div>
      `,
      isJson: true
    });
    
  } else if (msg.type === 'STEP_VERIFIED') {
    const idx = msg.step_index;
    completedData[idx] = {
      image_b64: msg.image_b64,
      summary: msg.summary
    };
    
    const currItem = document.getElementById(`step-item-${idx}`);
    if (currItem) {
      currItem.classList.remove('active');
      currItem.classList.add('done');
      document.getElementById(`step-icon-${idx}`).innerText = '✔ OK';
    }
    
    // Populate the image preview for this step
    const previewImg = document.getElementById(`step-preview-img-${idx}`);
    const previewCaption = document.getElementById(`step-preview-caption-${idx}`);
    if (previewImg && msg.image_b64) {
      previewImg.src = `data:image/jpeg;base64,${msg.image_b64}`;
    }
    if (previewCaption) {
      previewCaption.innerText = msg.summary || 'Verified';
    }
    
    // Set next step to active
    const nextItem = document.getElementById(`step-item-${idx + 1}`);
    if (nextItem) nextItem.classList.add('active');
    
    updateProgressBadge();
    
    addLogFeedItem({
      summary: `✔ Step ${idx+1} Verified: ${msg.step_name}`,
      success: true
    });
    
  } else if (msg.type === 'STEPS_SKIPPED') {
    const skippedIndices = msg.skipped_indices;
    skippedIndices.forEach(idx => {
      const item = document.getElementById(`step-item-${idx}`);
      if (item) {
        item.classList.remove('active');
        item.classList.add('skipped');
        document.getElementById(`step-icon-${idx}`).innerText = '[ SKIP ]';
      }
    });
    
    addLogFeedItem({
      summary: `[WARNING] Skipped Steps: ${skippedIndices.map(i=>i+1).join(', ')}`,
      success: false
    });
  } else if (msg.type === 'LOG_MESSAGE') {
    addLogFeedItem({ summary: `[SYSTEM] ${msg.text}` });
    
  } else if (msg.type === 'SCAN_COMPLETE') {
    document.getElementById('btnStartEngine').disabled = false;
    document.getElementById('btnPauseEngine').disabled = true;
    addLogFeedItem({ summary: `[SYSTEM] Sequence Verification Complete.` });
  } else if (msg.type === 'ERROR') {
    addLogFeedItem({ summary: `[ERROR] ${msg.text}` });
  }
}

function addLogFeedItem(logData) {
  const container = document.getElementById('logFeed');
  const line = document.createElement('div');
  line.className = 'log-line';
  
  if (logData.success === true) line.classList.add('success');
  else if (logData.success === false) line.classList.add('warning');
  else if (logData.isJson) line.classList.add('json');
  
  const now = new Date();
  const timeStr = now.toTimeString().split(' ')[0] + '.' + String(now.getMilliseconds()).padStart(3, '0');
  
  if (logData.html) {
    line.innerHTML = `<div style="color: #64748b; font-size: 10px; margin-bottom: 2px;">[${timeStr}]</div>${logData.html}`;
  } else {
    line.innerText = `[${timeStr}] ${logData.summary}`;
  }
  
  container.appendChild(line);
  container.scrollTop = container.scrollHeight;
}

function generateReport() {
  const grid = document.getElementById('reportGrid');
  grid.innerHTML = '';
  
  sopSteps.forEach((step, idx) => {
    const data = completedData[idx];
    
    const card = document.createElement('div');
    card.className = 'report-card';
    
    if (data) {
      card.innerHTML = `
        <img src="data:image/jpeg;base64,${data.image_b64}" alt="Step ${idx+1}">
        <div class="report-card-body">
          <div class="report-card-title">${idx + 1}. ${step}</div>
          <div class="report-card-summary">✓ ${data.summary}</div>
        </div>
      `;
    } else {
      card.innerHTML = `
        <div style="width:100%; aspect-ratio:16/9; background:#e2e8f0; display:grid; place-items:center; color:#94a3b8; font-size:24px;">⚠</div>
        <div class="report-card-body">
          <div class="report-card-title">${idx + 1}. ${step}</div>
          <div class="report-card-summary" style="color:var(--red-text);">✗ Not Verified</div>
        </div>
      `;
    }
    
    grid.appendChild(card);
  });
  
  document.getElementById('reportModal').classList.add('active');
}
