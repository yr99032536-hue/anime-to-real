import "./styles.css";

const state = {
  apiBase: "http://127.0.0.1:8008",
  analysisMode: "adaptive",
  sourceFile: null,
  videoUrl: null,
  duration: 0,
  frames: [],
  selectedFrameId: null,
  providers: [
    { name: "Replicate SDXL", type: "image", endpoint: "https://api.replicate.com" },
    { name: "Runway", type: "video", endpoint: "https://api.runwayml.com" },
    { name: "Kling", type: "video", endpoint: "https://api.klingai.com" },
  ],
  characters: [],
  queue: [],
  timelineZoom: 1,
  timelineStart: 0,
  timelineDrag: null,
};

document.querySelector("#app").innerHTML = `
  <div class="app-shell">
    <aside class="rail">
      <div class="brand">
        <div class="brand-mark">A2R</div>
        <div>
          <strong>Any2Real Studio</strong>
          <span>Animation to live action</span>
        </div>
      </div>

      <section class="panel source-panel">
        <div class="panel-title">
          <span>소스</span>
          <small id="videoMeta">대기 중</small>
        </div>
        <label class="dropzone" for="videoInput">
          <input id="videoInput" type="file" accept="video/*" />
          <span class="drop-icon">+</span>
          <strong>애니메이션 영상</strong>
          <small>30분 내외 MP4, MOV, WEBM</small>
        </label>
        <div class="setting-grid">
          <label>
            감지 민감도
            <input id="thresholdInput" type="range" min="8" max="48" value="22" />
          </label>
          <div class="mode-control" aria-label="장면 추출 방식">
            <button class="mode-btn" type="button" data-mode="fps24">24fps 기준</button>
            <button class="mode-btn active" type="button" data-mode="adaptive">적응형 자동</button>
          </div>
        </div>
        <button id="extractBtn" class="primary extract-button" disabled style="--progress:0%">
          <span class="extract-progress-fill"></span>
          <span id="extractLabel">장면 프레임 추출</span>
          <span id="extractPercent"></span>
        </button>
      </section>

      <section class="panel">
        <div class="panel-title">
          <span>AI API</span>
          <small id="providerCount">3개</small>
        </div>
        <form id="providerForm" class="stack">
          <input id="providerName" placeholder="API 이름 예: Runway" />
          <select id="providerType">
            <option value="image">이미지 생성</option>
            <option value="video">동영상 생성</option>
            <option value="both">이미지 + 동영상</option>
          </select>
          <input id="providerEndpoint" placeholder="Endpoint URL" />
          <input id="providerKey" type="password" placeholder="API Key" />
          <button class="secondary" type="submit">등록</button>
        </form>
        <div id="providers" class="provider-list"></div>
      </section>
    </aside>

    <main class="workspace">
      <header class="topbar">
        <nav class="tabs" aria-label="작업 단계">
          <button class="active">컷 분석</button>
          <button>캐릭터</button>
          <button>실사화</button>
          <button>렌더</button>
        </nav>
        <div class="actions">
          <button id="renderBtn" class="secondary">변환 큐 생성</button>
          <button class="primary">프로젝트 저장</button>
        </div>
      </header>

      <section class="viewer-grid">
        <div class="program-monitor">
          <div class="monitor-label">Program</div>
          <video id="video" controls playsinline></video>
          <canvas id="hiddenCanvas" aria-hidden="true"></canvas>
          <div id="emptyMonitor" class="empty-monitor">
            <strong>영상을 넣으면 여기서 컷을 분석합니다</strong>
            <span>브라우저에서 프레임을 샘플링해 장면 전환 후보를 먼저 잡습니다.</span>
          </div>
        </div>

        <aside class="inspector">
          <div class="panel-title">
            <span>선택 프레임</span>
            <small id="selectedTime">--:--</small>
          </div>
          <div id="selectedPreview" class="selected-preview">
            <span>프레임 없음</span>
          </div>
          <label>
            실사화 프롬프트
            <textarea id="promptBox">cinematic live-action remake, realistic skin texture, consistent character identity, natural lighting, high detail</textarea>
          </label>
          <label>
            스타일 강도
            <input type="range" min="20" max="90" value="58" />
          </label>
        </aside>
      </section>

      <section class="timeline-panel">
        <div class="panel-title">
          <span>타임라인</span>
          <div class="timeline-title-tools">
            <small id="sceneCount">0 scenes</small>
            <div class="timeline-tools">
              <button id="zoomOutBtn" type="button" aria-label="타임라인 축소">−</button>
              <button id="zoomResetBtn" type="button" aria-label="타임라인 배율 초기화">100%</button>
              <button id="zoomInBtn" type="button" aria-label="타임라인 확대">+</button>
            </div>
          </div>
        </div>
        <div id="timeline" class="timeline">
          <div id="playhead" class="playhead"></div>
        </div>
      </section>

      <section class="media-bin">
        <div class="panel-title">
          <span>추출 프레임</span>
          <small>scene cuts</small>
        </div>
        <div id="frames" class="frame-strip"></div>
      </section>

      <section class="bottom-dock">
        <div class="character-bin">
          <div class="panel-title">
            <span>등장 인물 실사화</span>
            <small>identity refs</small>
          </div>
          <label class="character-drop" for="characterInput">
            <input id="characterInput" type="file" accept="image/*" multiple />
            <span>+</span>
            <strong>캐릭터 참조 추가</strong>
          </label>
          <div id="characters" class="characters"></div>
        </div>

        <div class="render-queue">
          <div class="panel-title">
            <span>변환 큐</span>
            <small id="queueState">idle</small>
          </div>
          <div id="queue" class="queue"></div>
        </div>
      </section>
    </main>
  </div>
`;

