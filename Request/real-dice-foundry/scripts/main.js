/**
 * main.js
 * Real Dice Foundry — Foundry VTT Module Entry Point
 */

import { RealDiceAPI } from "./api.js";
import { RealDiceDialog } from "./roll-dialog.js";
import { CameraSelectMenu } from "./camera-select.js";
import {
  getSelectedActor,
  getStrikes,
  getSkills,
  getSaves,
  getStrikeVariants,
  getDamageSummary,
  getExpertiseNotes,
  evaluateFlatCheck,
  evaluateAttackRoll,
  getAttackerOffGuardBonus,
  getEffectiveTargetAC,
  FLAT_CHECK_DCS
} from "./pf2e.js";

const MODULE_ID = "real-dice-foundry";

// ---------------------------------------------------------------------------
// Settings Registration
// ---------------------------------------------------------------------------

Hooks.once("init", () => {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.type = "text/css";
  link.href = "modules/real-dice-foundry/styles/module.css";
  document.head.appendChild(link);

  game.settings.register(MODULE_ID, "apiUrl", {
    name: "RDF.Settings.ApiUrl.Name",
    hint: "RDF.Settings.ApiUrl.Hint",
    scope: "client",
    config: true,
    type: String,
    default: "http://localhost:5000"
  });

  game.settings.register(MODULE_ID, "enabled", {
    name: "RDF.Settings.Enabled.Name",
    hint: "RDF.Settings.Enabled.Hint",
    scope: "client",
    config: true,
    type: Boolean,
    default: true
  });

  game.settings.register(MODULE_ID, "selectedCamera", {
    name: "RDF.Settings.SelectedCamera.Name",
    hint: "RDF.Settings.SelectedCamera.Hint",
    scope: "client",
    config: false,
    type: Number,
    default: 0
  });

  game.settings.registerMenu(MODULE_ID, "cameraSelect", {
    name: "RDF.Settings.CameraSelect.Name",
    label: "RDF.Settings.CameraSelect.Label",
    hint: "RDF.Settings.CameraSelect.Hint",
    icon: "fas fa-camera",
    type: CameraSelectMenu,
    restricted: false
  });
});

// ---------------------------------------------------------------------------
// Chat Controls — Add "Roll Physical Dice" button
// ---------------------------------------------------------------------------

Hooks.on("renderChatLog", (_app, html, _data) => {
  if (!game.settings.get(MODULE_ID, "enabled")) return;

  const target = html.querySelector(".chat-form");
  if (!target) {
    console.warn("RDF | Could not find chat form to inject button");
    return;
  }

  const btn = document.createElement("a");
  btn.className = "rdf-chat-btn";
  btn.title = "Roll Physical Dice";
  btn.setAttribute("aria-label", "Roll Physical Dice");
  btn.innerHTML = '<i class="fas fa-camera"></i>';
  btn.addEventListener("click", () => _openRollBuilder());

  target.prepend(btn);
  console.log("RDF | Camera button injected successfully");
});

// ---------------------------------------------------------------------------
// Roll Builder — tabbed dialog
// ---------------------------------------------------------------------------

