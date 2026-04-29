const apiBase = "/api/v1";

const state = {
  templates: [],
  selectedTemplateId: null,
  currentTemplate: createEmptyTemplate(),
  previewUrl: null,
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
  previewFrame: document.getElementById("preview-frame"),
  saveResult: document.getElementById("save-result"),
  saveButton: document.getElementById("save-template-button"),
  deleteButton: document.getElementById("delete-template-button"),
  addItemButton: document.getElementById("add-item-button"),
  newTemplateButton: document.getElementById("new-template-button"),
  previewButton: document.getElementById("preview-button"),
  saveLocalButton: document.getElementById("save-local-button"),
  placementTemplate: document.getElementById("placement-template"),
};

initialize();

function initialize() {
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
  elements.saveButton.addEventListener("click", saveTemplate);
  elements.deleteButton.addEventListener("click", deleteTemplate);
  elements.previewButton.addEventListener("click", generatePreview);
  elements.saveLocalButton.addEventListener("click", saveStampedPdfLocally);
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
  renderAll();
}

function renderAll() {
  renderTemplateList();
  renderTemplateFields();
  renderPlacements();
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
    node.querySelector(".placement-title").textContent = `Element ${index + 1}`;
    bindPlacementNode(node, placement, index);
    elements.placementsList.appendChild(node);
  });
}

function bindPlacementNode(node, placement, index) {
  const kindField = node.querySelector('[data-field="kind"]');
  const previewImageField = node.querySelector('[data-field="preview_image_file"]');
  const imageUploadField = node.querySelector(".image-upload-field");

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
      syncJsonOutput();
    });
  });

  previewImageField.addEventListener("change", () => {
    const file = previewImageField.files?.[0] ?? null;
    placement.preview_image_file = file;
    if (file) {
      placement.source_key = stripExtension(file.name);
      const sourceKeyField = node.querySelector('[data-field="source_key"]');
      sourceKeyField.value = placement.source_key;
    }
    syncJsonOutput();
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

  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const detail = await response.text();
    alert(`Speichern fehlgeschlagen: ${detail}`);
    return;
  }

  const saved = await response.json();
  state.selectedTemplateId = saved.id;
  state.currentTemplate = saved;
  await loadTemplates();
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
  appendStampImages(formData);

  const response = await fetch(`${apiBase}/pdf-stamps/preview`, {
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
  state.previewUrl = URL.createObjectURL(await response.blob());
  elements.previewFrame.src = state.previewUrl;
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
  appendStampImages(formData);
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

function appendStampImages(formData) {
  for (const file of elements.previewImageFiles.files) {
    formData.append("stamp_images", file);
  }
  for (const item of state.currentTemplate.items) {
    if (item.kind === "image" && item.preview_image_file) {
      formData.append("stamp_images", item.preview_image_file, buildPreviewImageUploadName(item));
    }
  }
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