const $ = (selector) => document.querySelector(selector);

const videoInput = $("#videoInput");
const characterInput = $("#characterInput");
const video = $("#video");
const canvas = $("#hiddenCanvas");
const ctx = canvas.getContext("2d", { willReadFrequently: true });
const framesEl = $("#frames");
const timelineEl = $("#timeline");
const playheadEl = $("#playhead");
const extractBtn = $("#extractBtn");
const extractLabel = $("#extractLabel");
const extractPercent = $("#extractPercent");
const zoomResetBtn = $("#zoomResetBtn");

function formatTime(seconds) {
  if (!Number.isFinite(seconds)) return "--:--";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function apiUrl(path) {
  return new URL(path, state.apiBase).toString();
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function setExtractionProgress(percent, label) {
  const rounded = Math.round(clamp(percent, 0, 100));
  extractBtn.style.setProperty("--progress", `${rounded}%`);
  extractLabel.textContent = label;
  extractPercent.textContent = rounded > 0 && rounded < 100 ? `${rounded}%` : "";
}

function resetExtractionProgress() {
  extractBtn.style.setProperty("--progress", "0%");
  extractLabel.textContent = "장면 프레임 추출";
  extractPercent.textContent = "";
}

function renderProviders() {
  $("#providerCount").textContent = `${state.providers.length}개`;
  $("#providers").innerHTML = state.providers
    .map(
      (provider) => `
        <div class="provider">
          <div>
            <b>${provider.name}</b>
            <small>${provider.endpoint}</small>
          </div>
          <span class="chip">${provider.type}</span>
        </div>
      `,
    )
    .join("");
}

function renderEmptyBins() {
  if (!state.frames.length) {
    framesEl.innerHTML = `<div class="empty">장면 전환 후보 프레임이 여기에 쌓입니다.</div>`;
    timelineEl.querySelectorAll(".clip").forEach((clip) => clip.remove());
  }
  if (!state.characters.length) {
    $("#characters").innerHTML = `<div class="empty">인물별 실사화 기준 이미지를 추가하세요.</div>`;
  }
  if (!state.queue.length) {
    $("#queue").innerHTML = `<div class="empty">추출 프레임과 캐릭터 참조를 묶어 변환 큐를 만듭니다.</div>`;
  }
}

function selectFrame(id) {
  state.selectedFrameId = id;
  const frame = state.frames.find((item) => item.id === id);
  if (!frame) return;

  $("#selectedPreview").innerHTML = `<img src="${frame.imageUrl || frame.dataUrl}" alt="${frame.label}" />`;
  $("#selectedTime").textContent = formatTime(frame.time);
  video.currentTime = frame.time;

  document.querySelectorAll(".frame-card").forEach((card) => {
    card.classList.toggle("active", card.dataset.id === id);
  });
  document.querySelectorAll(".clip").forEach((clip) => {
    clip.classList.toggle("active", clip.dataset.id === id);
  });
}

function renderFrames() {
  $("#sceneCount").textContent = `${state.frames.length} scenes`;
  if (!state.frames.length) {
    renderEmptyBins();
    return;
  }

  framesEl.innerHTML = state.frames
    .map(
      (frame, index) => `
        <button class="frame-card ${frame.id === state.selectedFrameId ? "active" : ""}" data-id="${frame.id}">
          <img src="${frame.imageUrl || frame.dataUrl}" alt="${frame.label}" />
          <span><b>S${String(index + 1).padStart(2, "0")}</b>${formatTime(frame.time)}</span>
        </button>
      `,
    )
    .join("");

  framesEl.querySelectorAll(".frame-card").forEach((card) => {
    card.addEventListener("click", () => selectFrame(card.dataset.id));
  });

  timelineEl.querySelectorAll(".clip").forEach((clip) => clip.remove());
  state.frames.forEach((frame, index) => {
    const next = state.frames[index + 1];
    const start = state.duration ? (frame.time / state.duration) * 100 : 0;
    const end = next ? (next.time / state.duration) * 100 : 100;
    const clip = document.createElement("button");
    clip.className = `clip ${frame.id === state.selectedFrameId ? "active" : ""}`;
    clip.dataset.id = frame.id;
    clip.dataset.start = String(start);
    clip.dataset.end = String(end);
    clip.title = `${frame.label} ${formatTime(frame.time)}`;
    clip.addEventListener("click", () => selectFrame(frame.id));
    timelineEl.appendChild(clip);
  });
  updateTimelineView();
}

function renderCharacters() {
  if (!state.characters.length) {
    renderEmptyBins();
    return;
  }
  $("#characters").innerHTML = state.characters
    .map(
      (character, index) => `
        <div class="character-card">
          <img src="${character.url}" alt="${character.name}" />
          <div>
            <b>${character.name}</b>
            <small>Identity ref ${index + 1}</small>
          </div>
          <span class="chip">locked</span>
        </div>
      `,
    )
    .join("");
}

function renderQueue() {
  $("#queueState").textContent = state.queue.length ? "ready" : "idle";
  if (!state.queue.length) {
    renderEmptyBins();
    return;
  }
  $("#queue").innerHTML = state.queue
    .map(
      (item) => `
        <div class="queue-item">
          <div>
            <b>${item.name}</b>
            <small>${item.provider} · ${item.refs} refs · ${item.frames} frames</small>
          </div>
          <div class="progress"><span style="width:${item.progress}%"></span></div>
        </div>
      `,
    )
    .join("");
}

function getFrameSignature(imageData) {
  const data = imageData.data;
  const buckets = new Array(12).fill(0);
  const step = 24;
  for (let i = 0; i < data.length; i += 4 * step) {
    const value = (data[i] + data[i + 1] + data[i + 2]) / 3;
    buckets[Math.min(11, Math.floor(value / 22))] += 1;
  }
  const total = buckets.reduce((sum, value) => sum + value, 0) || 1;
  return buckets.map((value) => value / total);
}

function signatureDistance(a, b) {
  if (!a || !b) return 1;
  return a.reduce((sum, value, index) => sum + Math.abs(value - b[index]), 0);
}

function seekTo(time) {
  return new Promise((resolve) => {
    const onSeeked = () => {
      video.removeEventListener("seeked", onSeeked);
      resolve();
    };
    video.addEventListener("seeked", onSeeked);
    video.currentTime = Math.min(Math.max(time, 0), state.duration || 0);
  });
}

async function captureFrame(time, index) {
  await seekTo(time);
  canvas.width = Math.min(video.videoWidth || 1280, 960);
  canvas.height = Math.round(canvas.width / ((video.videoWidth || 16) / (video.videoHeight || 9)));
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
  return {
    id: `frame-${Date.now()}-${index}`,
    label: `Scene ${index + 1}`,
    time,
    dataUrl: canvas.toDataURL("image/jpeg", 0.82),
    signature: getFrameSignature(imageData),
  };
}

async function extractSceneFrames() {
  if (!state.sourceFile) return;
  extractBtn.disabled = true;
  setExtractionProgress(1, "업로드 준비 중...");
  $("#videoMeta").textContent = "백엔드 업로드 중...";

  const formData = new FormData();
  formData.append("video", state.sourceFile);
  formData.append("sensitivity", $("#thresholdInput").value);
  formData.append("analysis_mode", state.analysisMode);

  try {
    const job = await createExtractionJob(formData);
    const completedJob = await pollExtractionJob(job.jobId);
    applyExtractionResult(completedJob.result);
  } catch (error) {
    console.error(error);
    $("#videoMeta").textContent = error.message;
  } finally {
    extractBtn.disabled = false;
    setExtractionProgress(100, "완료");
    window.setTimeout(resetExtractionProgress, 900);
  }
}

function createExtractionJob(formData) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `${state.apiBase}/api/scenes/extract`);
    request.upload.onprogress = (event) => {
      if (!event.lengthComputable) return;
      const uploadProgress = (event.loaded / event.total) * 10;
      setExtractionProgress(uploadProgress, "영상 업로드 중...");
    };
    request.onload = () => {
      try {
        const payload = JSON.parse(request.responseText);
        if (request.status < 200 || request.status >= 300) {
          reject(new Error(payload.detail || "장면 추출 작업 생성에 실패했습니다."));
          return;
        }
        setExtractionProgress(payload.progress || 10, payload.message || "분석 시작");
        resolve(payload);
      } catch (error) {
        reject(error);
      }
    };
    request.onerror = () => reject(new Error("백엔드 서버에 연결하지 못했습니다."));
    request.send(formData);
  });
}

