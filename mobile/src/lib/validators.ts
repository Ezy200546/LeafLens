// Quick checks done on the phone before sending a form. The server repeats every check (it is the authority).

export const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
export const PHONE_RE = /^\+?\d{7,15}$/;

export type Errors = Record<string, string>;

export function validateLogin(v: { email: string; password: string }): Errors {
  const e: Errors = {};
  if (!EMAIL_RE.test(v.email.trim())) e.email = 'Enter a valid email address.';
  if (!v.password) e.password = 'Enter your password.';
  return e;
}

export function validateAccount(v: {
  name: string; email: string; password: string; confirm: string; phone: string; district: string;
}): Errors {
  const e: Errors = {};
  if (v.name.trim().length < 2) e.name = 'Enter your full name.';
  if (!EMAIL_RE.test(v.email.trim())) e.email = 'Enter a valid email address.';
  if (v.password.length < 8) e.password = 'Use at least 8 characters.';
  if (v.confirm !== v.password) e.confirm = 'Passwords do not match.';
  if (!PHONE_RE.test(v.phone.replace(/[\s-]/g, ''))) e.phone = 'Enter a phone number with 7 to 15 digits.';
  if (!v.district) e.district = 'Choose your district.';
  return e;
}

export function validateAgronomist(v: {
  qualification: string; institution: string; experience_years: string; bio: string; hasDocument: boolean;
}): Errors {
  const e: Errors = {};
  if (v.qualification.trim().length < 2) e.qualification = 'Enter your agricultural qualification.';
  if (v.institution.trim().length < 2) e.institution = 'Enter your institution or university.';
  const y = Number(v.experience_years);
  if (!/^\d+$/.test(v.experience_years.trim()) || y > 70) e.experience_years = 'Enter whole years, 0 to 70.';
  if (v.bio.trim().length < 20) e.bio = 'Describe your work in at least 20 characters.';
  if (!v.hasDocument) e.document = 'Attach a qualification document (PDF or image).';
  return e;
}

export function validatePlot(v: { name: string; area: string; planting_date: string }): Errors {
  const e: Errors = {};
  if (!v.name.trim()) e.name = 'Give the plot a name.';
  const a = Number(v.area);
  if (!v.area.trim() || !Number.isFinite(a) || a <= 0) e.area = 'Enter the area in hectares, e.g. 0.5.';
  if (v.planting_date.trim()) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v.planting_date.trim());
    const d = m ? new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])) : null;
    if (!m || !d || d.getUTCMonth() !== +m[2] - 1) e.planting_date = 'Use the format YYYY-MM-DD.';
  }
  return e;
}

export const hasErrors = (e: Errors) => Object.keys(e).length > 0;
