const apiBase = "/api/v1";

const state = {
  templates: [],
  selectedTemplateId: null,
  currentTemplate: createEmptyTemplate(),
  previewUrl: null,
  previewPage: null,
  selectedPlacementIndex: null,
  imageFilesBySourceKey: new Map(),
  handlesVisible: true,
  simpleView: localStorage.getItem("pdf-stamp-editor-simple-view") === "true",
};

const elements = {
  templateList: document.getElementById("template-list"),
  templateCount: document.getElementById("template-count"),
  templateName: document.getElementById("template-name"),
  templateDescription: document.getElementById("template-description"),
  templatePageStrategy: document.getElementById("template-page-strategy"),
  templateMetadata: document.getElementById("template-metadata"),
  placementsList: document.getElementById("placements-list"),
  templateJsonOutput: document.getElementById("template-json-output"),
  previewPdfFile: document.getElementById("preview-pdf-file"),
  saveOutputFilename: document.getElementById("save-output-filename"),
  previewImageFiles: document.getElementById("preview-image-files"),
  previewIndexData: document.getElementById("preview-index-data"),
  previewStage: document.getElementById("preview-stage"),
  previewImage: document.getElementById("preview-image"),
  previewPlaceholder: document.getElementById("preview-placeholder"),
  positioningLayer: document.getElementById("positioning-layer"),
  positioningHelp: document.getElementById("positioning-help"),
  positioningStatus: document.getElementById("positioning-status"),
  saveResult: document.getElementById("save-result"),
  templateSaveResult: document.getElementById("template-save-result"),
  saveButton: document.getElementById("save-template-button"),
  deleteButton: document.getElementById("delete-template-button"),
  addItemButton: document.getElementById("add-item-button"),
  newTemplateButton: document.getElementById("new-template-button"),
  simpleViewToggle: document.getElementById("simple-view-toggle"),
  previewButton: document.getElementById("preview-button"),
  saveLocalButton: document.getElementById("save-local-button"),
  toggleHandlesButton: document.getElementById("toggle-handles-button"),
  placementTemplate: document.getElementById("placement-template"),
};

initialize();

window.setInterval(() => {
  if (state.previewPage && !elements.previewStage.querySelector(".placement-handle")) {
    safelyRenderPositioningLayer();
  }
}, 400);

function initialize() {
  applySimpleView();
  bindTemplateFields();
  bindActions();
  loadTemplates();
}

function bindTemplateFields() {
  elements.templateName.addEventListener("input", () => {
    state.currentTemplate.name = elements.templateName.value;
    syncJsonOutput();
  });
  elements.templateDescription.addEventListener("input", () => {
    state.currentTemplate.description = elements.templateDescription.value;
    syncJsonOutput();
  });
  elements.templatePageStrategy.addEventListener("change", () => {
    state.currentTemplate.page_strategy = elements.templatePageStrategy.value;
    syncJsonOutput();
  });
  elements.templateMetadata.addEventListener("input", () => syncJsonOutput());
}

function bindActions() {
  elements.addItemButton.addEventListener("click", () => {
    state.currentTemplate.items.push(createEmptyPlacement(state.currentTemplate.items.length));
    renderPlacements();
    syncJsonOutput();
  });
  elements.newTemplateButton.addEventListener("click", () => {
    state.selectedTemplateId = null;
    state.currentTemplate = createEmptyTemplate();
    renderAll();
  });
  elements.simpleViewToggle.addEventListener("click", toggleSimpleView);
  elements.saveButton.addEventListener("click", saveTemplate);
  elements.deleteButton.addEventListener("click", deleteTemplate);
  elements.previewButton.addEventListener("click", generatePreview);
  elements.saveLocalButton.addEventListener("click", saveStampedPdfLocally);
  elements.toggleHandlesButton.addEventListener("click", togglePlacementHandles);
}

function toggleSimpleView() {
  state.simpleView = !state.simpleView;
  localStorage.setItem("pdf-stamp-editor-simple-view", String(state.simpleView));
  applySimpleView();
}

