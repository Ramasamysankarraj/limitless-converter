const DEFAULT_SERVER = "http://127.0.0.1:8000";

const TOOLS = [
  { id: "pdf-to-docx", phase: "Phase 1 — Everyday Essentials", name: "PDF → Word (.docx)", desc: "Edit a PDF assignment or question paper.", accept: ".pdf", multi: false, requires: null },
  { id: "office-to-pdf", phase: "Phase 1 — Everyday Essentials", name: "Office → PDF", desc: "Convert .docx, .pptx, or .xlsx to PDF.", accept: ".docx,.doc,.pptx,.ppt,.xlsx,.xls,.odt,.odp,.ods", multi: false, requires: "libreoffice" },
  { id: "images-to-pdf", phase: "Phase 1 — Everyday Essentials", name: "Images → PDF", desc: "Combine JPG, PNG, or HEIC photos into one PDF.", accept: ".jpg,.jpeg,.png,.heic,.heif,.webp", multi: true, requires: null },
  { id: "merge-pdf", phase: "Phase 1 — Everyday Essentials", name: "Merge PDFs", desc: "Combine multiple PDFs in order.", accept: ".pdf", multi: true, requires: null },
  { id: "split-pdf", phase: "Phase 1 — Everyday Essentials", name: "Split / Extract Pages", desc: "Extract specific pages from a PDF.", accept: ".pdf", multi: false, requires: null },
  { id: "compress-pdf", phase: "Phase 1 — Everyday Essentials", name: "Compress PDF", desc: "Shrink PDF file size for portal uploads.", accept: ".pdf", multi: false, requires: null },

  { id: "pdf-to-pptx", phase: "Phase 2 — Slides, Tables & OCR", name: "PDF → PowerPoint", desc: "Turn each PDF page into a slide.", accept: ".pdf", multi: false, requires: "poppler" },
  { id: "pdf-to-excel", phase: "Phase 2 — Slides, Tables & OCR", name: "PDF → Excel (.xlsx)", desc: "Extract bordered tables into spreadsheets.", accept: ".pdf", multi: false, requires: null },
  { id: "pdf-to-images", phase: "Phase 2 — Slides, Tables & OCR", name: "PDF → Images (ZIP)", desc: "Export PDF pages as PNG or JPG images.", accept: ".pdf", multi: false, requires: "poppler" },
  { id: "ocr", phase: "Phase 2 — Slides, Tables & OCR", name: "OCR Scan", desc: "Make scanned PDFs or images searchable.", accept: ".pdf,.jpg,.jpeg,.png", multi: false, requires: "tesseract" },
  { id: "rotate-pdf", phase: "Phase 2 — Slides, Tables & OCR", name: "Rotate PDF", desc: "Rotate all or selected PDF pages.", accept: ".pdf", multi: false, requires: null },

  { id: "protect-pdf", phase: "Phase 3 — Security, iPhone & Media", name: "Protect PDF", desc: "Encrypt a PDF with a password.", accept: ".pdf", multi: false, requires: null },
  { id: "unlock-pdf", phase: "Phase 3 — Security, iPhone & Media", name: "Unlock PDF", desc: "Remove password using known password.", accept: ".pdf", multi: false, requires: null },
  { id: "heic-to-jpg", phase: "Phase 3 — Security, iPhone & Media", name: "HEIC → JPG", desc: "Convert iPhone .heic photos to .jpg.", accept: ".heic,.heif", multi: false, requires: null },
  { id: "mp4-to-mp3", phase: "Phase 3 — Security, iPhone & Media", name: "MP4 → MP3", desc: "Extract audio from recorded lectures.", accept: ".mp4,.mov,.mkv,.webm,.avi", multi: false, media: true, requires: "ffmpeg" },
];

let serverUrl = DEFAULT_SERVER;
let capabilities = {};
let activeTool = TOOLS[0];
let selectedFiles = [];
let lastDownloadUrl = null;

