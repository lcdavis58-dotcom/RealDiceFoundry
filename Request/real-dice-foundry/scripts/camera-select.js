/**
 * camera-select.js
 * Settings menu for selecting the active hardware camera.
 * Calls /camera/devices to list available cameras with previews,
 * then calls /camera/select to activate the chosen one.
 */

import { RealDiceAPI } from "./api.js";

const MODULE_ID = "real-dice-foundry";

export class CameraSelectMenu extends FormApplication {
  constructor(object = {}, options = {}) {
    super(object, options);
    this.devices = [];
    this.selectedSrc = game.settings.get(MODULE_ID, "selectedCamera") ?? 0;
    this.loading = false;
    this.error = null;
    this._clickListenerAttached = false;
  }

  static get defaultOptions() {
    return foundry.utils.mergeObject(super.defaultOptions, {
      id: "rdf-camera-select",
      title: game.i18n.localize("RDF.CameraSelect.Title"),
      template: "modules/real-dice-foundry/templates/camera-select/device-grid.html",
      width: 360,
      height: "auto",
      classes: ["real-dice-foundry", "camera-select"],
      closeOnSubmit: false,
      submitOnChange: false,
      resizable: false
    });
  }

  async getData() {
    return {
      devices: this.devices,
      selectedSrc: this.selectedSrc,
      loading: this.loading,
      error: this.error,
      hasDevices: this.devices.length > 0
      // i18n: {
      //   refresh: game.i18n.localize("RDF.CameraSelect.Refresh"),
      //   select: game.i18n.localize("RDF.CameraSelect.Select"),
      //   close: game.i18n.localize("RDF.CameraSelect.Close"),
      //   noDevices: game.i18n.localize("RDF.CameraSelect.NoDevices"),
      //   loading: game.i18n.localize("RDF.CameraSelect.Loading"),
      //   currentLabel: game.i18n.localize("RDF.CameraSelect.CurrentLabel"),
      //   activeLabel: game.i18n.localize("RDF.CameraSelect.ActiveLabel")
      // }
    };
  }

activateListeners(html) {
  super.activateListeners(html);

  html.find("#rdf-refresh-cameras").click(() => this._loadDevices());
  html.find("#rdf-close-camera").click(() => this.close());
  // Auto-load immediately when window opens
  setTimeout(() => this._loadDevices(), 50);
}

// Foundry v13 lifecycle hook — runs after each render completes
async _onRender(html) {
  await this._loadDevices();
}

async _onSelectDevice(e) {
  const btn = e.currentTarget;
  const src = parseInt(btn.dataset.src);
  if (isNaN(src)) return;

  // Visual feedback immediately
  this.element.find(".rdf-device-select-btn").each(function() {
    $(this).removeClass("selected").text("Select");
  });
  $(btn).addClass("selected").html('<i class="fas fa-spinner fa-spin"></i> Applying...');

  // Apply immediately
  const result = await RealDiceAPI.selectCamera(src);
  if (result) {
    this.selectedSrc = src;
    await game.settings.set(MODULE_ID, "selectedCamera", src);
    ui.notifications.info(game.i18n.format("RDF.CameraSelect.Applied", { src }));
    $(btn).html('<i class="fas fa-check"></i> Active');
    // Small delay so user sees the confirmation before window closes
    setTimeout(() => this.close(), 600);
  } else {
    ui.notifications.error(game.i18n.localize("RDF.CameraSelect.ApplyFailed"));
    $(btn).removeClass("selected").text("Select");
  }
}

async _loadDevices() {
  this.loading = true;
  this.error = null;
  this.devices = [];
  this._updateDisplay();

  const available = await RealDiceAPI.isAvailable();
  if (!available) {
    this.loading = false;
    this.error = game.i18n.localize("RDF.Error.ApiUnavailable");
    this._updateDisplay();
    return;
  }

  const devices = await RealDiceAPI.getDevices();
  this.loading = false;

  if (!devices) {
    this.error = game.i18n.localize("RDF.CameraSelect.LoadFailed");
  } else {
    this.devices = devices;
    const serverSelected = devices.find(d => d.selected);
    if (serverSelected) {
      this.selectedSrc = serverSelected.index;
      await game.settings.set(MODULE_ID, "selectedCamera", this.selectedSrc);
    }
  }

  this._updateDisplay();

  setTimeout(() => {
    if (this.element?.length) {
      const content = this.element.find(".rdf-camera-select")[0];
      if (content) {
        const height = content.scrollHeight + 80; // 80 for title bar and padding
        this.setPosition({ height });
      }
    }
  }, 100);
}

_updateDisplay() {
  if (!this.element?.length) return;
  const grid = this.element.find(".rdf-device-grid");
  const empty = this.element.find(".rdf-cs-empty");
  const loading = this.element.find(".rdf-cs-loading");
  const error = this.element.find(".rdf-cs-error");
  const applyBtn = this.element.find("#rdf-apply-camera");
  const status = this.element.find(".rdf-cs-status");

  loading.hide();
  error.hide();
  empty.hide();
  status.hide();
  grid.empty().hide();

  if (this.loading) {
    loading.show();
    status.text("Scanning for cameras, please wait...").show();
    return;
  }

  if (this.error) {
    error.find("span").text(this.error);
    error.show();
    return;
  }

  if (this.devices.length === 0) {
    empty.show();
    applyBtn.prop("disabled", true);
    return;
  }

  this.devices.forEach(device => {
    const isActive = device.selected;
    const isSelected = device.index === this.selectedSrc;
    const card = $(`
      <div class="rdf-device-card ${isActive ? "active" : ""}" data-src="${device.index}">
        <div class="rdf-device-header">
          <span class="rdf-device-label">
            <i class="fas fa-camera"></i> Camera ${device.index}
            ${isActive ? '<span class="rdf-device-active-tag">(Active)</span>' : ""}
          </span>
          <button type="button" class="rdf-device-select-btn ${isSelected ? "selected" : ""}" data-src="${device.index}">
            ${isSelected ? '<i class="fas fa-check"></i> Active' : "Select"}
          </button>
        </div>
        <div class="rdf-device-preview">
          <img src="data:image/jpeg;base64,${device.preview}" alt="Camera ${device.index}" />
        </div>
      </div>
    `);
    grid.append(card);
  });

  grid.show();

  if (!this._clickListenerAttached) {
    this.element[0].addEventListener("click", (e) => {
      const btn = e.target.closest(".rdf-device-select-btn");
      if (!btn) return;
      this._onSelectDevice({ currentTarget: btn });
    });
    this._clickListenerAttached = true;
  }
}

async _updateObject() {}
}