function applySimpleView() {
  document.body.classList.toggle("simple-view", state.simpleView);
  elements.simpleViewToggle.textContent = state.simpleView ? "Erweiterte Ansicht" : "Simple Ansicht";
  elements.simpleViewToggle.setAttribute("aria-pressed", String(state.simpleView));
}

async function loadTemplates() {
  const response = await fetch(`${apiBase}/pdf-stamp-templates`);
  state.templates = await response.json();
  elements.templateCount.textContent = String(state.templates.length);

  if (state.templates.length > 0 && !state.selectedTemplateId) {
    await selectTemplate(state.templates[0].id);
    return;
  }

  renderTemplateList();
  renderAll();
}

async function selectTemplate(templateId) {
  const response = await fetch(`${apiBase}/pdf-stamp-templates/${templateId}`);
  state.currentTemplate = await response.json();
  state.selectedTemplateId = templateId;
  await hydrateTemplateImageFiles();
  renderAll();
}

function renderAll() {
  renderTemplateList();
  renderTemplateFields();
  renderPlacements();
  renderPositioningLayer();
  syncJsonOutput();
}

function renderTemplateList() {
  elements.templateList.innerHTML = "";
  for (const template of state.templates) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = template.id === state.selectedTemplateId ? "active" : "";
    button.innerHTML = `
      <strong>${escapeHtml(template.name)}</strong>
      <div>${escapeHtml(template.description || "Ohne Beschreibung")}</div>
      <small>${template.item_count} Elemente</small>
    `;
    button.addEventListener("click", () => selectTemplate(template.id));
    elements.templateList.appendChild(button);
  }
}

function renderTemplateFields() {
  elements.templateName.value = state.currentTemplate.name || "";
  elements.templateDescription.value = state.currentTemplate.description || "";
  elements.templatePageStrategy.value = state.currentTemplate.page_strategy || "all";
  elements.templateMetadata.value = JSON.stringify(state.currentTemplate.metadata || {}, null, 2);
}

function renderPlacements() {
  elements.placementsList.innerHTML = "";
  state.currentTemplate.items.forEach((placement, index) => {
    const node = elements.placementTemplate.content.firstElementChild.cloneNode(true);
    node.dataset.placementIndex = String(index);
    node.querySelector(".placement-title").textContent = `Element ${index + 1}`;
    bindPlacementNode(node, placement, index);
    elements.placementsList.appendChild(node);
  });
}

function bindPlacementNode(node, placement, index) {
  const kindField = node.querySelector('[data-field="kind"]');
  const previewImageField = node.querySelector('[data-field="preview_image_file"]');
  const imageUploadField = node.querySelector(".image-upload-field");

  restoreFileInput(previewImageField, placement.preview_image_file);

  node.querySelectorAll("[data-field]").forEach((field) => {
    const key = field.dataset.field;
    if (key === "preview_image_file") {
      return;
    }

    field.value = placement[key] ?? "";
    field.addEventListener("input", () => {
      placement[key] = normalizeFieldValue(key, field.value);
      if (placement[key] === "") {
        placement[key] = null;
      }
      togglePlacementFields(node, placement);
      renderPositioningLayer();
      syncJsonOutput();
    });
  });

  previewImageField.addEventListener("change", () => {
    const file = previewImageField.files?.[0] ?? null;
    placement.preview_image_file = file;
    if (file) {
      placement.source_key = stripExtension(file.name);
      state.imageFilesBySourceKey.set(placement.source_key, file);
      const sourceKeyField = node.querySelector('[data-field="source_key"]');
      sourceKeyField.value = placement.source_key;
    }
    syncJsonOutput();
    renderPositioningLayer();
  });

  node.addEventListener("pointerdown", () => {
    state.selectedPlacementIndex = index;
    renderPositioningLayer();
  });

  node.querySelector(".remove-item").addEventListener("click", () => {
    state.currentTemplate.items.splice(index, 1);
    reindexSortOrders();
    renderPlacements();
    syncJsonOutput();
  });

  node.querySelector(".move-up").addEventListener("click", () => movePlacement(index, -1));
  node.querySelector(".move-down").addEventListener("click", () => movePlacement(index, 1));
  togglePlacementFields(node, placement);
}

