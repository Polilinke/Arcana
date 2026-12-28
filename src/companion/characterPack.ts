import mascotPack from "@kugutu/schema/examples/mascot.charpack.json";
import type { CharPack } from "@kugutu/schema";

const extraExpressions = [
  { id: "curious", poses: [
    { slot: "brow.l", rotate: -13, translateY: -5 },
    { slot: "brow.r", rotate: 4, translateY: -3 },
    { slot: "eye.l", scaleY: 0.12 }, { slot: "eye.r", scaleY: 0.12 },
    { slot: "head", rotate: -5 }, { slot: "mouth", scaleX: 0.08, scaleY: 0.12 },
  ] },
  { id: "confused", poses: [
    { slot: "brow.l", rotate: -16, translateY: -2 },
    { slot: "brow.r", rotate: 12, translateY: 2 },
    { slot: "eye.l", scaleY: -0.08 }, { slot: "eye.r", scaleY: 0.1 },
    { slot: "head", rotate: 7 }, { slot: "mouth", scaleX: -0.1, translateY: 1 },
  ] },
  { id: "concerned", poses: [
    { slot: "brow.l", rotate: -12, translateY: 2 },
    { slot: "brow.r", rotate: 12, translateY: 2 },
    { slot: "eye.l", scaleY: -0.12 }, { slot: "eye.r", scaleY: -0.12 },
    { slot: "mouth", scaleX: -0.1, translateY: 2 },
    { slot: "head", rotate: 4, translateY: 2 },
  ] },
  { id: "proud", poses: [
    { slot: "brow.l", rotate: -5, translateY: -3 },
    { slot: "brow.r", rotate: 5, translateY: -3 },
    { slot: "eye.l", scaleY: -0.3 }, { slot: "eye.r", scaleY: -0.3 },
    { slot: "head", rotate: -2, translateY: -2 },
    { slot: "upperArm.l", rotate: 12 }, { slot: "upperArm.r", rotate: -12 },
  ] },
  { id: "excited", poses: [
    { slot: "brow.l", translateY: -8 }, { slot: "brow.r", translateY: -8 },
    { slot: "eye.l", scaleY: 0.22 }, { slot: "eye.r", scaleY: 0.22 },
    { slot: "mouth", scaleY: 0.62, scaleX: 0.08 },
    { slot: "upperArm.l", rotate: 36 }, { slot: "upperArm.r", rotate: -36 },
    { slot: "forearm.l", rotate: -24 }, { slot: "forearm.r", rotate: 24 },
  ] },
  { id: "playful", poses: [
    { slot: "brow.l", rotate: -8, translateY: -4 },
    { slot: "brow.r", rotate: 10, translateY: -2 },
    { slot: "eye.l", scaleY: -0.38 }, { slot: "eye.r", scaleY: 0.08 },
    { slot: "mouth", scaleX: 0.22, scaleY: 0.18 },
    { slot: "head", rotate: -6 },
  ] },
  { id: "focused", poses: [
    { slot: "brow.l", rotate: 8, translateY: 2 },
    { slot: "brow.r", rotate: -8, translateY: 2 },
    { slot: "eye.l", scaleY: -0.2 }, { slot: "eye.r", scaleY: -0.2 },
    { slot: "head", rotate: -1 }, { slot: "mouth", scaleX: -0.04 },
  ] },
  { id: "sleepy", poses: [
    { slot: "brow.l", translateY: 4 }, { slot: "brow.r", translateY: 4 },
    { slot: "eye.l", scaleY: -0.62 }, { slot: "eye.r", scaleY: -0.62 },
    { slot: "head", rotate: 7, translateY: 5 },
    { slot: "upperArm.l", rotate: -8 }, { slot: "upperArm.r", rotate: 8 },
  ] },
  { id: "empathetic", poses: [
    { slot: "brow.l", rotate: -10, translateY: 2 },
    { slot: "brow.r", rotate: 10, translateY: 2 },
    { slot: "eye.l", scaleY: -0.18 }, { slot: "eye.r", scaleY: -0.18 },
    { slot: "head", rotate: 5, translateY: 2 },
    { slot: "mouth", scaleX: -0.08, translateY: 1 },
  ] },
  { id: "relieved", poses: [
    { slot: "brow.l", rotate: -4, translateY: -2 },
    { slot: "brow.r", rotate: 4, translateY: -2 },
    { slot: "eye.l", scaleY: -0.5 }, { slot: "eye.r", scaleY: -0.5 },
    { slot: "mouth", scaleX: 0.16, scaleY: 0.12 },
    { slot: "head", rotate: -2 },
  ] },
  { id: "amused", poses: [
    { slot: "brow.l", rotate: -7, translateY: -2 },
    { slot: "brow.r", rotate: 7, translateY: -2 },
    { slot: "eye.l", scaleY: -0.48 }, { slot: "eye.r", scaleY: -0.48 },
    { slot: "mouth", scaleX: 0.25, scaleY: 0.2 },
  ] },
  { id: "determined", poses: [
    { slot: "brow.l", rotate: 16, translateY: 3 },
    { slot: "brow.r", rotate: -16, translateY: 3 },
    { slot: "eye.l", scaleY: -0.08 }, { slot: "eye.r", scaleY: -0.08 },
    { slot: "head", translateY: 1 },
    { slot: "upperArm.l", rotate: 8 }, { slot: "upperArm.r", rotate: -8 },
  ] },
  { id: "skeptical", poses: [
    { slot: "brow.l", rotate: -15, translateY: -3 },
    { slot: "brow.r", rotate: 4, translateY: 1 },
    { slot: "eye.l", scaleY: -0.1 }, { slot: "eye.r", scaleY: -0.3 },
    { slot: "head", rotate: 5 }, { slot: "mouth", scaleX: -0.12 },
  ] },
  { id: "grateful", poses: [
    { slot: "brow.l", rotate: -5, translateY: -2 },
    { slot: "brow.r", rotate: 5, translateY: -2 },
    { slot: "eye.l", scaleY: -0.4 }, { slot: "eye.r", scaleY: -0.4 },
    { slot: "head", rotate: 3, translateY: 2 },
    { slot: "upperArm.l", rotate: 18 }, { slot: "upperArm.r", rotate: -18 },
  ] },
  { id: "calm", poses: [
    { slot: "brow.l", rotate: -2 }, { slot: "brow.r", rotate: 2 },
    { slot: "eye.l", scaleY: -0.12 }, { slot: "eye.r", scaleY: -0.12 },
    { slot: "mouth", scaleX: 0.08, scaleY: 0.05 },
    { slot: "upperArm.l", rotate: 3 }, { slot: "upperArm.r", rotate: -3 },
  ] },
  { id: "neutral", poses: [
    { slot: "brow.l", rotate: 0 }, { slot: "brow.r", rotate: 0 },
    { slot: "eye.l", scaleY: 0 }, { slot: "eye.r", scaleY: 0 },
    { slot: "head", rotate: 0 }, { slot: "mouth", scaleX: 0, scaleY: 0 },
  ] },
  { id: "bored", poses: [
    { slot: "brow.l", translateY: 3 }, { slot: "brow.r", translateY: 3 },
    { slot: "eye.l", scaleY: -0.58 }, { slot: "eye.r", scaleY: -0.58 },
    { slot: "head", rotate: 5, translateY: 4 }, { slot: "mouth", scaleX: -0.14 },
  ] },
  { id: "embarrassed", poses: [
    { slot: "brow.l", rotate: -8, translateY: -3 }, { slot: "brow.r", rotate: 8, translateY: -3 },
    { slot: "eye.l", scaleY: -0.3, translateY: 4 }, { slot: "eye.r", scaleY: -0.3, translateY: 4 },
    { slot: "head", rotate: -7, translateY: 4 }, { slot: "mouth", scaleX: 0.06, scaleY: 0.12 },
  ] },
  { id: "nervous", poses: [
    { slot: "brow.l", rotate: -12, translateY: -2 }, { slot: "brow.r", rotate: 12, translateY: -2 },
    { slot: "eye.l", scaleY: 0.12 }, { slot: "eye.r", scaleY: 0.12 },
    { slot: "head", rotate: 4 }, { slot: "upperArm.l", rotate: -9 }, { slot: "upperArm.r", rotate: 9 },
  ] },
  { id: "confident", poses: [
    { slot: "brow.l", rotate: -7, translateY: -3 }, { slot: "brow.r", rotate: 7, translateY: -3 },
    { slot: "eye.l", scaleY: -0.16 }, { slot: "eye.r", scaleY: -0.16 },
    { slot: "head", rotate: -2 }, { slot: "upperArm.l", rotate: 15 }, { slot: "upperArm.r", rotate: -15 },
  ] },
  { id: "delighted", poses: [
    { slot: "brow.l", translateY: -8 }, { slot: "brow.r", translateY: -8 },
    { slot: "eye.l", scaleY: -0.48 }, { slot: "eye.r", scaleY: -0.48 },
    { slot: "mouth", scaleY: 0.7, scaleX: 0.2 },
    { slot: "upperArm.l", rotate: 42 }, { slot: "upperArm.r", rotate: -42 },
  ] },
  { id: "frustrated", poses: [
    { slot: "brow.l", rotate: 18, translateY: 3 }, { slot: "brow.r", rotate: -18, translateY: 3 },
    { slot: "eye.l", scaleY: -0.2 }, { slot: "eye.r", scaleY: -0.2 },
    { slot: "mouth", scaleX: -0.18, scaleY: 0.08 }, { slot: "head", rotate: -3 },
  ] },
  { id: "thoughtful", poses: [
    { slot: "brow.l", rotate: -10, translateY: -2 }, { slot: "brow.r", rotate: 5, translateY: 1 },
    { slot: "eye.l", translateY: -2, translateX: 3 }, { slot: "eye.r", translateY: -2, translateX: 3 },
    { slot: "head", rotate: 5 }, { slot: "mouth", scaleX: -0.06 },
  ] },
  { id: "suspicious", poses: [
    { slot: "brow.l", rotate: -18, translateY: -2 }, { slot: "brow.r", rotate: 3, translateY: 2 },
    { slot: "eye.l", scaleY: -0.28 }, { slot: "eye.r", scaleY: -0.28 },
    { slot: "head", rotate: 7 }, { slot: "mouth", scaleX: -0.12 },
  ] },
  { id: "triumphant", poses: [
    { slot: "brow.l", translateY: -8 }, { slot: "brow.r", translateY: -8 },
    { slot: "eye.l", scaleY: -0.18 }, { slot: "eye.r", scaleY: -0.18 },
    { slot: "mouth", scaleY: 0.7, scaleX: 0.2 },
    { slot: "upperArm.l", rotate: 55 }, { slot: "upperArm.r", rotate: -55 },
    { slot: "forearm.l", rotate: -35 }, { slot: "forearm.r", rotate: 35 },
  ] },
  { id: "worried", poses: [
    { slot: "brow.l", rotate: -16, translateY: 4 }, { slot: "brow.r", rotate: 16, translateY: 4 },
    { slot: "eye.l", scaleY: -0.12 }, { slot: "eye.r", scaleY: -0.12 },
    { slot: "head", rotate: 3, translateY: 2 }, { slot: "mouth", scaleX: -0.16, translateY: 2 },
  ] },
  { id: "shy", poses: [
    { slot: "brow.l", rotate: -4, translateY: -3 }, { slot: "brow.r", rotate: 4, translateY: -3 },
    { slot: "eye.l", scaleY: -0.38, translateY: 5 }, { slot: "eye.r", scaleY: -0.38, translateY: 5 },
    { slot: "head", rotate: -8, translateY: 5 }, { slot: "mouth", scaleX: 0.12, scaleY: 0.1 },
  ] },
  { id: "uncertain", poses: [
    { slot: "brow.l", rotate: -13, translateY: -3 }, { slot: "brow.r", rotate: 7, translateY: 1 },
    { slot: "eye.l", scaleY: -0.12 }, { slot: "eye.r", scaleY: -0.12 },
    { slot: "head", rotate: 6 }, { slot: "mouth", scaleX: -0.08 },
  ] },
] as unknown as CharPack["bundle"]["expressions"];

