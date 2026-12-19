const TOOLS = [
  // Phase 1
  { id: "pdf-to-docx", phase: 1, name: "PDF → Word", hint: ".pdf to .docx", desc: "Edit a PDF assignment or question paper.", accept: ".pdf", multi: false, requires: null },
  { id: "office-to-pdf", phase: 1, name: "Office → PDF", hint: "Word, PPT, Excel", desc: "Convert .docx, .pptx, or .xlsx to PDF.", accept: ".docx,.doc,.pptx,.ppt,.xlsx,.xls,.odt,.odp,.ods", multi: false, requires: "libreoffice" },
  { id: "images-to-pdf", phase: 1, name: "Images → PDF", hint: "JPG, PNG, HEIC", desc: "Combine photos of handwritten notes into one PDF.", accept: ".jpg,.jpeg,.png,.heic,.heif,.webp", multi: true, requires: null },
  { id: "merge-pdf", phase: 1, name: "Merge PDFs", hint: "Combine files", desc: "Combine chapters or assignment parts in any order.", accept: ".pdf", multi: true, requires: null },
  { id: "split-pdf", phase: 1, name: "Split / Extract", hint: "Pick pages", desc: "Extract only the required pages from a PDF.", accept: ".pdf", multi: false, requires: null },
  { id: "compress-pdf", phase: 1, name: "Compress PDF", hint: "Smaller size", desc: "Shrink PDFs to meet portal upload limits.", accept: ".pdf", multi: false, requires: null },

  // Phase 2
  { id: "pdf-to-pptx", phase: 2, name: "PDF → PowerPoint", hint: "Slides (.pptx)", desc: "Turn each PDF page into a PowerPoint slide.", accept: ".pdf", multi: false, requires: "poppler" },
  { id: "pdf-to-excel", phase: 2, name: "PDF → Excel", hint: "Extract tables", desc: "Pull bordered tables out of PDFs into .xlsx.", accept: ".pdf", multi: false, requires: null },
  { id: "pdf-to-images", phase: 2, name: "PDF → Images", hint: "JPG / PNG ZIP", desc: "Export PDF pages as high-res images.", accept: ".pdf", multi: false, requires: "poppler" },
  { id: "ocr", phase: 2, name: "OCR Scan", hint: "Searchable PDF", desc: "Make scanned PDFs or images searchable.", accept: ".pdf,.jpg,.jpeg,.png", multi: false, requires: "tesseract" },
  { id: "rotate-pdf", phase: 2, name: "Rotate PDF", hint: "Fix orientation", desc: "Rotate all or selected pages by 90°, 180°, or 270°.", accept: ".pdf", multi: false, requires: null },

  // Phase 3
  { id: "protect-pdf", phase: 3, name: "Protect PDF", hint: "Add password", desc: "Encrypt a PDF with a password.", accept: ".pdf", multi: false, requires: null },
  { id: "unlock-pdf", phase: 3, name: "Unlock PDF", hint: "Remove password", desc: "Decrypt a PDF using its known password.", accept: ".pdf", multi: false, requires: null },
  { id: "heic-to-jpg", phase: 3, name: "HEIC → JPG", hint: "iPhone photos", desc: "Convert Apple .heic photos to standard .jpg.", accept: ".heic,.heif", multi: false, requires: null },
  { id: "mp4-to-mp3", phase: 3, name: "MP4 → MP3", hint: "Lecture audio", desc: "Extract MP3 audio from recorded lecture videos.", accept: ".mp4,.mov,.mkv,.webm,.avi", multi: false, media: true, requires: "ffmpeg" },
];

let capabilities = {};
let activeTool = TOOLS[0];
let selectedFiles = [];
let lastDownloadUrl = null;

const el = {
  phase1: document.getElementById("tool-grid-phase1"),
  phase2: document.getElementById("tool-grid-phase2"),
  phase3: document.getElementById("tool-grid-phase3"),
  title: document.getElementById("active-tool-title"),
  desc: document.getElementById("active-tool-desc"),
  pill: document.getElementById("tool-status-pill"),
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

function renderToolCards() {
  const containers = { 1: el.phase1, 2: el.phase2, 3: el.phase3 };
  Object.values(containers).forEach((c) => (c.innerHTML = ""));

  TOOLS.forEach((tool) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `tool-card ${tool.id === activeTool.id ? "active" : ""}`;
    btn.innerHTML = `<span class="tool-name">${tool.name}</span><span class="tool-hint">${tool.hint}</span>`;
    btn.addEventListener("click", () => selectTool(tool));
    containers[tool.phase].appendChild(btn);
  });
}

function selectTool(tool) {
  activeTool = tool;
  selectedFiles = [];
  clearResult();
  renderToolCards();
  renderToolHeader();
  renderOptions();
  renderFileList();
}

