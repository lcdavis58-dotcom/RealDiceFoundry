/**
 * pf2e.js
 * All PF2e system data reading and calculation logic.
 * Reads from actor/item data structures and returns
 * plain objects that the rest of the module can use
 * without needing to know PF2e internals.
 */

const PROFICIENCY_LABELS = ["Untrained", "Trained", "Expert", "Master", "Legendary"];

// ─────────────────────────────────────────────
// Actor helpers
// ─────────────────────────────────────────────

/**
 * Get the currently controlled token's actor.
 * Returns null if no token is selected or token has no actor.
 */
export function getSelectedActor() {
  return canvas.tokens?.controlled?.[0]?.actor ?? null;
}

/**
 * Get all strike actions from an actor.
 * @param {Actor} actor
 * @returns {Array}
 */
export function getStrikes(actor) {
  return actor?.system?.actions?.filter(a => a.type === "strike") ?? [];
}

/**
 * Get all skills from an actor as a sorted array.
 * @param {Actor} actor
 * @returns {Array<{slug, label, totalModifier, rank}>}
 */
export function getSkills(actor) {
  if (!actor?.skills) return [];
  return Object.values(actor.skills)
    .map(skill => ({
      slug: skill.slug,
      label: skill.label,
      totalModifier: skill.mod,
      rank: skill.rank,
      rankLabel: PROFICIENCY_LABELS[skill.rank] ?? "Untrained"
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/**
 * Get saving throws from an actor.
 * @param {Actor} actor
 * @returns {Array<{slug, label, totalModifier, rank}>}
 */
export function getSaves(actor) {
  if (!actor?.saves) return [];
  return Object.values(actor.saves).map(save => ({
    slug: save.slug,
    label: save.label,
    totalModifier: save.mod,
    rank: save.rank,
    rankLabel: PROFICIENCY_LABELS[save.rank] ?? "Untrained"
  }));
}

// ─────────────────────────────────────────────
// Strike / weapon helpers
// ─────────────────────────────────────────────

/**
 * Get proficiency rank for a specific weapon.
 * @param {Actor} actor
 * @param {Item} weapon
 * @returns {number} 0-4
 */
export function getWeaponProficiencyRank(actor, weapon) {
  const category = weapon?.system?.category ?? "simple";
  return actor?.system?.proficiencies?.attacks?.[category]?.rank ?? 0;
}

/**
 * Get attack variants for a strike (1st attack, MAP -5, MAP -10 etc).
 * @param {Object} strike - from actor.system.actions
 * @returns {Array<{index, label, modifier}>}
 */
export function getStrikeVariants(strike) {
  return (strike.variants ?? []).map((v, i) => ({
    index: i,
    label: v.label,
    // Parse the modifier out of labels like "+10", "+5 (MAP -5)"
    modifier: parseInt(v.label)
  }));
}

/**
 * Calculate total damage dice count including striking rune.
 * @param {Item} weapon
 * @returns {number}
 */
export function getDamageDiceCount(weapon) {
  const base = weapon?.system?.damage?.dice ?? 1;
  const striking = weapon?.system?.runes?.striking ?? 0;
  return base + striking;
}

/**
 * Calculate the flat damage modifier and its breakdown.
 * Handles melee (full STR), propulsive (half STR), thrown (full STR),
 * ranged (no STR), and potency rune bonus.
 * @param {Actor} actor
 * @param {Item} weapon
 * @returns {{ mod: number, breakdown: string[] }}
 */
export function getDamageFlatModifier(actor, weapon) {
  const traits = weapon?.system?.traits?.value ?? [];
  const range = weapon?.system?.range;
  const str = actor?.system?.abilities?.str?.mod ?? 0;
  const potency = weapon?.system?.runes?.potency ?? 0;

  let mod = 0;
  const breakdown = [];

  const isRanged = range !== null && range !== undefined;
  const isPropulsive = traits.includes("propulsive");
  const isThrown = traits.includes("thrown");

  if (isPropulsive) {
    // Propulsive: positive STR adds half (rounded down), negative STR applies fully
    if (str > 0) {
      const half = Math.floor(str / 2);
      if (half !== 0) {
        mod += half;
        breakdown.push(`Propulsive +${half}`);
      }
    } else if (str < 0) {
      mod += str;
      breakdown.push(`STR ${str}`);
    }
  } else if (!isRanged || isThrown) {
    // Melee or thrown: full STR
    if (str !== 0) {
      mod += str;
      breakdown.push(`STR ${str > 0 ? "+" : ""}${str}`);
    }
  }
  // Pure ranged (not thrown, not propulsive): no STR modifier

  if (potency > 0) {
    mod += potency;
    breakdown.push(`Potency +${potency}`);
  }

  return { mod, breakdown };
}

/**
 * Get the full damage summary for a strike.
 * Returns everything needed to display and roll damage.
 * @param {Actor} actor
 * @param {Object} strike - from actor.system.actions
 * @param {boolean} isCritical
 * @returns {{
 *   diceCount: number,
 *   dieSize: string,
 *   damageType: string,
 *   flatMod: number,
 *   flatBreakdown: string[],
 *   formula: string,
 *   critFormula: string
 * }}
 */
export function getDamageSummary(actor, strike, isCritical = false) {
  const weapon = strike.item;
  const baseDice = weapon?.system?.damage?.dice ?? 1;
  const striking = weapon?.system?.runes?.striking ?? 0;
  const dieSize = weapon?.system?.damage?.die ?? "d6";
  const damageType = weapon?.system?.damage?.damageType ?? "untyped";

  const diceCount = baseDice + striking;
  const critDiceCount = diceCount * 2; // only dice double on crit

  const { mod, breakdown } = getDamageFlatModifier(actor, weapon);

  const modStr = mod > 0 ? ` + ${mod}` : mod < 0 ? ` - ${Math.abs(mod)}` : "";
  const formula = `${diceCount}${dieSize}${modStr}`;
  const critFormula = `${critDiceCount}${dieSize}${modStr}`; // flat mod stays the same

  return {
    diceCount: isCritical ? critDiceCount : diceCount,
    dieSize,
    damageType,
    flatMod: mod,
    flatBreakdown: breakdown,
    formula: isCritical ? critFormula : formula
  };
}

// ─────────────────────────────────────────────
// Expertise and critical specialization
// ─────────────────────────────────────────────

/**
 * Critical specialization effects by weapon group.
 * These trigger on a critical hit when the character has
 * Expert+ proficiency with the weapon.
 */
const CRITICAL_SPECIALIZATION = {
  axe:        "Sweep through, targeting a second creature adjacent to the first (same attack bonus, no MAP).",
  bomb:       "Increase the splash radius by 5 feet.",
  bow:        "The target is pinned if it fails a DC 15 Reflex save.",
  brawling:   "The target is flat-footed until the start of your next turn.",
  club:       "Push the target 10 feet away.",
  dart:       "Embed the dart, dealing 1d6 persistent bleed damage.",
  flail:      "The target is knocked prone.",
  hammer:     "The target is knocked prone.",
  knife:      "The target takes 1d6 persistent bleed damage.",
  pick:       "The weapon is particularly effective, dealing an extra 2 damage per weapon damage die.",
  polearm:    "The target is moved 5 feet in a direction of your choice.",
  shield:     "Push the target 5 feet away.",
  sling:      "The target is stunned 1.",
  spear:      "The weapon pierces deeply, dealing 1 extra die of damage.",
  sword:      "The target is made flat-footed until the start of your next turn.",
};

/**
 * Get expertise-related notes for a strike.
 * Returns notes to display in chat about weapon specialization
 * and critical specialization effects.
 * @param {Actor} actor
 * @param {Object} strike
 * @returns {string[]}
 */
export function getExpertiseNotes(actor, strike) {
  const weapon = strike.item;
  const rank = getWeaponProficiencyRank(actor, weapon);
  const group = weapon?.system?.group;
  const notes = [];

  if (rank >= 2) {
    notes.push(`Weapon Specialization: add bonus damage based on your class.`);
  }
  if (rank >= 3) {
    notes.push(`Greater Weapon Specialization: doubled weapon specialization bonus.`);
  }
  if (rank >= 2 && group && CRITICAL_SPECIALIZATION[group]) {
    notes.push(`Critical Specialization (${group}): ${CRITICAL_SPECIALIZATION[group]}`);
  }

  return notes;
}

// ─────────────────────────────────────────────
// Flat checks (hidden / concealed)
// ─────────────────────────────────────────────

export const FLAT_CHECK_DCS = {
  concealed: 5,
  hidden: 11
};

/**
 * Evaluate a flat check result.
 * @param {number} roll - the d20 result (no modifiers)
 * @param {"concealed"|"hidden"} condition
 * @returns {{ success: boolean, dc: number, label: string }}
 */
export function evaluateFlatCheck(roll, condition) {
  const dc = FLAT_CHECK_DCS[condition];
  const success = roll >= dc;
  return {
    success,
    dc,
    label: success ? "Flat Check Passed" : "Flat Check Failed — Attack Cancelled"
  };
}

// ─────────────────────────────────────────────
// Attack result evaluation
// ─────────────────────────────────────────────

/**
 * Evaluate an attack roll against a target's AC.
 * AC is read silently — not displayed to the user.
 * @param {number} dieResult - raw d20 result
 * @param {number} modifier - total attack modifier
 * @param {Actor} targetActor - the target (optional)
 * @returns {{ total, degreeOfSuccess, label } | null}
 */
export function evaluateAttackRoll(dieResult, modifier, targetActor = null, overrideAC = null) {
  const total = dieResult + modifier;
  const ac = overrideAC ?? targetActor?.system?.attributes?.ac?.value ?? null;

  let degreeOfSuccess = null;
  let label = null;

  if (ac !== null) {
    const isNat20 = dieResult === 20;
    const isNat1 = dieResult === 1;

    if (total >= ac + 10 || (isNat20 && total >= ac)) {
      degreeOfSuccess = "critical-success";
      label = "Critical Hit!";
    } else if (total >= ac || (isNat20 && total >= ac - 10)) {
      degreeOfSuccess = "success";
      label = "Hit";
    } else if (total < ac - 10 || (isNat1 && total < ac)) {
      degreeOfSuccess = "critical-failure";
      label = "Critical Miss";
    } else {
      degreeOfSuccess = "failure";
      label = "Miss";
    }
  }

  return { total, degreeOfSuccess, label, ac };
}

/**
 * Check if the attacker has invisible or hidden status,
 * which makes all targets off-guard to them.
 * @param {Actor} actor
 * @returns {{ offGuard: boolean, reason: string|null }}
 */
export function getAttackerOffGuardBonus(actor) {
  const hasCondition = (slug) => {
    try {
      return (actor?.conditions?.bySlug(slug)?.length ?? 0) > 0;
    } catch {
      return false;
    }
  };

  const isInvisible = hasCondition("invisible");
  const isHidden = hasCondition("hidden");

  if (isInvisible) {
    return { offGuard: true, reason: "Attacker is Invisible" };
  }
  if (isHidden) {
    return { offGuard: true, reason: "Attacker is Hidden" };
  }
  return { offGuard: false, reason: null };
}

/**
 * Calculate the effective AC of a target, accounting for
 * situational off-guard conditions not tracked globally.
 * @param {Actor} targetActor
 * @param {boolean} isOffGuard - manually asserted or from attacker status
 * @returns {{ ac: number|null, offGuardApplied: boolean }}
 */
export function getEffectiveTargetAC(targetActor, isOffGuard) {
  const baseAC = targetActor?.system?.attributes?.ac?.value ?? null;
  if (baseAC === null) return { ac: null, offGuardApplied: false };

  // Off-guard reduces AC by 2
  const ac = isOffGuard ? baseAC - 2 : baseAC;
  return { ac, offGuardApplied: isOffGuard };
}