const el = {
  connPill: document.getElementById("conn-pill"),
  settingsBtn: document.getElementById("settings-btn"),
  settingsBox: document.getElementById("settings-box"),
  serverUrlInput: document.getElementById("server-url"),
  saveUrlBtn: document.getElementById("save-url-btn"),
  toolSelect: document.getElementById("tool-select"),
  toolDesc: document.getElementById("tool-desc"),
  toolReqWarn: document.getElementById("tool-req-warn"),
  dropZone: document.getElementById("drop-zone"),
  fileInput: document.getElementById("file-input"),
  acceptHint: document.getElementById("accept-hint"),
  fileList: document.getElementById("file-list"),
  optionsPanel: document.getElementById("options-panel"),
  convertBtn: document.getElementById("convert-btn"),
  clearBtn: document.getElementById("clear-btn"),
  progressBox: document.getElementById("progress-box"),
  resultBox: document.getElementById("result-box"),
  resultStats: document.getElementById("result-stats"),
  resultNote: document.getElementById("result-note"),
  downloadLink: document.getElementById("download-link"),
  errorBox: document.getElementById("error-box"),
};

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function populateToolSelect() {
  el.toolSelect.innerHTML = "";
  const groups = {};
  TOOLS.forEach((tool) => {
    if (!groups[tool.phase]) {
      const og = document.createElement("optgroup");
      og.label = tool.phase;
      groups[tool.phase] = og;
      el.toolSelect.appendChild(og);
    }
    const opt = document.createElement("option");
    opt.value = tool.id;
    opt.textContent = tool.name;
    groups[tool.phase].appendChild(opt);
  });
}

function selectTool(toolId) {
  activeTool = TOOLS.find((t) => t.id === toolId) || TOOLS[0];
  selectedFiles = [];
  clearResult();
  el.toolDesc.textContent = activeTool.desc;
  el.fileInput.accept = activeTool.accept;
  el.fileInput.multiple = activeTool.multi;
  const maxMb = activeTool.media ? 100 : 25;
  el.acceptHint.textContent = `${activeTool.accept} (max ${maxMb} MB${activeTool.multi ? ", multiple" : ""})`;

  const req = activeTool.requires;
  if (req && capabilities[req] === false) {
    el.toolReqWarn.textContent = `Requires ${req} on the backend server (or Docker).`;
    el.toolReqWarn.hidden = false;
  } else {
    el.toolReqWarn.hidden = true;
  }

  renderOptions();
  renderFileList();
}

function renderOptions() {
  const id = activeTool.id;
  el.optionsPanel.innerHTML = "";
  let html = "";

  if (id === "split-pdf") {
    html = `<div class="option-row"><label for="opt-pages">Pages (e.g. 1-3, 5)</label><input id="opt-pages" type="text" value="1" /></div>`;
  } else if (id === "compress-pdf") {
    html = `<div class="option-row"><label for="opt-level">Compression</label><select id="opt-level"><option value="light">Light</option><option value="balanced" selected>Balanced</option><option value="strong">Strong</option></select></div>`;
  } else if (id === "images-to-pdf") {
    html = `<div class="option-row"><label for="opt-page-size">Page size</label><select id="opt-page-size"><option value="fit" selected>Fit to image</option><option value="a4">A4</option></select></div>`;
  } else if (id === "rotate-pdf") {
    html = `<div class="option-row"><label for="opt-angle">Angle</label><select id="opt-angle"><option value="90" selected>90°</option><option value="180">180°</option><option value="270">270°</option></select></div>
            <div class="option-row"><label for="opt-pages">Pages (blank = all)</label><input id="opt-pages" type="text" placeholder="All pages" /></div>`;
  } else if (id === "protect-pdf" || id === "unlock-pdf") {
    html = `<div class="option-row"><label for="opt-password">Password</label><input id="opt-password" type="password" placeholder="Enter password" /></div>`;
  } else if (id === "pdf-to-images") {
    html = `<div class="option-row"><label for="opt-img-format">Format</label><select id="opt-img-format"><option value="png" selected>PNG</option><option value="jpg">JPG</option></select></div>
            <div class="option-row"><label for="opt-dpi">DPI</label><select id="opt-dpi"><option value="100">100</option><option value="150" selected>150</option><option value="250">250</option></select></div>`;
  } else if (id === "ocr") {
    html = `<div class="option-row"><label for="opt-language">Language</label><select id="opt-language"><option value="eng" selected>English</option><option value="tam">Tamil</option><option value="hin">Hindi</option><option value="eng+tam">English + Tamil</option><option value="eng+hin">English + Hindi</option></select></div>`;
  }

  if (html) {
    el.optionsPanel.innerHTML = html;
    el.optionsPanel.hidden = false;
  } else {
    el.optionsPanel.hidden = true;
  }
}

