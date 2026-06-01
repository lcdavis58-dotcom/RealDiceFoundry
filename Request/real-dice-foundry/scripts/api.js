/**
 * api.js
 * Handles all communication with the Real Dice Foundry API server.
 */

export class RealDiceAPI {
  static get baseUrl() {
    return game.settings.get("real-dice-foundry", "apiUrl").replace(/\/$/, "");
  }

  /**
   * Check if the API server is reachable.
   * @returns {Promise<boolean>}
   */
  static async isAvailable() {
    try {
      const response = await fetch(`${this.baseUrl}/camera/health`, {
        signal: AbortSignal.timeout(3000)
      });
      return response.ok;
    } catch {
      return false;
    }
  }

  /**
   * Get the camera health status.
   * @returns {Promise<{status: string, has_frame: boolean}|null>}
   */
  static async getCameraHealth() {
    try {
      const response = await fetch(`${this.baseUrl}/camera/health`, {
        signal: AbortSignal.timeout(3000)
      });
      if (!response.ok) return null;
      return await response.json();
    } catch {
      return null;
    }
  }

  /**
   * Capture a single JPEG frame from the camera.
   * @returns {Promise<string|null>} Base64-encoded JPEG, or null on failure.
   */
  static async captureFrame() {
    try {
      const response = await fetch(`${this.baseUrl}/camera/frame`, {
        signal: AbortSignal.timeout(5000)
      });
      if (!response.ok) return null;
      const blob = await response.blob();
      return await this._blobToBase64(blob);
    } catch {
      return null;
    }
  }


  /**
 * Get a single annotated JPEG frame with YOLO detections overlaid.
 * @returns {Promise<string|null>} Base64-encoded JPEG or null on failure.
 */
static async getAnnotatedFrame() {
  try {
    const response = await fetch(`${this.baseUrl}/camera/annotated-frame`, {
      signal: AbortSignal.timeout(5000)
    });
    if (!response.ok) return null;
    const blob = await response.blob();
    return await this._blobToBase64(blob);
  } catch {
    return null;
  }
}

  /**
   * Get the list of available camera devices with preview images.
   * @returns {Promise<Array|null>} Array of { index, preview, selected } or null.
   */
  static async getDevices() {
  try {
    const response = await fetch(`${this.baseUrl}/camera/devices`, {
      signal: AbortSignal.timeout(60000)
    });
    if (!response.ok) return null;
    const data = await response.json();
    return data.devices ?? null;
  } catch (e) {
    console.log("RDF | getDevices error:", e);
    return null;
  }
}

  /**
   * Tell the server to switch to a different camera source.
   * @param {number} src - Camera index (0, 1, 2, ...)
   * @returns {Promise<boolean>} True on success.
   */
  static async selectCamera(src) {
    try {
      const response = await fetch(`${this.baseUrl}/camera/select`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ src }),
        signal: AbortSignal.timeout(5000)
      });
      return response.ok;
    } catch {
      return false;
    }
  }

  /**
   * Send a dice roll request to the API.
   * @param {Object} diceRequest - Dict of dice entries, e.g. { "0": { dX: 6, count: 3, damage_type: "Piercing" } }
   * @returns {Promise<Object|null>} Roll results or null on failure.
   */
  static async rollDice(diceRequest) {
    try {
      const response = await fetch(`${this.baseUrl}/dice/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(diceRequest),
        signal: AbortSignal.timeout(10000)
      });
      if (!response.ok) return null;
      return await response.json();
    } catch {
      return null;
    }
  }

  /**
 * Identify dice from the camera using the YOLO model.
 * @param {Object} diceRequest - Dict of dice entries
 * @returns {Promise<Object|null>} Identification results or null on failure.
 */
static async identifyDice(diceRequest) {
  try {
    const response = await fetch(`${this.baseUrl}/dice/identify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(diceRequest),
      signal: AbortSignal.timeout(15000)
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

  /**
   * Convert a Blob to a base64 string.
   * @param {Blob} blob
   * @returns {Promise<string>}
   */
  static _blobToBase64(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
  }
}