async function pollExtractionJob(jobId) {
  for (;;) {
    await sleep(450);
    const response = await fetch(`${state.apiBase}/api/scenes/jobs/${jobId}`);
    const job = await response.json();
    if (!response.ok) {
      throw new Error(job.detail || "장면 추출 진행률을 확인하지 못했습니다.");
    }
    setExtractionProgress(job.progress || 0, job.message || "분석 중...");
    if (job.status === "completed") return job;
    if (job.status === "failed") {
      throw new Error(job.message || job.error || "장면 추출에 실패했습니다.");
    }
  }
}

function applyExtractionResult(payload) {
  if (!payload) throw new Error("장면 추출 결과가 비어 있습니다.");
  state.duration = payload.duration || state.duration;
  state.timelineZoom = 1;
  state.timelineStart = 0;
  state.frames = payload.scenes.map((scene) => ({
    id: scene.id,
    label: scene.label,
    time: scene.time,
    imageUrl: apiUrl(scene.imageUrl),
    score: scene.score,
  }));
  state.selectedFrameId = state.frames[0]?.id ?? null;
  $("#videoMeta").textContent =
    `${formatTime(payload.duration)} · ${payload.analysisMode} · ${payload.sampleInterval}s · ${state.frames.length} scenes`;
  renderFrames();
  if (state.selectedFrameId) selectFrame(state.selectedFrameId);
}