function renderToolHeader() {
  el.title.textContent = activeTool.name;
  el.desc.textContent = activeTool.desc;
  el.fileInput.accept = activeTool.accept;
  el.fileInput.multiple = activeTool.multi;
  const maxMb = activeTool.media ? 100 : 25;
  el.acceptHint.textContent = `Accepted: ${activeTool.accept} (up to ${maxMb} MB${activeTool.multi ? ", multiple files" : ""})`;

  const req = activeTool.requires;
  if (req && capabilities[req] === false) {
    el.pill.textContent = `Needs ${req} (Docker / local install)`;
    el.pill.className = "status-pill missing";
  } else {
    el.pill.textContent = "Ready";
    el.pill.className = "status-pill ready";
  }
}

function renderOptions() {
  const id = activeTool.id;
  el.optionsPanel.innerHTML = "";
  let html = "";

  if (id === "split-pdf") {
    html = `
      <div class="option-row">
        <label for="opt-pages">Pages to extract (e.g. 1-3, 7, 10-12)</label>
        <input id="opt-pages" type="text" placeholder="1-3, 5" value="1" />
      </div>`;
  } else if (id === "compress-pdf") {
    html = `
      <div class="option-row">
        <label for="opt-level">Compression level</label>
        <select id="opt-level">
          <option value="light">Light (high quality)</option>
          <option value="balanced" selected>Balanced (recommended)</option>
          <option value="strong">Strong (smallest file)</option>
        </select>
      </div>`;
  } else if (id === "images-to-pdf") {
    html = `
      <div class="option-row">
        <label for="opt-page-size">Page size</label>
        <select id="opt-page-size">
          <option value="fit" selected>Fit to image</option>
          <option value="a4">A4 standard</option>
        </select>
      </div>`;
  } else if (id === "rotate-pdf") {
    html = `
      <div class="option-row">
        <label for="opt-angle">Rotation (clockwise)</label>
        <select id="opt-angle">
          <option value="90" selected>90°</option>
          <option value="180">180°</option>
          <option value="270">270°</option>
        </select>
      </div>
      <div class="option-row">
        <label for="opt-pages">Pages (leave blank for all pages)</label>
        <input id="opt-pages" type="text" placeholder="All pages, or e.g. 1, 3-4" />
      </div>`;
  } else if (id === "protect-pdf" || id === "unlock-pdf") {
    html = `
      <div class="option-row">
        <label for="opt-password">PDF Password</label>
        <input id="opt-password" type="password" placeholder="Enter password" />
      </div>`;
  } else if (id === "pdf-to-images") {
    html = `
      <div class="option-row">
        <label for="opt-img-format">Image format</label>
        <select id="opt-img-format">
          <option value="png" selected>PNG (sharp text)</option>
          <option value="jpg">JPG (smaller size)</option>
        </select>
      </div>
      <div class="option-row">
        <label for="opt-dpi">Quality (DPI)</label>
        <select id="opt-dpi">
          <option value="100">100 DPI (fast)</option>
          <option value="150" selected>150 DPI (balanced)</option>
          <option value="250">250 DPI (high quality)</option>
        </select>
      </div>`;
  } else if (id === "ocr") {
    html = `
      <div class="option-row">
        <label for="opt-language">Document language</label>
        <select id="opt-language">
          <option value="eng" selected>English (eng)</option>
          <option value="tam">Tamil (tam)</option>
          <option value="hin">Hindi (hin)</option>
          <option value="eng+tam">English + Tamil</option>
          <option value="eng+hin">English + Hindi</option>
        </select>
      </div>`;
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
  if (activeTool.multi) {
    selectedFiles = selectedFiles.concat(incoming);
  } else {
    selectedFiles = [incoming[0]];
  }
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
      up.onclick = () => {
        [selectedFiles[idx - 1], selectedFiles[idx]] = [selectedFiles[idx], selectedFiles[idx - 1]];
        renderFileList();
      };

      const down = document.createElement("button");
      down.type = "button";
      down.className = "icon-btn";
      down.textContent = "↓";
      down.disabled = idx === selectedFiles.length - 1;
      down.onclick = () => {
        [selectedFiles[idx + 1], selectedFiles[idx]] = [selectedFiles[idx], selectedFiles[idx + 1]];
        renderFileList();
      };
      controls.append(up, down);
    }

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "icon-btn";
    remove.textContent = "×";
    remove.onclick = () => {
      selectedFiles.splice(idx, 1);
      renderFileList();
    };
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
    const resp = await fetch(`/api/convert/${activeTool.id}`, {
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
    el.resultStats.textContent = origSize
      ? `Original: ${formatBytes(origSize)} → Output: ${formatBytes(outSize)}`
      : `Output size: ${formatBytes(outSize)}`;

    if (note) {
      el.resultNote.textContent = note;
      el.resultNote.hidden = false;
    }
    el.resultBox.hidden = false;
  } catch (err) {
    el.errorBox.textContent = err.message;
    el.errorBox.hidden = false;
  } finally {
    el.progressBox.hidden = true;
    el.convertBtn.disabled = !selectedFiles.length;
  }
}

el.dropZone.addEventListener("click", () => el.fileInput.click());
el.dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    el.fileInput.click();
  }
});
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
  try {
    const resp = await fetch("/api/capabilities");
    if (resp.ok) {
      const data = await resp.json();
      capabilities = data.tools || {};
    }
  } catch {}
  renderToolCards();
  renderToolHeader();
  renderOptions();
}

init();