function addFiles(fileList) {
  const incoming = Array.from(fileList);
  if (!incoming.length) return;
  selectedFiles = activeTool.multi ? selectedFiles.concat(incoming) : [incoming[0]];
  clearResult();
  renderFileList();
}

function renderFileList() {
  el.fileList.innerHTML = "";
  if (!selectedFiles.length) {
    el.fileList.hidden = true;
    el.convertBtn.disabled = true;
    el.clearBtn.hidden = true;
    return;
  }

  el.fileList.hidden = false;
  el.convertBtn.disabled = false;
  el.clearBtn.hidden = false;

  selectedFiles.forEach((file, idx) => {
    const li = document.createElement("li");
    li.className = "file-item";

    const meta = document.createElement("span");
    meta.className = "file-meta";
    meta.textContent = `${file.name} (${formatBytes(file.size)})`;

    const controls = document.createElement("div");
    controls.className = "file-controls";

    if (activeTool.multi && selectedFiles.length > 1) {
      const up = document.createElement("button");
      up.type = "button";
      up.className = "icon-btn";
      up.textContent = "↑";
      up.disabled = idx === 0;
      up.addEventListener("click", () => {
        [selectedFiles[idx - 1], selectedFiles[idx]] = [selectedFiles[idx], selectedFiles[idx - 1]];
        renderFileList();
      });

      const down = document.createElement("button");
      down.type = "button";
      down.className = "icon-btn";
      down.textContent = "↓";
      down.disabled = idx === selectedFiles.length - 1;
      down.addEventListener("click", () => {
        [selectedFiles[idx + 1], selectedFiles[idx]] = [selectedFiles[idx], selectedFiles[idx + 1]];
        renderFileList();
      });
      controls.append(up, down);
    }

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "icon-btn";
    remove.textContent = "×";
    remove.addEventListener("click", () => {
      selectedFiles.splice(idx, 1);
      renderFileList();
    });
    controls.appendChild(remove);

    li.append(meta, controls);
    el.fileList.appendChild(li);
  });
}

function clearResult() {
  if (lastDownloadUrl) {
    URL.revokeObjectURL(lastDownloadUrl);
    lastDownloadUrl = null;
  }
  el.resultBox.hidden = true;
  el.errorBox.hidden = true;
  el.resultNote.hidden = true;
}

async function checkServer() {
  try {
    const resp = await fetch(`${serverUrl}/api/capabilities`);
    if (!resp.ok) throw new Error();
    const data = await resp.json();
    capabilities = data.tools || {};
    el.connPill.textContent = "Connected";
    el.connPill.className = "pill online";
  } catch {
    capabilities = {};
    el.connPill.textContent = "Server offline";
    el.connPill.className = "pill offline";
  }
  selectTool(activeTool.id);
}

