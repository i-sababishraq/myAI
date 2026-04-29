const state = {
  cards: [],
  sessions: [],
  shopping: [],
  notes: [],
  sourceToggles: {
    email: true,
    notes: true,
    reminders: true,
    shopping: true,
  },
  currentImage: null,
  cameraStream: null,
  micStream: null,
  recognition: null,
  isListening: false,
};

const els = {
  cardDeck: document.querySelector("#cardDeck"),
  inputForm: document.querySelector("#inputForm"),
  choreText: document.querySelector("#choreText"),
  micBtn: document.querySelector("#micBtn"),
  cameraBtn: document.querySelector("#cameraBtn"),
  uploadBtn: document.querySelector("#uploadBtn"),
  fileInput: document.querySelector("#fileInput"),
  imagePreviewWrap: document.querySelector("#imagePreviewWrap"),
  imagePreview: document.querySelector("#imagePreview"),
  removeImageBtn: document.querySelector("#removeImageBtn"),
  cameraDialog: document.querySelector("#cameraDialog"),
  cameraVideo: document.querySelector("#cameraVideo"),
  cameraCanvas: document.querySelector("#cameraCanvas"),
  closeCameraBtn: document.querySelector("#closeCameraBtn"),
  captureBtn: document.querySelector("#captureBtn"),
  retakeBtn: document.querySelector("#retakeBtn"),
  micState: document.querySelector("#micState"),
  cameraState: document.querySelector("#cameraState"),
  modelState: document.querySelector("#modelState"),
  cardCount: document.querySelector("#cardCount"),
  doneCount: document.querySelector("#doneCount"),
  timelineCount: document.querySelector("#timelineCount"),
  timelineList: document.querySelector("#timelineList"),
  shoppingCount: document.querySelector("#shoppingCount"),
  shoppingList: document.querySelector("#shoppingList"),
  sessionCount: document.querySelector("#sessionCount"),
  sessionList: document.querySelector("#sessionList"),
  clearSessionsBtn: document.querySelector("#clearSessionsBtn"),
  clarificationBox: document.querySelector("#clarificationBox"),
  emptyDeckTemplate: document.querySelector("#emptyDeckTemplate"),
};

const uid = (prefix) => `${prefix}_${Math.random().toString(36).slice(2, 9)}_${Date.now().toString(36)}`;

const nowIso = () => new Date().toISOString();

const apiBase = () => localStorage.getItem("assistantApiBase") || "";

function init() {
  bindEvents();
  seedDemoCards();
  render();
}

function bindEvents() {
  els.inputForm.addEventListener("submit", handleSubmit);
  els.choreText.addEventListener("input", resizeComposer);
  els.micBtn.addEventListener("click", toggleVoiceSession);
  els.cameraBtn.addEventListener("click", openCamera);
  els.uploadBtn.addEventListener("click", () => els.fileInput.click());
  els.fileInput.addEventListener("change", handleFileUpload);
  els.removeImageBtn.addEventListener("click", clearSelectedImage);
  els.closeCameraBtn.addEventListener("click", closeCamera);
  els.captureBtn.addEventListener("click", captureCameraFrame);
  els.retakeBtn.addEventListener("click", retakeCamera);
  els.clearSessionsBtn.addEventListener("click", () => {
    state.sessions = [];
    clearSelectedImage();
    render();
  });

  document.querySelectorAll("[data-source]").forEach((input) => {
    input.addEventListener("change", (event) => {
      state.sourceToggles[event.target.dataset.source] = event.target.checked;
    });
  });
}

function seedDemoCards() {
  state.cards.push({
    id: uid("card"),
    title: "Reset the kitchen counter",
    reason: "High-visibility chore before the next meal block.",
    actionType: "chore",
    steps: ["Clear dishes and mail", "Wipe the main prep area", "Move stray items to their rooms"],
    priority: "medium",
    dueAt: addMinutes(45),
    sourceRefs: [{ type: "text", label: "Demo routine" }],
    confidence: 0.86,
    status: "new",
  });
}