videoInput.addEventListener("change", () => {
  const file = videoInput.files?.[0];
  if (!file) return;
  if (state.videoUrl) URL.revokeObjectURL(state.videoUrl);
  state.sourceFile = file;
  state.videoUrl = URL.createObjectURL(file);
  video.src = state.videoUrl;
  $("#emptyMonitor").style.display = "none";
  $("#videoMeta").textContent = file.name;
  $("#extractBtn").disabled = false;
  state.frames = [];
  state.selectedFrameId = null;
  renderFrames();
});

video.addEventListener("loadedmetadata", () => {
  state.duration = video.duration;
  $("#videoMeta").textContent = `${formatTime(state.duration)} · ${video.videoWidth}x${video.videoHeight}`;
});

video.addEventListener("timeupdate", () => {
  updateTimelineView();
});

$("#extractBtn").addEventListener("click", extractSceneFrames);

document.querySelectorAll(".mode-btn").forEach((button) => {
  button.addEventListener("click", () => {
    state.analysisMode = button.dataset.mode;
    document.querySelectorAll(".mode-btn").forEach((item) => {
      item.classList.toggle("active", item === button);
    });
  });
});

$("#providerForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const name = $("#providerName").value.trim();
  const endpoint = $("#providerEndpoint").value.trim();
  if (!name || !endpoint) return;
  state.providers.push({
    name,
    type: $("#providerType").value,
    endpoint,
  });
  event.currentTarget.reset();
  renderProviders();
});

characterInput.addEventListener("change", () => {
  const files = Array.from(characterInput.files || []);
  files.forEach((file) => {
    state.characters.push({
      name: file.name.replace(/\.[^.]+$/, ""),
      url: URL.createObjectURL(file),
    });
  });
  renderCharacters();
});

timelineEl.addEventListener("click", (event) => {
  if (event.target.classList.contains("clip") || state.timelineDrag?.moved) return;
  const rect = timelineEl.getBoundingClientRect();
  const ratio = timelinePointToRatio(event.clientX, rect);
  video.currentTime = Math.max(0, Math.min(state.duration * ratio, state.duration || 0));
});

timelineEl.addEventListener("wheel", (event) => {
  event.preventDefault();
  const rect = timelineEl.getBoundingClientRect();
  if (event.shiftKey) {
    panTimeline((event.deltaY / rect.width) * (100 / state.timelineZoom));
    return;
  }
  const pointer = clamp((event.clientX - rect.left) / rect.width, 0, 1);
  zoomTimeline(event.deltaY < 0 ? 1.18 : 1 / 1.18, pointer);
});

timelineEl.addEventListener("pointerdown", (event) => {
  timelineEl.setPointerCapture(event.pointerId);
  state.timelineDrag = {
    x: event.clientX,
    start: state.timelineStart,
    moved: false,
  };
});