async function _openRollBuilder() {
  const available = await RealDiceAPI.isAvailable();
  if (!available) {
    ui.notifications.warn(game.i18n.localize("RDF.Error.ApiUnavailable"));
    return;
  }

  // Gather data for all tabs up front
  const actor = getSelectedActor();
  const strikes = actor ? getStrikes(actor) : [];
  const skills = actor ? getSkills(actor) : [];
  const saves = actor ? getSaves(actor) : [];
  const hasActor = !!actor;
  const actorName = actor?.name ?? null;
  const attackerOffGuard = actor ? getAttackerOffGuardBonus(actor) : { offGuard: false, reason: null };

  // Render all three tab templates in parallel
  const [customContent, actionContent, damageContent] = await Promise.all([
    renderTemplate("modules/real-dice-foundry/templates/dice-builder/custom-tab.html"),
    renderTemplate("modules/real-dice-foundry/templates/dice-builder/action-tab.html", {
      hasActor,
      actorName,
      attackerOffGuardReason: attackerOffGuard.reason,
      attackerIsOffGuard: attackerOffGuard.offGuard,
      strikes: strikes.map(s => ({
        slug: s.slug,
        label: s.label,
        variants: getStrikeVariants(s)
      })),
      skills,
      saves
    }),
    renderTemplate("modules/real-dice-foundry/templates/dice-builder/damage-tab.html", {
      hasActor,
      actorName,
      strikes: strikes.map(s => {
        const dmg = getDamageSummary(actor, s, false);
        return {
          slug: s.slug,
          label: s.label,
          ...dmg
        };
      })
    })
  ]);

  // Wrap all three in a tabbed container
  const content = `
    <nav class="tabs" data-group="rdf-tabs">
      <a class="item active" data-tab="action">
        <i class="fas fa-sword"></i> Action
      </a>
      <a class="item" data-tab="damage">
        <i class="fas fa-burst"></i> Damage
      </a>
      <a class="item" data-tab="custom">
        <i class="fas fa-dice"></i> Custom
      </a>
    </nav>
    <section class="tab active" data-tab="action" data-group="rdf-tabs">
      ${actionContent}
    </section>
    <section class="tab" data-tab="damage" data-group="rdf-tabs">
      ${damageContent}
    </section>
    <section class="tab" data-tab="custom" data-group="rdf-tabs">
      ${customContent}
    </section>
  `;

  const dialog = new Dialog({
    title: "Real Dice Foundry",
    content,
    buttons: {
      capture: {
        label: '<i class="fas fa-camera"></i> Capture',
        callback: async (html) => {
          const activeTab = html[0].querySelector(".tab.active");
          const tabName = activeTab?.dataset?.tab;

          if (tabName === "custom") {
            const rollRequest = _parseRollBuilder(html);
            if (!rollRequest.length) {
              ui.notifications.warn("Please add at least one die to roll.");
              return;
            }
            await _executeRealRoll(rollRequest);

          } else if (tabName === "action") {
            await _executeActionRoll(html[0], actor);

          } else if (tabName === "damage") {
            await _executeDamageRoll(html[0], actor);
          }
        }
      },
      cancel: { label: "Cancel" }
    },
    default: "capture",
    classes: ["real-dice-foundry", "dice-builder-dialog"]
  }, {
    resizable: true,
    width: 500,
    height: 400
  });


  dialog.render(true);

  // Bind tabs after a short delay to ensure DOM is ready
  setTimeout(() => {
    // Find dialog by title since v13 ignores custom classes
    const dialogElement = [...document.querySelectorAll(".app.dialog")]
      .find(el => el.querySelector(".window-title")?.textContent === "Real Dice Foundry");

    if (!dialogElement) {
      console.warn("RDF | Could not find dialog element for tab binding");
      return;
    }

    console.log("RDF | Found dialog, binding tabs");

    const tabLinks = dialogElement.querySelectorAll(".tabs .item");
    const tabSections = dialogElement.querySelectorAll("section.tab");

    console.log("RDF | Tab links found:", tabLinks.length);
    console.log("RDF | Tab sections found:", tabSections.length);

    tabLinks.forEach(link => {
      link.addEventListener("click", () => {
        const targetTab = link.dataset.tab;
        console.log("RDF | Tab clicked:", targetTab);

        tabLinks.forEach(l => l.classList.remove("active"));
        tabSections.forEach(s => s.classList.remove("active"));

        link.classList.add("active");
        const section = dialogElement.querySelector(`section[data-tab="${targetTab}"]`);
        if (section) section.classList.add("active");
      });
    });
  }, 100);
}

// ---------------------------------------------------------------------------
// Action Tab — attack rolls, skill checks, saves
// ---------------------------------------------------------------------------

