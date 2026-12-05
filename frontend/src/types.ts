export type DocumentStatus = "PENDING" | "INDEXING" | "INDEXED" | "ERROR"

export interface DocumentMetadata {
  document_id: string
  filename: string
  content_type: string
  status: DocumentStatus
  created_at: string
  updated_at: string
  ingestion_job_id: string | null
  error_message: string | null
}

export interface UploadURLResponse {
  document_id: string
  upload_url: string
  upload_fields: Record<string, string>
  s3_key: string
  expires_in: number
}

export interface IngestResponse {
  document_id: string
  status: DocumentStatus
  ingestion_job_id: string | null
}

export interface Source {
  document_id: string
  excerpt: string
  score: number
}

export interface ChatResponse {
  answer: string
  sources: Source[]
  has_sufficient_evidence: boolean
}

export interface DifferencePoint {
  topic: string
  details: string
}

export interface CompareResponse {
  document_ids: string[]
  summary: string
  similarities: string[]
  differences: DifferencePoint[]
  sources: Source[]
  has_sufficient_evidence: boolean
}

export interface SubFinding {
  sub_question: string
  answer: string
  sources: Source[]
  has_sufficient_evidence: boolean
}

export interface ResearchResponse {
  question: string
  sub_questions: string[]
  findings: SubFinding[]
  report: string
  has_sufficient_evidence: boolean
}
