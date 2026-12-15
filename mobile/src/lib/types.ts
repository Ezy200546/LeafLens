// Shapes returned by the FastAPI backend (backend/leaflens/*.py).

export type Role = 'farmer' | 'agronomist' | 'admin';

export interface User {
  id: number;
  name: string;
  role: Role;
  email: string;
  phone: string | null;
  district: string | null;
  village: string | null;
  status: string;
}

export interface Plot {
  id: number;
  name: string;
  area_hectares: number;
  rice_variety: string | null;
  growth_stage: string | null;
  planting_date: string | null;
  district: string | null;
  village: string | null;
  notes: string | null;
  status: 'active' | 'fallow' | 'harvested';
  report_count?: number;
  last_report_at?: number | null;
}

export type DiseaseKey = 'healthy' | 'blast' | 'brown_spot' | 'bacterial_blight';

export interface Treatment {
  disease_key: DiseaseKey;
  name: string;
  symptoms: string;
  treatment: string[];
  prevention: string[];
  reviewed: boolean; // false = draft guidance, not yet checked by an agronomist
}

export interface ReviewInfo {
  id: number;
  status: 'awaiting' | 'in_review' | 'answered';
  reason: 'low_confidence' | 'farmer_requested' | 'farmer_disagreed';
  farmer_note: string | null;
  created_at: number | null;
  assigned_at: number | null;
  answered_at: number | null;
  agronomist: {
    id: number;
    name: string;
    district: string | null;
    qualification: string | null;
    institution: string | null;
  } | null;
  diagnosis: { disease_key: DiseaseKey; name: string } | null;
  advice: string | null;
}

export type ReportStatus = 'ai_result' | 'awaiting_agronomist' | 'in_review' | 'agronomist_answered';

export interface Report {
  id: number;
  created_at: number;
  notes: string | null;
  image_url: string;
  plot: { id: number; name: string } | null;
  ai: {
    disease_key: DiseaseKey;
    disease_name: string;
    confidence: number;
    model_version: string;
    probs?: Record<string, number>;
  };
  status: ReportStatus;
  final: { disease_key: DiseaseKey; disease_name: string; source: 'ai' | 'agronomist' };
  review: ReviewInfo | null;
  needs_review?: boolean;
  farmer?: { name: string; district: string | null; village: string | null };
  treatment?: Treatment;
  events?: { ts: number; kind: string; text: string }[];
}

export interface AgronomistCard {
  id: number;
  name: string;
  district: string | null;
  qualification: string;
  institution: string;
  experience_years: number;
  bio: string;
  distance_km: number | null;
  is_demo: boolean;
}

export interface QueueItem {
  review_id: number;
  report_id: number;
  status: 'awaiting' | 'in_review' | 'answered';
  reason: ReviewInfo['reason'];
  farmer_note: string | null;
  created_at: number;
  answered_at: number | null;
  farmer: { name: string; district: string | null };
  ai: { disease_key: DiseaseKey; disease_name: string; confidence: number };
  diagnosis: { disease_key: DiseaseKey; name: string } | null;
  image_url: string;
}

export interface Application {
  id: number;
  name: string;
  email: string;
  phone: string | null;
  district: string | null;
  status: 'pending' | 'approved' | 'rejected' | 'suspended';
  qualification: string;
  institution: string;
  experience_years: number;
  bio: string;
  has_document: boolean;
  document_name: string | null;
  document_type: string | null;
  submitted_at: number | null;
  reviewed_at: number | null;
  reviewed_by_name: string | null;
  rejection_reason: string | null;
  suspended_at: number | null;
  suspension_reason: string | null;
}

export interface ModelStatus {
  available: boolean;
  backend: string | null;
  model_version: string | null;
  classes: string[];
  missing: string[];
}

export interface FarmerDashboard {
  role: 'farmer';
  plots: number;
  reports: number;
  open_consultations: number;
  answered_consultations: number;
  recent: Report[];
  model: { available: boolean };
}

export interface AgronomistDashboard {
  role: 'agronomist';
  open: number;
  answered: number;
}

export interface PickedFile {
  uri: string;
  name: string;
  type: string;
}
