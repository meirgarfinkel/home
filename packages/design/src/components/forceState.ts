// SPDX-License-Identifier: Apache-2.0
// Shows a state without a pointer or keyboard (the style page and screenshot tests). Each component's CSS
// matches the is-* class wherever it matches React Aria's data-* attribute.
export type ForcedState = "hovered" | "pressed" | "focus-visible" | "disabled";

export function forceStateClass(state?: ForcedState): string {
  return state ? `is-${state}` : "";
}

export function classes(...names: (string | false | undefined)[]): string {
  return names.filter(Boolean).join(" ");
}
