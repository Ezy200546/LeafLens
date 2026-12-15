import type { DiseaseKey, ReportStatus } from './types';

export const pct = (x: number) => `${Math.round(x * 100)}%`;

export function dateTime(epochSeconds: number | null | undefined): string {
  if (!epochSeconds) return '';
  const d = new Date(epochSeconds * 1000);
  const m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][d.getMonth()];
  const hh = String(d.getHours()).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  return `${d.getDate()} ${m} ${d.getFullYear()}, ${hh}:${mm}`;
}

export const STAGES: [string, string][] = [
  ['nursery', 'Nursery'], ['transplanting', 'Transplanting'], ['tillering', 'Tillering'],
  ['panicle_initiation', 'Panicle initiation'], ['flowering', 'Flowering'], ['grain_filling', 'Grain filling'],
  ['ripening', 'Ripening'], ['harvested', 'Harvested'],
];

export const stageLabel = (k: string | null | undefined) => STAGES.find(([key]) => key === k)?.[1] ?? '';

export const STATUS_TEXT: Record<ReportStatus, string> = {
  ai_result: 'AI result',
  awaiting_agronomist: 'Waiting for an agronomist',
  in_review: 'Agronomist is reviewing',
  agronomist_answered: 'Agronomist answered',
};

export const REASON_TEXT: Record<string, string> = {
  low_confidence: 'The model was not sure',
  farmer_requested: 'Requested by the farmer',
  farmer_disagreed: 'The farmer disagreed with the result',
};

export const DISEASES: [DiseaseKey, string][] = [
  ['healthy', 'Healthy'], ['blast', 'Rice blast'], ['brown_spot', 'Brown spot'],
  ['bacterial_blight', 'Bacterial leaf blight'],
];

/** Plain-language confidence band shown next to the percentage. */
export function confidenceBand(c: number): 'high' | 'medium' | 'low' {
  return c >= 0.85 ? 'high' : c >= 0.7 ? 'medium' : 'low';
}

/** What the app should tell the user when the backend refuses a scan. */
export function scanProblem(status: number, code: string | null, extra: Record<string, unknown>, message: string): string {
  if (code === 'model_unavailable') {
    const missing = Array.isArray(extra.missing) ? (extra.missing as string[]).join(' ') : '';
    return `Disease detection is not available yet because the trained model is not installed on the server. ${missing}`.trim();
  }
  if (code === 'bad_image' && Array.isArray(extra.issues)) {
    return `${message}\n\n${(extra.issues as string[]).map((s) => `• ${s}`).join('\n')}`;
  }
  return message;
}