async function handleSubmit(event) {
  event.preventDefault();
  const text = els.choreText.value.trim();
  if (!text && !state.currentImage) {
    pulseClarification("Add a chore, voice note, or photo first.");
    return;
  }

  const type = state.currentImage && text ? "mixed" : state.currentImage ? "image" : "text";
  const input = {
    id: uid("input"),
    type,
    text: text || undefined,
    imageRefs: state.currentImage ? [state.currentImage.name] : undefined,
    imagePreview: state.currentImage ? state.currentImage.dataUrl : undefined,
    createdAt: nowIso(),
    source: "web",
  };

  await processInput(input);
  els.choreText.value = "";
  resizeComposer();
  clearSelectedImage();
}

async function processInput(input) {
  state.sessions.unshift(input);
  setModelState("Thinking", "hot");

  const result = await createCards(input);
  if (result.clarification) {
    pulseClarification(result.clarification);
  } else {
    clearClarification();
  }

  const newCards = result.cards.map((card) => ({
    ...card,
    id: uid("card"),
    status: "new",
  }));

  state.cards.unshift(...newCards);
  setModelState(apiBase() ? "Gemma endpoint" : "Local agent", "good");
  render();
}

async function createCards(input) {
  const base = apiBase();
  if (base) {
    try {
      const response = await fetch(`${base}/api/process`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(sanitizeInputForApi(input)),
      });
      if (response.ok) {
        return await response.json();
      }
    } catch (error) {
      console.warn("Model API unavailable, using local fallback.", error);
    }
  }
  return localAgent(input);
}

function sanitizeInputForApi(input) {
  return {
    id: input.id,
    type: input.type,
    text: input.text,
    transcript: input.transcript,
    imageRefs: input.imageRefs,
    imageDataUrls: input.imagePreview ? [input.imagePreview] : undefined,
    createdAt: input.createdAt,
    source: input.source,
    sourceToggles: state.sourceToggles,
  };
}

function localAgent(input) {
  const rawText = [input.text, input.transcript].filter(Boolean).join(" ").trim();
  const lower = rawText.toLowerCase();
  const hasImage = input.type === "image" || input.type === "mixed";
  const cards = [];
  const sourceType = hasImage ? "image" : input.type === "audio" ? "audio" : "text";
  const sourceLabel = hasImage ? "From photo" : input.type === "audio" ? "From voice" : "From text";

  if (!rawText && hasImage) {
    return {
      clarification: "Photo captured. Add one short phrase if you want higher-confidence cards for this scene.",
      cards: [{
        title: "Review captured chore area",
        reason: "The photo gives visual context, but the local showcase agent cannot inspect pixels without the Gemma endpoint.",
        actionType: "chore",
        steps: ["Name the visible chore", "Pick the first action", "Set a reminder if it is time-sensitive"],
        priority: "low",
        dueAt: addMinutes(30),
        sourceRefs: [{ type: sourceType, label: sourceLabel }],
        confidence: 0.58,
      }],
    };
  }

  const segments = splitTasks(rawText);
  const taskTexts = segments.length ? segments : [rawText || "Review this chore"];

  taskTexts.forEach((taskText) => {
    const normalized = taskText.trim();
    if (!normalized) return;
    const card = buildCard(normalized, lower, sourceType, sourceLabel, hasImage);
    cards.push(card);
  });

  if (hasImage && rawText) {
    cards[0].reason = `${cards[0].reason} Photo context is included for visual confirmation.`;
    cards[0].confidence = Math.max(cards[0].confidence, 0.82);
  }

  return { cards };
}

function splitTasks(text) {
  return text
    .replace(/\bthen\b/gi, " and ")
    .split(/\s+(?:and|also|plus)\s+|[,;]/i)
    .map((part) => part.trim())
    .filter((part) => part.length > 2)
    .slice(0, 4);
}

function buildCard(taskText, lowerAll, sourceType, sourceLabel, hasImage) {
  const lower = taskText.toLowerCase();
  const shoppingTerms = ["buy", "pick up", "grocery", "groceries", "detergent", "milk", "eggs", "restock"];
  const emailTerms = ["email", "reply", "inbox", "message"];
  const reminderTerms = ["remind", "before", "after", "tomorrow", "tonight", "later", "deadline"];
  const priority = lowerAll.includes("urgent") || lowerAll.includes("guest") || lowerAll.includes("deadline")
    ? "high"
    : reminderTerms.some((term) => lower.includes(term))
      ? "medium"
      : "low";
  const actionType = shoppingTerms.some((term) => lower.includes(term))
    ? "shopping"
    : emailTerms.some((term) => lower.includes(term))
      ? "email_followup"
      : reminderTerms.some((term) => lower.includes(term))
        ? "reminder"
        : "chore";

  const title = titleForTask(taskText, actionType);
  return {
    title,
    reason: reasonForTask(taskText, actionType, hasImage),
    actionType,
    steps: stepsForTask(taskText, actionType),
    priority,
    dueAt: dueTimeForTask(lowerAll, priority),
    sourceRefs: [{ type: sourceType, label: sourceLabel }],
    confidence: hasImage ? 0.78 : 0.88,
  };
}