async function _executeActionRoll(html, actor) {
  if (!actor) {
    ui.notifications.warn("Please select a token before using the Action tab.");
    return;
  }

  const actionType = html.querySelector("#rdf-action-type")?.value;
  if (!actionType) return;

  let modifier = 0;
  let label = "";
  let breakdown = "";
  let expertiseNotes = [];
  let flatCheckCondition = null;
  let selectedStrike = null;
  let variantIndex = 0;
  let mapLabel = null;

  if (actionType === "strike") {
    const strikeSlug = html.querySelector("#rdf-strike-select")?.value;
    variantIndex = parseInt(html.querySelector("#rdf-variant-select")?.value ?? "0");
    flatCheckCondition = html.querySelector("#rdf-flat-check")?.value || null;

    const strikes = getStrikes(actor);
    selectedStrike = strikes.find(s => s.slug === strikeSlug);
    if (!selectedStrike) return;

    const variants = getStrikeVariants(selectedStrike);
    const variant = variants[variantIndex];
    modifier = variant?.modifier ?? selectedStrike.totalModifier;
    label = `${selectedStrike.label} (${variant?.label ?? "Attack"})`;
    breakdown = selectedStrike.breakdown;
    expertiseNotes = getExpertiseNotes(actor, selectedStrike);
    mapLabel = variantIndex > 0 ? variant?.label : null;

  } else if (actionType === "skill") {
    const skillSlug = html.querySelector("#rdf-skill-select")?.value;
    const skills = getSkills(actor);
    const skill = skills.find(s => s.slug === skillSlug);
    if (!skill) return;
    modifier = skill.totalModifier;
    label = `${skill.label} Check`;
    breakdown = `${skill.rankLabel} ${modifier >= 0 ? "+" : ""}${modifier}`;

  } else if (actionType === "save") {
    const saveSlug = html.querySelector("#rdf-save-select")?.value;
    const saves = getSaves(actor);
    const save = saves.find(s => s.slug === saveSlug);
    if (!save) return;
    modifier = save.totalModifier;
    label = `${save.label} Save`;
    breakdown = `${save.rankLabel} ${modifier >= 0 ? "+" : ""}${modifier}`;
  }

  // Handle flat check first if needed
  if (flatCheckCondition) {
    const flatRequest = [{
      formula: "1d20",
      count: 1,
      dX: 20,
      damage_type: "Flat Check"
    }];

    ui.notifications.info(`Flat check required (${flatCheckCondition}, DC ${FLAT_CHECK_DCS[flatCheckCondition]}). Roll your d20.`);
    const flatOutcome = await RealDiceDialog.open(flatRequest);
    if (!flatOutcome) return;

    const flatRoll = Object.values(flatOutcome.results)[0]?.values?.[0];
    const flatResult = evaluateFlatCheck(flatRoll, flatCheckCondition);

    await _postFlatCheckToChat(flatResult, flatRoll, flatCheckCondition, flatOutcome.capturedFrame);
    if (!flatResult.success) return;
  }

  // Check if attacker's status makes target off-guard
  const attackerStatus = getAttackerOffGuardBonus(actor);

  // Check manual off-guard checkbox
  const manualOffGuard = html.querySelector("#rdf-off-guard-toggle")?.checked ?? false;

  // Either condition triggers off-guard
  const isOffGuard = attackerStatus.offGuard || manualOffGuard;
  const offGuardReason = attackerStatus.reason ?? (manualOffGuard ? "Off-Guard (Manual)" : null);

  // Get target with effective AC
  const targetToken = game.user.targets?.first();
  const targetActor = targetToken?.actor ?? null;
  const { ac: effectiveAC, offGuardApplied } = getEffectiveTargetAC(targetActor, isOffGuard);

  // Roll the d20
  const rollRequest = [{
    formula: "1d20",
    count: 1,
    dX: 20,
    damage_type: actionType
  }];

  const outcome = await RealDiceDialog.open(rollRequest);
  if (!outcome) return;

  const dieResult = Object.values(outcome.results)[0]?.values?.[0];
  if (dieResult === undefined) return;

  // Evaluate attack against effective AC (silent — not shown to user)
  const attackResult = actionType === "strike" && effectiveAC !== null
    ? evaluateAttackRoll(dieResult, modifier, null, effectiveAC)
    : null;

  await _postActionResultToChat({
    label,
    breakdown,
    dieResult,
    modifier,
    total: dieResult + modifier,
    attackResult,
    expertiseNotes,
    mapLabel,
    offGuardReason: offGuardApplied ? offGuardReason : null,
    capturedFrame: outcome.capturedFrame
  });
}

// ---------------------------------------------------------------------------
// Damage Tab
// ---------------------------------------------------------------------------

async function _executeDamageRoll(html, actor) {
  if (!actor) {
    ui.notifications.warn("Please select a token before using the Damage tab.");
    return;
  }

  const strikeSlug = html.querySelector("#rdf-damage-strike-select")?.value;
  const isCritical = html.querySelector("#rdf-critical-toggle")?.checked ?? false;

  const strikes = getStrikes(actor);
  const strike = strikes.find(s => s.slug === strikeSlug);
  if (!strike) return;

  const dmg = getDamageSummary(actor, strike, isCritical);

  // Convert die size string "d10" to number 10
  const dX = parseInt(dmg.dieSize.replace("d", ""));

  const rollRequest = [{
    formula: dmg.formula,
    count: dmg.diceCount,
    dX,
    damage_type: dmg.damageType
  }];

  const outcome = await RealDiceDialog.open(rollRequest);
  if (!outcome) return;

  const values = Object.values(outcome.results)[0]?.values ?? [];
  const diceTotal = values.reduce((a, b) => a + b, 0);
  const grandTotal = diceTotal + dmg.flatMod;

  await _postDamageResultToChat({
    strike,
    dmg,
    isCritical,
    values,
    diceTotal,
    grandTotal,
    capturedFrame: outcome.capturedFrame
  });
}

