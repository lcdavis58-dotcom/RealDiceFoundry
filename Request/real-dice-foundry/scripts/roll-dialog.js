/**
 * roll-dialog.js
 * Dialog for manually capturing physical dice rolls.
 */

import { RealDiceAPI } from "./api.js";

export class RealDiceDialog extends Application {
  constructor(rollRequest, onSubmit, options = {}) {
    super(options);

    /**
     * rollRequest: Array of { formula, term } objects describing what was rolled.
     * e.g. [{ formula: "3d6", dX: 6, count: 3, damage_type: "Untyped" }]
     */
    this.rollRequest = rollRequest;
    this.onSubmit = onSubmit;
    this.capturedFrame = null;
    this.results = null;
    this.state = "idle"; // idle | capturing | results | error
  }

  static get defaultOptions() {
    return foundry.utils.mergeObject(super.defaultOptions, {
      id: "real-dice-dialog",
      title: game.i18n.localize("RDF.Dialog.Title"),
      template: "modules/real-dice-foundry/templates/roll-dialog/capture-dialog.html",
      width: 480,
      height: "auto",
      classes: ["real-dice-foundry", "roll-dialog"],
      resizable: false
    });
  }

  getData() {
    return {
      instructions: game.i18n.localize("RDF.Dialog.Instructions"),
      rollRequest: this.rollRequest,
      capturedFrame: this.capturedFrame,
      results: this.results,
      state: this.state
      // i18n: {
      //   capture: game.i18n.localize("RDF.Dialog.Capture"),
      //   submit: game.i18n.localize("RDF.Dialog.Submit"),
      //   retry: game.i18n.localize("RDF.Dialog.Retry"),
      //   cancel: game.i18n.localize("RDF.Dialog.Cancel"),
      //   waiting: game.i18n.localize("RDF.Dialog.Waiting"),
      //   processing: game.i18n.localize("RDF.Dialog.Processing")
      // }
    };
  }

  activateListeners(html) {
    super.activateListeners(html);
    html.find("#rdf-capture-btn").click(() => this._onCapture());
    html.find("#rdf-submit-btn").click(() => this._onSubmit());
    html.find("#rdf-retry-btn").click(() => this._onRetry());
    html.find("#rdf-cancel-btn").click(() => this.close());
  }

async _onCapture() {
  this.state = "capturing";
  this._updateUI();

  // Check camera health first
  const health = await RealDiceAPI.getCameraHealth();
  if (!health || health.status !== "running") {
    this._showError(game.i18n.localize("RDF.Dialog.NoCamera"));
    return;
  }

  // Build dice request from rollRequest
  const dicePayload = {};
  this.rollRequest.forEach((entry, index) => {
    dicePayload[String(index)] = {
      dX: entry.dX,
      count: entry.count,
      damage_type: entry.damage_type
    };
  });

  // Single call — identifies dice AND returns annotated frame
  const response = await RealDiceAPI.identifyDice(dicePayload);
  if (!response) {
    this._showError(game.i18n.localize("RDF.Error.InvalidResponse"));
    return;
  }

  // Annotated frame comes back in the response
  if (response.annotated_frame) {
    this.capturedFrame = `data:image/jpeg;base64,${response.annotated_frame}`;
  }

  // Merge detections and unmatched into a single results object
  // matching the existing format {key: {damage_type, values}}
  this.results = {
    ...response.detections,
    ...response.unmatched
  };

  // Track which results came from camera vs fallback
  this.detectionSources = {};
  Object.keys(response.detections ?? {}).forEach(k => {
    this.detectionSources[k] = "camera";
  });
  Object.keys(response.unmatched ?? {}).forEach(k => {
    this.detectionSources[k] = "random";
  });

  this.state = "results";
  this._updateUI();
}

_onSubmit() {
  if (!this.results) return;
  this.onSubmit({
    results: this.results,
    capturedFrame: this.capturedFrame,
    detectionSources: this.detectionSources ?? {}
  });
  this.close();
}

  _onRetry() {
    this.capturedFrame = null;
    this.results = null;
    this.state = "idle";
    this._updateUI();
  }

  _showError(message) {
    this.state = "error";
    const html = this.element;
    html.find("#rdf-status-msg").text(message).addClass("error");
    html.find("#rdf-capture-btn").hide();
    html.find("#rdf-retry-btn").show();
    html.find("#rdf-submit-btn").hide();
  }

  _updateUI() {
    const html = this.element;
    if (!html.length) return;

    const statusMsg = html.find("#rdf-status-msg");
    const captureBtn = html.find("#rdf-capture-btn");
    const submitBtn = html.find("#rdf-submit-btn");
    const retryBtn = html.find("#rdf-retry-btn");
    const previewImg = html.find("#rdf-preview-img");
    const resultsSection = html.find("#rdf-results-section");

    statusMsg.removeClass("error");

    switch (this.state) {
      case "idle":
        statusMsg.text(game.i18n.localize("RDF.Dialog.Waiting"));
        captureBtn.show().prop("disabled", false);
        submitBtn.hide();
        retryBtn.hide();
        previewImg.hide();
        resultsSection.hide();
        break;

      case "capturing":
        statusMsg.text(game.i18n.localize("RDF.Dialog.Processing"));
        captureBtn.prop("disabled", true);
        submitBtn.hide();
        retryBtn.hide();
        break;

      case "results":
        statusMsg.text("");
        captureBtn.hide();
        retryBtn.show();
        submitBtn.show();

        if (this.capturedFrame) {
          previewImg.attr("src", this.capturedFrame).show();
        }

        if (this.results) {
          const rows = Object.entries(this.results).map(([key, data]) => {
            const entry = this.rollRequest[parseInt(key)];
            const total = data.values.reduce((a, b) => a + b, 0);
            const source = this.detectionSources?.[key];
            const sourceTag = source === "random"
              ? `<span class="rdf-result-fallback" title="Not detected — randomly generated">⚄ random</span>`
              : `<span class="rdf-result-camera" title="Detected by camera">📷</span>`;
            return `
              <div class="rdf-result-row">
                <span class="rdf-result-formula">${entry?.formula ?? key}</span>
                <span class="rdf-result-values">[${data.values.join(", ")}]</span>
                <span class="rdf-result-total">${total}</span>
                <span class="rdf-result-type">${data.damage_type}</span>
                ${sourceTag}
              </div>`;
          }).join("");
          resultsSection.html(rows).show();
        }

        setTimeout(() => {
          this.setPosition({ height: "auto" });
        }, 50);
        break;
    }
  }

  /**
   * Static factory — open the dialog for a given set of PF2e roll terms.
   * @param {Array} rollRequest
   * @returns {Promise<Object|null>} Resolved results, or null if cancelled/failed.
   */
  static open(rollRequest) {
    return new Promise((resolve) => {
      const dialog = new RealDiceDialog(rollRequest, (results) => {
        resolve(results);
      });
      dialog.render(true);

      // Resolve null if the window is closed without submitting
      Hooks.once("closeApplication", (app) => {
        if (app.id === "real-dice-dialog") resolve(null);
      });
    });
  }
}