function titleForTask(taskText, actionType) {
  const cleaned = taskText
    .replace(/^i need to\s+/i, "")
    .replace(/^please\s+/i, "")
    .replace(/^remind me to\s+/i, "")
    .trim();
  const prefix = actionType === "shopping"
    ? "Add shopping item"
    : actionType === "email_followup"
      ? "Follow up"
      : actionType === "reminder"
        ? "Schedule reminder"
        : "Finish chore";
  return `${prefix}: ${sentenceCase(cleaned)}`;
}

function sentenceCase(value) {
  if (!value) return "New task";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function reasonForTask(taskText, actionType, hasImage) {
  const base = {
    shopping: "This looks like an item or errand that should be captured before it is forgotten.",
    email_followup: "This connects to communication follow-up and should stay visible until handled.",
    reminder: "The phrasing includes timing cues, so it belongs on the reminder timeline.",
    chore: "This is a concrete household action that can be broken into a short checklist.",
  }[actionType];
  return hasImage ? `${base}` : base;
}

function stepsForTask(taskText, actionType) {
  if (actionType === "shopping") {
    return ["Confirm the exact item", "Add it to the shopping list", "Mark done after purchase"];
  }
  if (actionType === "email_followup") {
    return ["Open the related message", "Draft a short response", "Mark this card done after sending"];
  }
  if (actionType === "reminder") {
    return ["Confirm the timing", "Set the reminder", "Complete or snooze from the deck"];
  }
  return ["Clear the visible area", "Do the smallest complete pass", "Return tools or items to their place"];
}

function dueTimeForTask(text, priority) {
  if (text.includes("tomorrow")) return addMinutes(24 * 60);
  if (text.includes("tonight")) return addMinutes(6 * 60);
  if (text.includes("after lunch")) return nextHour(13);
  if (text.includes("before guests") || priority === "high") return addMinutes(45);
  return priority === "medium" ? addMinutes(120) : undefined;
}

function addMinutes(minutes) {
  const date = new Date();
  date.setMinutes(date.getMinutes() + minutes);
  return date.toISOString();
}

function nextHour(hour) {
  const date = new Date();
  date.setHours(hour, 0, 0, 0);
  if (date.getTime() < Date.now()) date.setDate(date.getDate() + 1);
  return date.toISOString();
}

async function toggleVoiceSession() {
  if (state.isListening) {
    stopVoiceSession();
    return;
  }
  await startVoiceSession();
}

async function startVoiceSession() {
  try {
    state.micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (error) {
    pulseClarification("Microphone permission was blocked. Type the chore instead.");
    return;
  }

  state.isListening = true;
  els.micBtn.classList.add("active");
  setMicState("Mic active", "hot");

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition) {
    let transcript = "";
    state.recognition = new SpeechRecognition();
    state.recognition.continuous = false;
    state.recognition.interimResults = true;
    state.recognition.lang = "en-US";
    state.recognition.onresult = (event) => {
      transcript = Array.from(event.results)
        .map((result) => result[0].transcript)
        .join(" ");
      els.choreText.value = transcript;
      resizeComposer();
    };
    state.recognition.onend = () => {
      if (state.isListening) {
        submitVoiceTranscript(transcript);
      }
    };
    state.recognition.start();
  } else {
    pulseClarification("Speech recognition is not available in this browser. Stop the mic and type the transcript.");
  }
}

function stopVoiceSession() {
  const transcript = els.choreText.value.trim();
  if (state.recognition) {
    const recognition = state.recognition;
    recognition.onend = null;
    recognition.stop();
    state.recognition = null;
  }
  cleanupMic();
  if (transcript) {
    submitVoiceTranscript(transcript);
  } else {
    pulseClarification("Voice session ended with no transcript.");
  }
}

async function submitVoiceTranscript(transcript) {
  cleanupMic();
  if (!transcript.trim()) {
    pulseClarification("Voice session ended with no transcript.");
    return;
  }
  els.choreText.value = "";
  resizeComposer();
  await processInput({
    id: uid("input"),
    type: "audio",
    transcript: transcript.trim(),
    createdAt: nowIso(),
    source: "web",
  });
}

function cleanupMic() {
  state.isListening = false;
  state.recognition = null;
  if (state.micStream) {
    state.micStream.getTracks().forEach((track) => track.stop());
  }
  state.micStream = null;
  els.micBtn.classList.remove("active");
  setMicState("Mic idle");
}

async function openCamera() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    pulseClarification("Camera capture is unavailable. Use photo upload instead.");
    return;
  }
  try {
    state.cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    els.cameraVideo.srcObject = state.cameraStream;
    els.cameraCanvas.classList.add("hidden");
    els.cameraVideo.classList.remove("hidden");
    setCameraState("Camera active", "hot");
    els.cameraDialog.showModal();
  } catch (error) {
    pulseClarification("Camera permission was blocked. Use photo upload instead.");
  }
}