// ---------------------------------------------------------------------------
// Chat posting functions
// ---------------------------------------------------------------------------

async function _postFlatCheckToChat(flatResult, roll, condition, capturedFrame) {
  const imageHtml = capturedFrame
    ? `<div class="rdf-chat-image"><img src="${capturedFrame}" alt="Flat check" /></div>`
    : "";

  const dc = FLAT_CHECK_DCS[condition];

  const content = `
    <div class="rdf-chat-card ${flatResult.success ? "rdf-success" : "rdf-failure"}">
      <div class="rdf-chat-header">
        <i class="fas fa-dice-d20"></i>
        <span>Flat Check — ${condition.charAt(0).toUpperCase() + condition.slice(1)} (DC ${dc})</span>
      </div>
      ${imageHtml}
      <div class="rdf-chat-body">
        <div class="rdf-chat-result">
          <span class="rdf-chat-formula">Rolled</span>
          <span class="rdf-chat-sep"></span>
          <span class="rdf-chat-values"><strong>${roll}</strong> vs DC ${dc}</span>
        </div>
        <div class="rdf-chat-outcome-row ${flatResult.success ? "rdf-hit" : "rdf-miss"}">
          <i class="fas ${flatResult.success ? "fa-check" : "fa-times"}"></i>
          ${flatResult.label}
        </div>
      </div>
    </div>`;

  await ChatMessage.create({
    user: game.user.id,
    speaker: ChatMessage.getSpeaker(),
    content,
    sound: CONFIG.sounds.dice
  });
}
async function _postActionResultToChat({ label, breakdown, dieResult, modifier, total, attackResult, expertiseNotes, mapLabel, offGuardReason, capturedFrame }) {
  const imageHtml = capturedFrame
    ? `<div class="rdf-chat-image"><img src="${capturedFrame}" alt="Captured roll" /></div>`
    : "";

  const modStr = modifier >= 0 ? `+${modifier}` : `${modifier}`;
  
  const outcomeClass = attackResult?.degreeOfSuccess
    ? `rdf-${attackResult.degreeOfSuccess}`
    : "";

  const outcomeHtml = attackResult?.label
    ? `<span class="rdf-result-outcome ${outcomeClass}">${attackResult.label}</span>`
    : "";

  const notesHtml = expertiseNotes.length
    ? `<div class="rdf-expertise-notes">
        ${expertiseNotes.map(n => `<div class="rdf-note"><i class="fas fa-star"></i> ${n}</div>`).join("")}
       </div>`
    : "";

  // MAP line — only shown for 2nd and 3rd attacks
  const mapHtml = mapLabel
    ? `<div class="rdf-chat-breakdown">
         <i class="fas fa-arrow-right-arrow-left"></i> ${mapLabel}
       </div>`
    : "";

  const offGuardHtml = offGuardReason
    ? `<div class="rdf-chat-breakdown">
          <i class="fas fa-eye-slash"></i> Off-Guard applied: ${offGuardReason}
        </div>`
    : "";

  const content = `
    <div class="rdf-chat-card">
      <div class="rdf-chat-header">
        <i class="fas fa-dice-d20"></i>
        <span>${label}</span>
      </div>
      ${imageHtml}
      <div class="rdf-chat-body">
        <div class="rdf-chat-result">
          <span class="rdf-chat-formula">${dieResult} ${modStr}</span>
          <span class="rdf-chat-sep">=</span>
          <span class="rdf-chat-values"><strong>${total}</strong></span>
          ${outcomeHtml}
        </div>
        <div class="rdf-chat-breakdown">${breakdown}</div>
        ${mapHtml}
        ${offGuardHtml}
        ${notesHtml}
      </div>
    </div>`;

  await ChatMessage.create({
    user: game.user.id,
    speaker: ChatMessage.getSpeaker(),
    content,
    sound: CONFIG.sounds.dice
  });
}

