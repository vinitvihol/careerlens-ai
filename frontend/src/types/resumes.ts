export type ResumeProcessingStatus = "pending" | "processing" | "completed" | "failed";

export interface ResumeAnalysisData {
  full_name: string | null;
  email: string | null;
  phone: string | null;
  professional_summary: string | null;
  education: string[];
  work_experience: string[];
  projects: string[];
  certifications: string[];
  technical_skills: string[];
  soft_skills: string[];
  languages: string[];
}

export interface ResumeSummaryResponse {
  id: string;
  original_filename: string;
  file_size_bytes: number;
  mime_type: string;
  processing_status: ResumeProcessingStatus | string;
  page_count: number | null;
  error_message: string | null;
  uploaded_at: string;
  created_at: string;
  updated_at: string;
}

export interface ResumeDetailResponse extends ResumeSummaryResponse {
  extracted_text: string | null;
  structured_analysis: ResumeAnalysisData | null;
}

export interface ResumeListResponse {
  items: ResumeSummaryResponse[];
  total: number;
}

export interface ResumeAnalysisResponse {
  resume_id: string;
  original_filename: string;
  processing_status: ResumeProcessingStatus | string;
  page_count: number | null;
  error_message: string | null;
  analysis: ResumeAnalysisData | null;
}
