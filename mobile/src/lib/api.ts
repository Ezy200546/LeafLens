// API client for the LeafLens FastAPI backend.
// Deliberately free of React Native imports so it can be unit-tested with plain Node (tests/api.test.ts).
import type {
  AgronomistCard, AgronomistDashboard, Application, FarmerDashboard, ModelStatus, PickedFile, Plot,
  QueueItem, Report, Treatment, User,
} from './types';

export class ApiError extends Error {
  status: number;
  code: string | null;
  extra: Record<string, unknown>;
  constructor(status: number, message: string, code: string | null = null, extra: Record<string, unknown> = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.extra = extra;
  }
}

export interface ClientOptions {
  baseUrl: string;
  getToken: () => string | null;
  onUnauthorized?: () => void;
  fetchImpl?: typeof fetch;
}

/** Turn whatever FastAPI sent back into one readable sentence. */
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length) {
    // FastAPI/Pydantic validation error list
    const first = detail[0] as { msg?: string; loc?: unknown[] };
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : '';
    return field ? `${field}: ${first.msg ?? 'invalid value'}` : first.msg ?? 'Invalid request.';
  }
  if (status >= 500) return 'The server had a problem. Please try again.';
  return `Request failed (${status}).`;
}

export function createClient(opts: ClientOptions) {
  const doFetch: typeof fetch = opts.fetchImpl ?? fetch;
  const base = opts.baseUrl.replace(/\/+$/, '');

  async function request<T>(method: string, path: string, body?: unknown, form?: FormData): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    const token = opts.getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    let payload: BodyInit | undefined;
    if (form) {
      payload = form; // fetch sets the multipart boundary itself
    } else if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      payload = JSON.stringify(body);
    }
    let res: Response;
    try {
      res = await doFetch(base + path, { method, headers, body: payload });
    } catch {
      throw new ApiError(0, `Cannot reach the LeafLens server at ${base}. Check the Wi-Fi and that the backend is running.`, 'network');
    }
    let data: unknown = null;
    const text = await res.text();
    if (text) {
      try { data = JSON.parse(text); } catch { data = null; }
    }
    if (!res.ok) {
      const d = (data ?? {}) as Record<string, unknown>;
      const { detail: _d, code, ...extra } = d;
      if (res.status === 401 && token) opts.onUnauthorized?.();
      throw new ApiError(res.status, errorMessage(data, res.status), (code as string) ?? null, extra);
    }
    return data as T;
  }

  const get = <T>(p: string) => request<T>('GET', p);
  const post = <T>(p: string, b?: unknown) => request<T>('POST', p, b ?? {});

  /** Plain React Native file reference -> multipart part. */
  const filePart = (f: PickedFile) => ({ uri: f.uri, name: f.name, type: f.type } as unknown as Blob);

  return {
    baseUrl: base,

    // ---- public ----
    health: () => get<{ status: string }>('/health'),
    districts: () => get<{ districts: string[] }>('/districts').then((r) => r.districts),
    modelStatus: () => get<ModelStatus>('/model/status'),

    // ---- auth ----
    login: (email: string, password: string) =>
      post<{ token: string; user: User }>('/auth/login', { email, password }),
    registerFarmer: (v: {
      name: string; email: string; password: string; phone: string; district: string;
      village?: string; farmer_id_number?: string;
    }) => post<{ token: string; user: User }>('/auth/register/farmer', v),
    registerAgronomist: (v: {
      name: string; email: string; password: string; phone: string; district: string;
      qualification: string; institution: string; experience_years: string; bio: string; document: PickedFile;
    }) => {
      const f = new FormData();
      for (const k of ['name', 'email', 'password', 'phone', 'district', 'qualification', 'institution',
        'experience_years', 'bio'] as const) f.append(k, v[k]);
      f.append('document', filePart(v.document));
      return request<{ status: string; message: string }>('POST', '/auth/register/agronomist', undefined, f);
    },
    me: () => get<{ user: User }>('/me').then((r) => r.user),

    // ---- dashboard / treatments ----
    dashboard: () => get<FarmerDashboard | AgronomistDashboard>('/dashboard'),
    treatments: () => get<{ treatments: Treatment[] }>('/treatments').then((r) => r.treatments),

    // ---- plots ----
    plots: () => get<{ plots: Plot[] }>('/plots').then((r) => r.plots),
    plot: (id: number) => get<Plot>(`/plots/${id}`),
    createPlot: (v: Partial<Plot>) => post<Plot>('/plots', v),
    updatePlot: (id: number, v: Partial<Plot>) => request<Plot>('PATCH', `/plots/${id}`, v),
    deletePlot: (id: number) => request<{ ok: boolean }>('DELETE', `/plots/${id}`),

    // ---- reports (scan + history) ----
    scan: (photo: PickedFile, plotId?: number | null, notes?: string) => {
      const f = new FormData();
      f.append('file', filePart(photo));
      if (plotId != null) f.append('plot_id', String(plotId));
      if (notes) f.append('notes', notes);
      return request<Report>('POST', '/reports', undefined, f);
    },
    reports: (plotId?: number) =>
      get<{ reports: Report[] }>(`/reports${plotId != null ? `?plot_id=${plotId}` : ''}`).then((r) => r.reports),
    report: (id: number) => get<Report>(`/reports/${id}`),
    consult: (id: number, v: { note?: string; agronomist_id?: number | null; disagree?: boolean }) =>
      post<Report>(`/reports/${id}/consult`, v),
    agronomists: () => get<{ agronomists: AgronomistCard[] }>('/agronomists').then((r) => r.agronomists),

    /** Headers + absolute URL for <Image source={{uri, headers}}>: photos are private and need the token. */
    imageSource: (reportId: number) => ({
      uri: `${base}/reports/${reportId}/image`,
      headers: { Authorization: `Bearer ${opts.getToken() ?? ''}` },
    }),

    // ---- agronomist ----
    queue: () => get<{ items: QueueItem[] }>('/agronomist/queue').then((r) => r.items),
    accept: (id: number) => post<Report>(`/reports/${id}/review/accept`),
    decline: (id: number) => post<{ ok: boolean }>(`/reports/${id}/review/decline`),
    reply: (id: number, diagnosis: string, advice: string) =>
      post<Report>(`/reports/${id}/review/reply`, { diagnosis, advice }),

    // ---- admin ----
    applications: (status?: string) =>
      get<{ applications: Application[] }>(`/admin/applications${status ? `?status=${status}` : ''}`)
        .then((r) => r.applications),
    application: (id: number) => get<Application>(`/admin/applications/${id}`),
    approve: (id: number) => post<Application>(`/admin/applications/${id}/approve`),
    reject: (id: number, reason: string) => post<Application>(`/admin/applications/${id}/reject`, { reason }),
    suspend: (id: number, reason: string) => post<Application>(`/admin/agronomists/${id}/suspend`, { reason }),
    reactivate: (id: number) => post<Application>(`/admin/agronomists/${id}/reactivate`),
    documentLink: (id: number) =>
      post<{ path: string; expires_in: number }>(`/admin/applications/${id}/document-link`)
        .then((r) => `${base}${r.path}`),
  };
}

export type Api = ReturnType<typeof createClient>;