async function _postDamageResultToChat({ strike, dmg, isCritical, values, diceTotal, grandTotal, capturedFrame }) {
  const imageHtml = capturedFrame
    ? `<div class="rdf-chat-image"><img src="${capturedFrame}" alt="Captured roll" /></div>`
    : "";

  const flatStr = dmg.flatMod > 0 ? ` + ${dmg.flatMod}` : dmg.flatMod < 0 ? ` - ${Math.abs(dmg.flatMod)}` : "";
  const breakdownStr = dmg.flatBreakdown.length
    ? `(${dmg.flatBreakdown.join(", ")})`
    : "";

  const content = `
    <div class="rdf-chat-card">
      <div class="rdf-chat-header">
        <i class="fas fa-burst"></i>
        <span>${strike.label} Damage${isCritical ? " <em class='rdf-crit'>Critical!</em>" : ""}</span>
      </div>
      ${imageHtml}
      <div class="rdf-chat-body">
        <div class="rdf-chat-result">
          <span class="rdf-chat-formula">${dmg.formula}</span>
          <span class="rdf-chat-sep">→</span>
          <span class="rdf-chat-values">
            [${values.join(" + ")}]${flatStr} = <strong>${grandTotal}</strong>
          </span>
          <span class="rdf-chat-type">${dmg.damageType}</span>
        </div>
        ${breakdownStr ? `<div class="rdf-chat-breakdown">${breakdownStr}</div>` : ""}
      </div>
    </div>`;

  await ChatMessage.create({
    user: game.user.id,
    speaker: ChatMessage.getSpeaker(),
    content,
    sound: CONFIG.sounds.dice
  });
}

// ---------------------------------------------------------------------------
// Custom Tab helpers (unchanged)
// ---------------------------------------------------------------------------

function _parseRollBuilder(html) {
  const rows = html.find(".rdf-dice-row");
  const rollRequest = [];

  rows.each(function() {
    const row = $(this);
    const count = parseInt(row.find(".rdf-count").val()) || 0;
    const dX = parseInt(row.find(".rdf-dx").val()) || 0;
    const damage_type = row.find(".rdf-damage-type").val() || "Untyped";

    if (count > 0 && dX > 0) {
      rollRequest.push({
        formula: `${count}d${dX}`,
        count,
        dX,
        damage_type
      });
    }
  });

  return rollRequest;
}

async function _executeRealRoll(rollRequest) {
  const outcome = await RealDiceDialog.open(rollRequest);
  if (!outcome) return;
  await _postResultsToChat(
    rollRequest,
    outcome.results,
    outcome.capturedFrame,
    outcome.detectionSources ?? {}
  );
}

async function _postResultsToChat(rollRequest, results, capturedFrame, detectionSources = {}) {
  const lines = Object.entries(results).map(([key, data]) => {
    const entry = rollRequest[parseInt(key)];
    const total = data.values.reduce((a, b) => a + b, 0);
    const valStr = data.values.length > 1
      ? `[${data.values.join(" + ")}] = <strong>${total}</strong>`
      : `<strong>${total}</strong>`;
    const isRandom = detectionSources[key] === "random";
    const sourceNote = isRandom
      ? `<span class="rdf-chat-fallback" title="Not detected — randomly generated"> ⚄</span>`
      : "";
    return `
      <div class="rdf-chat-result">
        <span class="rdf-chat-formula">${entry?.formula ?? key}</span>
        <span class="rdf-chat-sep">→</span>
        <span class="rdf-chat-values">${valStr}${sourceNote}</span>
        <span class="rdf-chat-type">${data.damage_type}</span>
      </div>`;
  }).join("");

  const imageHtml = capturedFrame
    ? `<div class="rdf-chat-image">
         <img src="${capturedFrame}" alt="Captured dice roll" />
       </div>`
    : "";

  const hasRandomFallback = Object.values(detectionSources).some(s => s === "random");
  const fallbackNote = hasRandomFallback
    ? `<div class="rdf-chat-breakdown">⚄ Some dice were not detected and used random values</div>`
    : "";

  const content = `
    <div class="rdf-chat-card">
      <div class="rdf-chat-header">
        <i class="fas fa-camera"></i>
        <span>${game.i18n.localize("RDF.ChatLabel")}</span>
      </div>
      ${imageHtml}
      <div class="rdf-chat-body">
        ${lines}
        ${fallbackNote}
      </div>
    </div>`;

  await ChatMessage.create({
    user: game.user.id,
    speaker: ChatMessage.getSpeaker(),
    content,
    type: CONST.CHAT_MESSAGE_TYPES?.ROLL ?? 5,
    sound: CONFIG.sounds.dice
  });
}