function movePlacement(index, direction) {
  const targetIndex = index + direction;
  if (targetIndex < 0 || targetIndex >= state.currentTemplate.items.length) {
    return;
  }
  const [item] = state.currentTemplate.items.splice(index, 1);
  state.currentTemplate.items.splice(targetIndex, 0, item);
  reindexSortOrders();
  renderPlacements();
  syncJsonOutput();
}

function reindexSortOrders() {
  state.currentTemplate.items.forEach((item, index) => {
    item.sort_order = index;
  });
}

function syncJsonOutput() {
  try {
    state.currentTemplate.metadata = parseJson(elements.templateMetadata.value, "Metadaten");
  } catch (error) {
    elements.templateJsonOutput.value = error.message;
    return;
  }
  elements.templateJsonOutput.value = JSON.stringify(exportCurrentTemplate(), null, 2);
}

async function saveTemplate() {
  let payload;
  try {
    payload = exportCurrentTemplate();
  } catch (error) {
    alert(error.message);
    return;
  }
  if (!payload.name.trim()) {
    alert("Bitte einen Template-Namen vergeben.");
    return;
  }
  if (payload.items.length === 0) {
    alert("Bitte mindestens ein Element anlegen.");
    return;
  }

  const method = state.selectedTemplateId ? "PUT" : "POST";
  const url = state.selectedTemplateId
    ? `${apiBase}/pdf-stamp-templates/${state.selectedTemplateId}`
    : `${apiBase}/pdf-stamp-templates`;

  setTemplateSaveResult("Speichere Vorlage und Bilddateien ...", "pending");
  elements.saveButton.disabled = true;
  try {
    const response = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      throw new Error(await response.text());
    }

    const saved = await response.json();
    rememberTemplateImageFiles();
    state.selectedTemplateId = saved.id;
    state.currentTemplate = saved;
    await persistTemplateImageFiles();
  } catch (error) {
    setTemplateSaveResult(`Speichern fehlgeschlagen: ${error.message || error}`, "error");
    return;
  } finally {
    elements.saveButton.disabled = false;
  }
  await hydrateTemplateImageFiles();
  await loadTemplates();
  setTemplateSaveResult("Vorlage inklusive Bilddateien gespeichert.", "success");
}