async function runConversion() {
  if (!selectedFiles.length) return;
  clearResult();
  el.progressBox.hidden = false;
  el.convertBtn.disabled = true;

  const formData = new FormData();
  selectedFiles.forEach((f) => formData.append("files", f));
  const val = (id) => document.getElementById(id)?.value;
  if (val("opt-pages") !== undefined) formData.append("pages", val("opt-pages"));
  if (val("opt-level") !== undefined) formData.append("level", val("opt-level"));
  if (val("opt-page-size") !== undefined) formData.append("page_size", val("opt-page-size"));
  if (val("opt-angle") !== undefined) formData.append("angle", val("opt-angle"));
  if (val("opt-password") !== undefined) formData.append("password", val("opt-password"));
  if (val("opt-img-format") !== undefined) formData.append("img_format", val("opt-img-format"));
  if (val("opt-dpi") !== undefined) formData.append("dpi", val("opt-dpi"));
  if (val("opt-language") !== undefined) formData.append("language", val("opt-language"));

  try {
    const resp = await fetch(`${serverUrl}/api/convert/${activeTool.id}`, {
      method: "POST",
      body: formData,
    });

    if (!resp.ok) {
      let msg = `Conversion failed (${resp.status}).`;
      try {
        const err = await resp.json();
        if (err.detail) msg = err.detail;
      } catch {}
      throw new Error(msg);
    }

    const blob = await resp.blob();
    lastDownloadUrl = URL.createObjectURL(blob);

    const disp = resp.headers.get("Content-Disposition") || "";
    const match = disp.match(/filename="?([^"]+)"?/);
    const filename = match ? match[1] : `converted_${activeTool.id}`;

    const origSize = Number(resp.headers.get("X-Original-Size") || 0);
    const outSize = Number(resp.headers.get("X-Output-Size") || blob.size);
    const note = resp.headers.get("X-Converter-Note");

    el.downloadLink.href = lastDownloadUrl;
    el.downloadLink.download = filename;
    el.downloadLink.click();

    el.resultStats.textContent = origSize
      ? `${formatBytes(origSize)} → ${formatBytes(outSize)}`
      : `Size: ${formatBytes(outSize)}`;
    if (note) {
      el.resultNote.textContent = note;
      el.resultNote.hidden = false;
    }
    el.resultBox.hidden = false;
  } catch (err) {
    el.errorBox.textContent = err.message === "Failed to fetch"
      ? `Cannot reach backend at ${serverUrl}. Start the server first.`
      : err.message;
    el.errorBox.hidden = false;
  } finally {
    el.progressBox.hidden = true;
    el.convertBtn.disabled = !selectedFiles.length;
  }
}

el.settingsBtn.addEventListener("click", () => {
  el.settingsBox.hidden = !el.settingsBox.hidden;
});
el.saveUrlBtn.addEventListener("click", async () => {
  const cleaned = el.serverUrlInput.value.trim().replace(/\/+$/, "");
  if (!cleaned) return;
  serverUrl = cleaned;
  if (chrome?.storage?.local) {
    await chrome.storage.local.set({ serverUrl });
  }
  el.settingsBox.hidden = true;
  await checkServer();
});

el.toolSelect.addEventListener("change", (e) => selectTool(e.target.value));
el.dropZone.addEventListener("click", () => el.fileInput.click());
el.dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  el.dropZone.classList.add("dragover");
});
el.dropZone.addEventListener("dragleave", () => el.dropZone.classList.remove("dragover"));
el.dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  el.dropZone.classList.remove("dragover");
  addFiles(e.dataTransfer.files);
});
el.fileInput.addEventListener("change", (e) => {
  addFiles(e.target.files);
  e.target.value = "";
});
el.convertBtn.addEventListener("click", runConversion);
el.clearBtn.addEventListener("click", () => {
  selectedFiles = [];
  clearResult();
  renderFileList();
});

async function init() {
  populateToolSelect();
  if (chrome?.storage?.local) {
    const stored = await chrome.storage.local.get(["serverUrl"]);
    if (stored.serverUrl) serverUrl = stored.serverUrl;
  }
  el.serverUrlInput.value = serverUrl;
  await checkServer();
}

init();