const base = mascotPack as unknown as CharPack;

export const ARCANA_COMPANION_PACK = {
  ...base,
  bundle: {
    ...base.bundle,
    character: { ...base.bundle.character, id: "arcana-companion" },
    expressions: [...base.bundle.expressions, ...extraExpressions],
  },
} as CharPack;

export const COMPANION_EMOTIONS = [
  "neutral", "happy", "sad", "angry", "surprised", "curious", "confused",
  "concerned", "proud", "excited", "playful", "focused", "sleepy",
  "empathetic", "relieved", "amused", "determined", "skeptical", "grateful", "calm",
  "bored", "embarrassed", "nervous", "confident", "delighted", "frustrated",
  "thoughtful", "suspicious", "triumphant", "worried", "shy", "uncertain",
] as const;
export type CompanionEmotion = typeof COMPANION_EMOTIONS[number];

export const COMPANION_PRESETS = ["friendly-guide", "genki-mascot", "cool-type", "sleepy-soft"] as const;
export type CompanionPreset = typeof COMPANION_PRESETS[number];

export const COMPANION_PARTS = {
  "hair.front": ["hair-front-bangs", "hair-front-side", "hair-front-spiky", "hair-front-center", "hair-front-none"],
  "hair.back": ["hair-back-bob", "hair-back-long", "hair-back-ponytail", "hair-back-none"],
  eye: ["eye-round", "eye-wide", "eye-sleepy", "eye-sharp", "eye-happy", "eye-sparkle"],
  outfit: ["outfit-tee", "outfit-hoodie", "outfit-collar", "outfit-turtleneck"],
  glasses: ["glasses-none", "glasses-round", "glasses-square", "glasses-sunglasses"],
  "hair.accessory": ["hair-accessory-none", "hair-accessory-ribbon", "hair-accessory-flower", "hair-accessory-hairpin"],
  beard: ["beard-none", "beard-mustache", "beard-goatee", "beard-full"],
} as const;
