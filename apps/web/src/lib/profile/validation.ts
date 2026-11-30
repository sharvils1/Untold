/** Client-side mirror of the API rules, for immediate feedback. The API remains the authority. */
export const NAME_MAX = 40;
export const INTRO_MAX = 280;
export const INTERESTS_MAX = 12;

const CONTROL = /[\u0000-\u001f\u007f-\u009f]/;
const SPOOFING = /[\u00a0\u1680\u2000-\u200f\u2028-\u202f\u205f-\u206f\u3000\ufeff]/;

export function validateName(raw: string): string | null {
  const v = raw.trim();
  if (!v) return "Tell the mirror what to call you.";
  if (v.length > NAME_MAX) return `Keep it to ${NAME_MAX} characters or fewer.`;
  if (CONTROL.test(v) || SPOOFING.test(v)) return "That name contains characters we cannot accept.";
  return null;
}

export function validateIntro(raw: string): string | null {
  const v = raw.trim();
  if (!v) return null;
  if (v.length > INTRO_MAX) return `Keep it to ${INTRO_MAX} characters or fewer.`;
  if (CONTROL.test(v) || SPOOFING.test(v)) return "Use a single line of plain text.";
  return null;
}