async function deleteTemplate() {
  if (!state.selectedTemplateId) {
    state.currentTemplate = createEmptyTemplate();
    renderAll();
    return;
  }

  const confirmed = window.confirm("Soll die Vorlage wirklich geloescht werden?");
  if (!confirmed) {
    return;
  }

  const response = await fetch(`${apiBase}/pdf-stamp-templates/${state.selectedTemplateId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    alert("Loeschen fehlgeschlagen.");
    return;
  }

  state.selectedTemplateId = null;
  state.currentTemplate = createEmptyTemplate();
  await loadTemplates();
}

async function generatePreview() {
  const pdfFile = elements.previewPdfFile.files[0];
  if (!pdfFile) {
    alert("Bitte zuerst ein Test-PDF waehlen.");
    return;
  }

  let payload;
  try {
    payload = {
      template: exportCurrentTemplate(),
      index_data: parseJson(elements.previewIndexData.value, "Beispiel-Indexdaten"),
    };
  } catch (error) {
    alert(error.message);
    return;
  }

  const formData = new FormData();
  formData.append("pdf_file", pdfFile);
  formData.append("payload", JSON.stringify(payload));
  await appendStampImages(formData);

  const response = await fetch(`${apiBase}/pdf-stamps/preview-page`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    const detail = await response.text();
    alert(`Preview fehlgeschlagen: ${detail}`);
    return;
  }

  if (state.previewUrl) {
    URL.revokeObjectURL(state.previewUrl);
  }
  state.previewPage = {
    width: Number(response.headers.get("X-PDF-Page-Width")) || 595.28,
    height: Number(response.headers.get("X-PDF-Page-Height")) || 841.89,
    pageCount: Number(response.headers.get("X-PDF-Page-Count")) || 1,
  };
  state.previewUrl = URL.createObjectURL(await response.blob());
  elements.previewImage.onload = activateInteractivePreview;
  elements.previewImage.onerror = () => {
    elements.positioningStatus.textContent = "Die PDF-Vorschau konnte nicht als interaktive Seite geladen werden.";
  };
  elements.previewImage.src = state.previewUrl;
  elements.previewImage.decode().then(activateInteractivePreview).catch(() => {});
}

function activateInteractivePreview() {
  elements.previewStage.classList.add("has-preview");
  elements.previewPlaceholder.classList.add("is-hidden");
  elements.positioningHelp.classList.remove("is-hidden");
  elements.toggleHandlesButton.disabled = false;
  updateHandleVisibility();
  schedulePositioningLayerRender();
}

function togglePlacementHandles() {
  state.handlesVisible = !state.handlesVisible;
  updateHandleVisibility();
}

function updateHandleVisibility() {
  elements.previewStage.classList.toggle("handles-hidden", !state.handlesVisible);
  elements.toggleHandlesButton.textContent = state.handlesVisible
    ? "Ziehgriffe ausblenden"
    : "Ziehgriffe einblenden";
  elements.toggleHandlesButton.setAttribute("aria-pressed", String(state.handlesVisible));
  elements.toggleHandlesButton.style.setProperty(
    "background",
    state.handlesVisible ? "#e5f2ff" : "#fff1da",
    "important",
  );
  const handleToggleColor = state.handlesVisible ? "#e5f2ff" : "#fff1da";
  elements.toggleHandlesButton.style.setProperty(
    "background-image",
    `linear-gradient(${handleToggleColor}, ${handleToggleColor})`,
    "important",
  );
  elements.toggleHandlesButton.style.setProperty(
    "border-color",
    state.handlesVisible ? "#0a6bdc" : "#9c6328",
  );
  elements.toggleHandlesButton.style.setProperty(
    "color",
    state.handlesVisible ? "#064b9a" : "#63370d",
  );
}

async function saveStampedPdfLocally() {
  const pdfFile = elements.previewPdfFile.files[0];
  if (!pdfFile) {
    setSaveResult("Bitte zuerst ein Test-PDF waehlen.", "error");
    alert("Bitte zuerst ein Test-PDF waehlen.");
    return;
  }

  let payload;
  try {
    payload = {
      template: exportCurrentTemplate(),
      index_data: parseJson(elements.previewIndexData.value, "Beispiel-Indexdaten"),
      output_filename: elements.saveOutputFilename.value.trim() || null,
    };
  } catch (error) {
    setSaveResult(error.message, "error");
    alert(error.message);
    return;
  }

  const formData = new FormData();
  formData.append("pdf_file", pdfFile);
  formData.append("payload", JSON.stringify(payload));
  await appendStampImages(formData);
  setSaveResult("Speichere gestempeltes PDF ...", "pending");
  elements.saveLocalButton.disabled = true;

  try {
    const response = await fetch(`${apiBase}/pdf-stamps/save-local`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      const detail = await response.text();
      setSaveResult(`Speichern fehlgeschlagen: ${detail}`, "error");
      alert(`Speichern fehlgeschlagen: ${detail}`);
      return;
    }

    const saved = await response.json();
    setSaveResult(`Gespeichert unter: ${saved.absolute_path}`, "success");
  } catch (error) {
    const message = `Speichern fehlgeschlagen: ${error.message || error}`;
    setSaveResult(message, "error");
    alert(message);
  } finally {
    elements.saveLocalButton.disabled = false;
  }
}

function exportCurrentTemplate() {
  const metadata = parseJson(elements.templateMetadata.value, "Metadaten");
  return {
    name: state.currentTemplate.name || "",
    description: state.currentTemplate.description || null,
    page_strategy: state.currentTemplate.page_strategy || "all",
    metadata,
    items: state.currentTemplate.items.map((item, index) => ({
      kind: item.kind,
      source_key: item.source_key || null,
      static_value: item.static_value || null,
      page_number: item.page_number || null,
      page_anchor: item.page_anchor || "bottom_left",
      x: numberOrDefault(item.x, 0),
      y: numberOrDefault(item.y, 0),
      width: nullableNumber(item.width),
      height: nullableNumber(item.height),
      rotation: numberOrDefault(item.rotation, 0),
      font_name: item.font_name || "Helvetica",
      font_size: numberOrDefault(item.font_size, 11),
      text_color: item.text_color || "#000000",
      fill_color: item.fill_color || null,
      opacity: numberOrDefault(item.opacity, 1),
      horizontal_anchor: item.horizontal_anchor || "left",
      vertical_anchor: item.vertical_anchor || "bottom",
      sort_order: index,
    })),
  };
}

function createEmptyTemplate() {
  return {
    name: "",
    description: "",
    page_strategy: "all",
    metadata: {},
    items: [createEmptyPlacement(0)],
  };
}

function createEmptyPlacement(sortOrder) {
  return {
    kind: "static_text",
    source_key: "",
    preview_image_file: null,
    static_value: "",
    page_number: null,
    page_anchor: "top_left",
    x: 20,
    y: -20,
    width: null,
    height: null,
    rotation: 0,
    font_name: "Helvetica",
    font_size: 11,
    text_color: "#000000",
    fill_color: null,
    opacity: 1,
    horizontal_anchor: "left",
    vertical_anchor: "bottom",
    sort_order: sortOrder,
  };
}

function parseJson(value, label) {
  try {
    return JSON.parse(value || "{}");
  } catch (error) {
    throw new Error(`${label} ist kein gueltiges JSON.`);
  }
}

function normalizeFieldValue(key, value) {
  const numericFields = new Set(["page_number", "x", "y", "width", "height", "rotation", "font_size", "opacity"]);
  if (numericFields.has(key)) {
    return value === "" ? "" : Number(value);
  }
  return value;
}

function togglePlacementFields(node, placement) {
  const isImage = placement.kind === "image";
  const staticValueField = node.querySelector('[data-field="static_value"]').closest("label");
  const previewImageField = node.querySelector(".image-upload-field");
  staticValueField.classList.toggle("is-hidden", isImage);
  previewImageField.classList.toggle("is-hidden", !isImage);
}

function nullableNumber(value) {
  return value === null || value === "" || Number.isNaN(Number(value)) ? null : Number(value);
}

function numberOrDefault(value, fallback) {
  return value === null || value === "" || Number.isNaN(Number(value)) ? fallback : Number(value);
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function stripExtension(filename) {
  const lastDot = filename.lastIndexOf(".");
  return lastDot > 0 ? filename.slice(0, lastDot) : filename;
}

function buildPreviewImageUploadName(item) {
  const originalName = item.preview_image_file?.name || "image.png";
  const extensionIndex = originalName.lastIndexOf(".");
  const extension = extensionIndex >= 0 ? originalName.slice(extensionIndex) : ".png";
  const sourceKey = (item.source_key || stripExtension(originalName) || "image").trim();
  return `${sourceKey}${extension}`;
}

async function appendStampImages(formData) {
  const uploadedSourceKeys = new Set();
  for (const file of elements.previewImageFiles.files) {
    formData.append("stamp_images", file);
    uploadedSourceKeys.add(stripExtension(file.name));
  }
  for (const item of state.currentTemplate.items) {
    const imageFile = item.preview_image_file || state.imageFilesBySourceKey.get(item.source_key);
    if (item.kind === "image" && imageFile && !uploadedSourceKeys.has(item.source_key)) {
      formData.append("stamp_images", imageFile, buildPreviewImageUploadName({ ...item, preview_image_file: imageFile }));
      uploadedSourceKeys.add(item.source_key);
    }
  }
}

function rememberTemplateImageFiles() {
  for (const item of state.currentTemplate.items) {
    if (item.kind === "image" && item.source_key && item.preview_image_file) {
      state.imageFilesBySourceKey.set(item.source_key, item.preview_image_file);
    }
  }
}

async function persistTemplateImageFiles() {
  if (!state.selectedTemplateId) {
    return;
  }
  for (const item of state.currentTemplate.items) {
    if (item.kind !== "image" || !item.source_key) {
      continue;
    }
    const imageFile = item.preview_image_file || state.imageFilesBySourceKey.get(item.source_key);
    if (!imageFile) {
      continue;
    }
    const formData = new FormData();
    formData.append("image_file", imageFile, imageFile.name);
    const response = await fetch(
      `${apiBase}/pdf-stamp-templates/${state.selectedTemplateId}/images/${encodeURIComponent(item.source_key)}`,
      { method: "PUT", body: formData },
    );
    if (!response.ok) {
      throw new Error(await response.text());
    }
  }
}

async function hydrateTemplateImageFiles() {
  for (const item of state.currentTemplate.items) {
    if (item.kind !== "image" || !item.source_key) {
      continue;
    }
    let imageFile = state.imageFilesBySourceKey.get(item.source_key) || null;
    if (!imageFile && state.selectedTemplateId) {
      const response = await fetch(
        `${apiBase}/pdf-stamp-templates/${state.selectedTemplateId}/images/${encodeURIComponent(item.source_key)}`,
      );
      if (response.ok) {
        const imageBlob = await response.blob();
        imageFile = new File([imageBlob], `${item.source_key}.image`, { type: imageBlob.type || "image/png" });
        state.imageFilesBySourceKey.set(item.source_key, imageFile);
      }
    }
    item.preview_image_file = imageFile;
  }
}

function restoreFileInput(fileInput, file) {
  if (!file) {
    return;
  }
  try {
    const transfer = new DataTransfer();
    transfer.items.add(file);
    fileInput.files = transfer.files;
  } catch {
    // The asset remains available for preview and PDF generation even in restrictive browsers.
  }
}

function renderPositioningLayer() {
  elements.positioningLayer.innerHTML = "";
  elements.previewStage.querySelectorAll(".placement-handle").forEach((handle) => handle.remove());
  if (!state.previewPage || !elements.previewImage.naturalWidth) {
    elements.positioningStatus.textContent = "Vorschau wird geladen ...";
    return false;
  }

  let handleCount = 0;
  state.currentTemplate.items.forEach((placement, index) => {
    if (placement.page_number && placement.page_number !== 1) {
      return;
    }
    const handle = document.createElement("button");
    handle.type = "button";
    handle.className = "placement-handle";
    if (state.selectedPlacementIndex === index) {
      handle.classList.add("is-selected");
    }
    handle.textContent = placementLabel(placement, index);
    handle.title = "Ziehen, um die Position auf dem PDF zu aendern";
    Object.assign(handle.style, {
      position: "absolute",
      zIndex: "99",
      display: "inline-flex",
      pointerEvents: "auto",
      alignItems: "center",
      gap: "6px",
      padding: "8px 11px",
      border: "2px solid #075fc7",
      borderRadius: "999px",
      color: "#ffffff",
      background: "#0a6bdc",
      boxShadow: "0 4px 14px rgba(5, 55, 112, 0.45)",
      fontSize: "12px",
      fontWeight: "700",
      whiteSpace: "nowrap",
      cursor: "grab",
      transform: "translate(-18%, -18%)",
    });
    positionHandle(handle, placement);
    handle.addEventListener("pointerdown", (event) => startPlacementDrag(event, index, handle));
    elements.previewStage.appendChild(handle);
    handleCount += 1;
  });
  elements.positioningStatus.textContent = handleCount
    ? `${handleCount} Ziehgriff${handleCount === 1 ? "" : "e"} aktiv. Blau = Stempel, Gold = ausgewaehlt.`
    : "Auf der ersten Vorschauseite ist kein Stempel aktiv.";
  return true;
}

function schedulePositioningLayerRender() {
  let attempts = 0;
  const renderWhenReady = () => {
    const rendered = safelyRenderPositioningLayer();
    if (!rendered && attempts < 12) {
      attempts += 1;
      window.setTimeout(renderWhenReady, 100);
    }
  };
  requestAnimationFrame(renderWhenReady);
}

function safelyRenderPositioningLayer() {
  try {
    return renderPositioningLayer();
  } catch (error) {
    elements.positioningStatus.textContent = `Drag-Ansicht konnte nicht aufgebaut werden: ${error.message || error}`;
    elements.positioningStatus.classList.add("is-error");
    return false;
  }
}

function startPlacementDrag(event, index, handle) {
  event.preventDefault();
  event.stopPropagation();
  state.selectedPlacementIndex = index;
  handle.classList.add("is-dragging");
  handle.setPointerCapture(event.pointerId);
  movePlacementToPointer(index, event.clientX, event.clientY, handle);

  const onMove = (moveEvent) => {
    movePlacementToPointer(index, moveEvent.clientX, moveEvent.clientY, handle);
  };
  const onEnd = () => {
    handle.classList.remove("is-dragging");
    handle.removeEventListener("pointermove", onMove);
    handle.removeEventListener("pointerup", onEnd);
    handle.removeEventListener("pointercancel", onEnd);
    renderPositioningLayer();
  };
  handle.addEventListener("pointermove", onMove);
  handle.addEventListener("pointerup", onEnd);
  handle.addEventListener("pointercancel", onEnd);
}

function movePlacementToPointer(index, clientX, clientY, handle) {
  const placement = state.currentTemplate.items[index];
  const stageRect = elements.previewStage.getBoundingClientRect();
  if (!placement || !state.previewPage || !stageRect.width || !stageRect.height) {
    return;
  }

  const localX = clamp(clientX - stageRect.left, 0, stageRect.width);
  const localY = clamp(clientY - stageRect.top, 0, stageRect.height);
  const pageX = (localX / stageRect.width) * state.previewPage.width;
  const pageY = ((stageRect.height - localY) / stageRect.height) * state.previewPage.height;
  const anchor = pageAnchorPoint(placement.page_anchor);

  placement.x = roundToTwo(pageX - (anchor.x * state.previewPage.width));
  placement.y = roundToTwo(pageY - (anchor.y * state.previewPage.height));
  updatePositionInputs(index, placement);
  positionHandle(handle, placement);
  syncJsonOutput();
}

function positionHandle(handle, placement) {
  const anchor = pageAnchorPoint(placement.page_anchor);
  const pdfX = (anchor.x * state.previewPage.width) + numberOrDefault(placement.x, 0);
  const pdfY = (anchor.y * state.previewPage.height) + numberOrDefault(placement.y, 0);
  handle.style.left = `${clamp((pdfX / state.previewPage.width) * 100, 0, 100)}%`;
  handle.style.top = `${clamp(((state.previewPage.height - pdfY) / state.previewPage.height) * 100, 0, 100)}%`;
}

function updatePositionInputs(index, placement) {
  const node = elements.placementsList.querySelector(`[data-placement-index="${index}"]`);
  if (!node) {
    return;
  }
  node.querySelector('[data-field="x"]').value = placement.x;
  node.querySelector('[data-field="y"]').value = placement.y;
}

function pageAnchorPoint(anchor) {
  const points = {
    top_left: { x: 0, y: 1 },
    top_center: { x: 0.5, y: 1 },
    top_right: { x: 1, y: 1 },
    middle_left: { x: 0, y: 0.5 },
    center: { x: 0.5, y: 0.5 },
    middle_right: { x: 1, y: 0.5 },
    bottom_left: { x: 0, y: 0 },
    bottom_center: { x: 0.5, y: 0 },
    bottom_right: { x: 1, y: 0 },
  };
  return points[anchor] || points.bottom_left;
}

function placementLabel(placement, index) {
  if (placement.kind === "image") {
    return `Bild ${index + 1}`;
  }
  return placement.static_value || placement.source_key || `Stempel ${index + 1}`;
}

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max);
}

function roundToTwo(value) {
  return Math.round(value * 100) / 100;
}

function setSaveResult(message, state) {
  elements.saveResult.textContent = message;
  elements.saveResult.classList.remove("is-error", "is-pending");
  if (state === "error") {
    elements.saveResult.classList.add("is-error");
  }
  if (state === "pending") {
    elements.saveResult.classList.add("is-pending");
  }
}

function setTemplateSaveResult(message, state) {
  elements.templateSaveResult.textContent = message;
  elements.templateSaveResult.classList.remove("is-error", "is-pending");
  if (state === "error") {
    elements.templateSaveResult.classList.add("is-error");
  }
  if (state === "pending") {
    elements.templateSaveResult.classList.add("is-pending");
  }
}
