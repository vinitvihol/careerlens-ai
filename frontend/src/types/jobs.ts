export type JobSortField = "posted_at" | "created_at" | "title" | "company";

export type SortOrder = "asc" | "desc";

export interface JobPublicResponse {
  id: string;
  title: string;
  company: string;
  location: string | null;
  description: string;
  required_skills: string[];
  source_url: string | null;
  source_name: string | null;
  employment_type: string | null;
  experience_level: string | null;
  posted_at: string | null;
  job_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface JobListResponse {
  items: JobPublicResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface JobQueryParams {
  q?: string;
  title?: string;
  company?: string;
  location?: string;
  experience_level?: string;
  employment_type?: string;
  skills?: string[];
  limit?: number;
  offset?: number;
  sort_by?: JobSortField;
  sort_order?: SortOrder;
}