timelineEl.addEventListener("pointermove", (event) => {
  if (!state.timelineDrag) return;
  const rect = timelineEl.getBoundingClientRect();
  const delta = ((state.timelineDrag.x - event.clientX) / rect.width) * (100 / state.timelineZoom);
  if (Math.abs(event.clientX - state.timelineDrag.x) > 3) {
    state.timelineDrag.moved = true;
  }
  setTimelineStart(state.timelineDrag.start + delta);
});

timelineEl.addEventListener("pointerup", () => {
  window.setTimeout(() => {
    state.timelineDrag = null;
  }, 0);
});

timelineEl.addEventListener("pointercancel", () => {
  state.timelineDrag = null;
});

$("#zoomInBtn").addEventListener("click", () => zoomTimeline(1.25, 0.5));
$("#zoomOutBtn").addEventListener("click", () => zoomTimeline(1 / 1.25, 0.5));
zoomResetBtn.addEventListener("click", () => {
  state.timelineZoom = 1;
  state.timelineStart = 0;
  updateTimelineView();
});

document.addEventListener("keydown", (event) => {
  const target = event.target;
  if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) {
    return;
  }
  if (event.key === "=" || event.key === "+") {
    event.preventDefault();
    zoomTimeline(1.25, 0.5);
  } else if (event.key === "-") {
    event.preventDefault();
    zoomTimeline(1 / 1.25, 0.5);
  } else if (event.key === "0") {
    event.preventDefault();
    state.timelineZoom = 1;
    state.timelineStart = 0;
    updateTimelineView();
  } else if (event.key === "ArrowLeft") {
    event.preventDefault();
    panTimeline(-4 / state.timelineZoom);
  } else if (event.key === "ArrowRight") {
    event.preventDefault();
    panTimeline(4 / state.timelineZoom);
  }
});

function timelinePointToRatio(clientX, rect = timelineEl.getBoundingClientRect()) {
  const pointer = clamp((clientX - rect.left) / rect.width, 0, 1);
  return clamp((state.timelineStart + pointer * (100 / state.timelineZoom)) / 100, 0, 1);
}

function zoomTimeline(multiplier, anchor) {
  const oldZoom = state.timelineZoom;
  const oldVisible = 100 / oldZoom;
  const anchorBase = state.timelineStart + oldVisible * anchor;
  const nextZoom = clamp(oldZoom * multiplier, 1, 12);
  const nextVisible = 100 / nextZoom;
  state.timelineZoom = nextZoom;
  setTimelineStart(anchorBase - nextVisible * anchor);
}

function panTimeline(delta) {
  setTimelineStart(state.timelineStart + delta);
}

function setTimelineStart(value) {
  const maxStart = Math.max(0, 100 - 100 / state.timelineZoom);
  state.timelineStart = clamp(value, 0, maxStart);
  updateTimelineView();
}

function updateTimelineView() {
  const visiblePercent = 100 / state.timelineZoom;
  const maxStart = Math.max(0, 100 - visiblePercent);
  state.timelineStart = clamp(state.timelineStart, 0, maxStart);
  document.querySelectorAll(".clip").forEach((clip) => {
    const start = Number(clip.dataset.start || 0);
    const end = Number(clip.dataset.end || 0);
    clip.style.left = `${(start - state.timelineStart) * state.timelineZoom}%`;
    clip.style.width = `${Math.max((end - start) * state.timelineZoom, 1.2)}%`;
  });
  const playheadBase = state.duration ? (video.currentTime / state.duration) * 100 : state.timelineStart;
  playheadEl.style.left = `${(playheadBase - state.timelineStart) * state.timelineZoom}%`;
  zoomResetBtn.textContent = `${Math.round(state.timelineZoom * 100)}%`;
}

$("#renderBtn").addEventListener("click", () => {
  if (!state.frames.length) return;
  const selectedProvider = state.providers.find((provider) => provider.type !== "image") || state.providers[0];
  state.queue = [
    {
      name: "Image-to-real keyframes",
      provider: state.providers[0]?.name || "Image API",
      refs: state.characters.length,
      frames: state.frames.length,
      progress: 34,
    },
    {
      name: "Video continuation pass",
      provider: selectedProvider?.name || "Video API",
      refs: state.characters.length,
      frames: Math.max(1, state.frames.length - 1),
      progress: 12,
    },
    {
      name: "Timeline conform",
      provider: "FFmpeg",
      refs: 0,
      frames: state.frames.length,
      progress: 5,
    },
  ];
  renderQueue();
});

renderProviders();
renderEmptyBins();