function captureCameraFrame() {
  const video = els.cameraVideo;
  const canvas = els.cameraCanvas;
  const width = video.videoWidth || 1280;
  const height = video.videoHeight || 960;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(video, 0, 0, width, height);
  const dataUrl = canvas.toDataURL("image/jpeg", 0.82);
  setSelectedImage({ name: `camera-${Date.now()}.jpg`, dataUrl });
  closeCamera();
}

function retakeCamera() {
  clearSelectedImage();
  if (!state.cameraStream) {
    openCamera();
  }
}

function closeCamera() {
  if (state.cameraStream) {
    state.cameraStream.getTracks().forEach((track) => track.stop());
  }
  state.cameraStream = null;
  els.cameraVideo.srcObject = null;
  setCameraState("Camera idle");
  if (els.cameraDialog.open) els.cameraDialog.close();
}

function handleFileUpload(event) {
  const file = event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    setSelectedImage({ name: file.name, dataUrl: reader.result });
  };
  reader.readAsDataURL(file);
  event.target.value = "";
}

function setSelectedImage(image) {
  state.currentImage = image;
  els.imagePreview.src = image.dataUrl;
  els.imagePreviewWrap.classList.remove("hidden");
}

function clearSelectedImage() {
  state.currentImage = null;
  els.imagePreview.removeAttribute("src");
  els.imagePreviewWrap.classList.add("hidden");
}

function render() {
  renderCards();
  renderTimeline();
  renderShopping();
  renderSessions();
  renderCounts();
}

function renderCards() {
  els.cardDeck.innerHTML = "";
  const visibleCards = state.cards.filter((card) => card.status !== "dismissed");
  if (!visibleCards.length) {
    els.cardDeck.appendChild(els.emptyDeckTemplate.content.cloneNode(true));
    return;
  }

  visibleCards.forEach((card) => {
    const article = document.createElement("article");
    article.className = `flash-card priority-${card.priority}`;
    article.innerHTML = `
      <div class="card-meta">
        <span class="chip source-${card.sourceRefs[0]?.type || "text"}">${card.sourceRefs[0]?.label || "Source"}</span>
        <span class="chip">${card.actionType.replace("_", " ")}</span>
        <span class="chip">${Math.round(card.confidence * 100)}% confidence</span>
        ${card.dueAt ? `<span class="chip warning">${formatTime(card.dueAt)}</span>` : ""}
      </div>
      <div>
        <h3 class="card-title">${escapeHtml(card.title)}</h3>
        <p class="card-reason">${escapeHtml(card.reason)}</p>
      </div>
      <ol class="steps">${card.steps.map((step) => `<li>${escapeHtml(step)}</li>`).join("")}</ol>
      <div class="card-actions">
        <button class="mini-button" data-action="approve" data-id="${card.id}" type="button">Approve</button>
        <button class="mini-button" data-action="snooze" data-id="${card.id}" type="button">Snooze</button>
        <button class="mini-button" data-action="done" data-id="${card.id}" type="button">Done</button>
        <button class="mini-button danger" data-action="dismiss" data-id="${card.id}" type="button">Dismiss</button>
      </div>
    `;
    article.querySelectorAll("[data-action]").forEach((button) => {
      button.addEventListener("click", handleCardAction);
    });
    els.cardDeck.appendChild(article);
  });
}

