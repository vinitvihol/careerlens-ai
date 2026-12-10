import { MAX_RESUME_FILE_SIZE_BYTES } from "@/lib/api-client";
import type { ResumeAnalysisData } from "@/types/resumes";

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(2)} MB`;
}

export function formatUploadDate(iso: string | null | undefined): string {
  if (!iso) return "Unknown date";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Unknown date";
  return parsed.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

/**
 * Validates an uploaded file client-side before sending it to FastAPI.
 * Returns null if valid, or a clear user-facing error message.
 */
export function validatePdfFile(file: File): string | null {
  const lowerName = file.name.toLowerCase();
  const isDocx =
    lowerName.endsWith(".docx") ||
    lowerName.endsWith(".doc") ||
    file.type ===
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document" ||
    file.type === "application/msword";

  if (isDocx) {
    return "DOCX/DOC files are not supported in this milestone. Please upload a PDF resume (up to 5 MB).";
  }

  const hasPdfExtension = lowerName.endsWith(".pdf");
  const hasPdfMime = !file.type || file.type === "application/pdf";

  if (!hasPdfExtension && file.type !== "application/pdf") {
    return "Unsupported file format. Only PDF resumes (.pdf) are accepted.";
  }
  if (!hasPdfMime && !hasPdfExtension) {
    return "Unsupported file format. Only PDF resumes (.pdf) are accepted.";
  }

  if (file.size <= 0) {
    return "The selected PDF file is empty (0 bytes).";
  }

  if (file.size > MAX_RESUME_FILE_SIZE_BYTES) {
    return `File size (${formatFileSize(file.size)}) exceeds the 5 MB upload limit.`;
  }

  return null;
}

export interface ExtractionCoverageField {
  label: string;
  present: boolean;
}

export interface ExtractionCoverageSummary {
  detectedCount: number;
  totalFields: number;
  coveragePercent: number;
  totalSkillsCount: number;
  fields: ExtractionCoverageField[];
}

/**
 * Computes factual parser extraction coverage from actual returned fields.
 * This reflects parser detection completeness only, not resume quality or ATS ranking.
 */
export function computeExtractionCoverage(
  analysis: ResumeAnalysisData
): ExtractionCoverageSummary {
  const totalSkillsCount =
    analysis.technical_skills.length +
    analysis.soft_skills.length +
    analysis.languages.length;

  const fields: ExtractionCoverageField[] = [
    { label: "Full Name", present: Boolean(analysis.full_name?.trim()) },
    { label: "Email Address", present: Boolean(analysis.email?.trim()) },
    { label: "Phone Number", present: Boolean(analysis.phone?.trim()) },
    {
      label: "Professional Summary",
      present: Boolean(analysis.professional_summary?.trim()),
    },
    { label: "Work Experience", present: analysis.work_experience.length > 0 },
    { label: "Education", present: analysis.education.length > 0 },
    { label: "Projects", present: analysis.projects.length > 0 },
    { label: "Certifications", present: analysis.certifications.length > 0 },
    { label: "Skills / Languages", present: totalSkillsCount > 0 },
  ];

  const detectedCount = fields.filter((f) => f.present).length;
  const totalFields = fields.length;
  const coveragePercent = Math.round((detectedCount / totalFields) * 100);

  return {
    detectedCount,
    totalFields,
    coveragePercent,
    totalSkillsCount,
    fields,
  };
}
