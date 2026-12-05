import type {
  ChatResponse,
  CompareResponse,
  DocumentMetadata,
  IngestResponse,
  ResearchResponse,
  UploadURLResponse,
} from "../types"

const API_BASE = "/api/v1"

class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
  }
}

async function parseErrorOrThrow(response: Response): Promise<never> {
  let detail = response.statusText
  try {
    const body = await response.json()
    if (typeof body?.detail === "string") detail = body.detail
  } catch {
    // La respuesta no traía JSON; se mantiene el statusText.
  }
  throw new ApiError(detail, response.status)
}

async function asJson<T>(response: Response): Promise<T> {
  if (!response.ok) return parseErrorOrThrow(response)
  return response.json() as Promise<T>
}

export function createUploadUrl(
  filename: string,
  contentType: string,
): Promise<UploadURLResponse> {
  return fetch(`${API_BASE}/documents/upload-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename, content_type: contentType }),
  }).then((r) => asJson<UploadURLResponse>(r))
}

export async function uploadFileToS3(
  uploadUrl: string,
  uploadFields: Record<string, string>,
  file: File,
): Promise<void> {
  const formData = new FormData()
  for (const [key, value] of Object.entries(uploadFields)) {
    formData.append(key, value)
  }
  // El campo del archivo debe ir el último: S3 ignora los campos que llegan después.
  formData.append("file", file)

  const response = await fetch(uploadUrl, { method: "POST", body: formData })
  if (!response.ok) {
    throw new ApiError("No se pudo subir el archivo a S3.", response.status)
  }
}

export function ingestDocument(documentId: string): Promise<IngestResponse> {
  return fetch(`${API_BASE}/documents/${documentId}/ingest`, { method: "POST" }).then((r) =>
    asJson<IngestResponse>(r),
  )
}

export function listDocuments(): Promise<DocumentMetadata[]> {
  return fetch(`${API_BASE}/documents`)
    .then((r) => asJson<{ documents: DocumentMetadata[] }>(r))
    .then((body) => body.documents)
}

export async function deleteDocument(documentId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/documents/${documentId}`, { method: "DELETE" })
  if (!response.ok) await parseErrorOrThrow(response)
}

export function askChat(question: string, documentIds?: string[]): Promise<ChatResponse> {
  return fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_ids: documentIds ?? null }),
  }).then((r) => asJson<ChatResponse>(r))
}

export function compareDocuments(documentIds: string[]): Promise<CompareResponse> {
  return fetch(`${API_BASE}/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_ids: documentIds }),
  }).then((r) => asJson<CompareResponse>(r))
}

export function runDeepResearch(
  question: string,
  documentIds?: string[],
): Promise<ResearchResponse> {
  return fetch(`${API_BASE}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_ids: documentIds ?? null }),
  }).then((r) => asJson<ResearchResponse>(r))
}

export async function uploadAndIngest(file: File): Promise<DocumentMetadata> {
  const { document_id, upload_url, upload_fields } = await createUploadUrl(file.name, file.type)
  await uploadFileToS3(upload_url, upload_fields, file)
  await ingestDocument(document_id)
  const documents = await listDocuments()
  const created = documents.find((d) => d.document_id === document_id)
  if (!created) throw new ApiError("El documento no aparece tras subirlo.", 500)
  return created
}

export { ApiError }