function handleCardAction(event) {
  const card = state.cards.find((item) => item.id === event.currentTarget.dataset.id);
  if (!card) return;
  const action = event.currentTarget.dataset.action;
  if (action === "approve") {
    card.status = "approved";
    if (card.actionType === "shopping" && !state.shopping.some((item) => item.cardId === card.id)) {
      state.shopping.unshift({ cardId: card.id, label: cleanItemLabel(card.title), done: false });
    }
    if (card.actionType === "note_review") {
      state.notes.unshift({ cardId: card.id, text: card.title });
    }
  }
  if (action === "snooze") {
    card.status = "snoozed";
    card.dueAt = addMinutes(20);
  }
  if (action === "done") {
    card.status = "done";
  }
  if (action === "dismiss") {
    card.status = "dismissed";
  }
  render();
}

function renderTimeline() {
  const dueCards = state.cards
    .filter((card) => card.status !== "dismissed" && card.dueAt)
    .sort((a, b) => new Date(a.dueAt) - new Date(b.dueAt));
  els.timelineList.innerHTML = dueCards.length
    ? dueCards.map((card) => `
      <div class="stack-item">
        <strong>${escapeHtml(formatTime(card.dueAt))}</strong>
        <p>${escapeHtml(card.title)}</p>
      </div>
    `).join("")
    : `<div class="stack-item"><p>No timed cards yet.</p></div>`;
  els.timelineCount.textContent = String(dueCards.length);
}

function renderShopping() {
  els.shoppingList.innerHTML = state.shopping.length
    ? state.shopping.map((item) => `
      <div class="stack-item">
        <strong>${escapeHtml(item.label)}</strong>
        <p>Added from approved card</p>
      </div>
    `).join("")
    : `<div class="stack-item"><p>No shopping items yet.</p></div>`;
  els.shoppingCount.textContent = String(state.shopping.length);
}

function renderSessions() {
  els.sessionList.innerHTML = state.sessions.length
    ? state.sessions.map((session) => `
      <div class="stack-item">
        ${session.imagePreview ? `<img src="${session.imagePreview}" alt="Session photo preview">` : ""}
        <div class="session-meta">
          <span class="chip source-${session.type === "mixed" ? "image" : session.type}">${session.type}</span>
          <span class="muted">${formatTime(session.createdAt)}</span>
        </div>
        <p>${escapeHtml(session.text || session.transcript || session.imageRefs?.[0] || "Captured input")}</p>
        <button class="mini-button danger" data-session="${session.id}" type="button">Delete input</button>
      </div>
    `).join("")
    : `<div class="stack-item"><p>No captured inputs yet.</p></div>`;
  els.sessionList.querySelectorAll("[data-session]").forEach((button) => {
    button.addEventListener("click", (event) => {
      state.sessions = state.sessions.filter((session) => session.id !== event.currentTarget.dataset.session);
      render();
    });
  });
  els.sessionCount.textContent = String(state.sessions.length);
}

function renderCounts() {
  const active = state.cards.filter((card) => card.status !== "dismissed");
  const done = state.cards.filter((card) => card.status === "done");
  els.cardCount.textContent = `${active.length} ${active.length === 1 ? "card" : "cards"}`;
  els.doneCount.textContent = `${done.length} done`;
}

function setMicState(label, tone) {
  els.micState.textContent = label;
  els.micState.classList.toggle("state-hot", tone === "hot");
}

function setCameraState(label, tone) {
  els.cameraState.textContent = label;
  els.cameraState.classList.toggle("state-hot", tone === "hot");
}

function setModelState(label, tone) {
  els.modelState.textContent = label;
  els.modelState.classList.toggle("state-hot", tone === "hot");
  els.modelState.classList.toggle("state-good", tone === "good");
}

function pulseClarification(message) {
  els.clarificationBox.textContent = message;
  els.clarificationBox.classList.remove("hidden");
}

function clearClarification() {
  els.clarificationBox.textContent = "";
  els.clarificationBox.classList.add("hidden");
}

function resizeComposer() {
  els.choreText.style.height = "auto";
  els.choreText.style.height = `${Math.min(els.choreText.scrollHeight, 148)}px`;
}

function formatTime(value) {
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

function cleanItemLabel(title) {
  return title.replace(/^Add shopping item:\s*/i, "");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

window.addEventListener("beforeunload", () => {
  cleanupMic();
  closeCamera();
});

init();
