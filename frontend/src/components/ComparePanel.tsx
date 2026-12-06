import { useState } from "react"
import { ApiError, compareDocuments } from "../api/client"
import type { CompareResponse, DocumentMetadata } from "../types"

interface Props {
  documents: DocumentMetadata[]
}

export function ComparePanel({ documents }: Props) {
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [response, setResponse] = useState<CompareResponse | null>(null)

  const indexedDocuments = documents.filter((d) => d.status === "INDEXED")

  function toggleSelected(documentId: string) {
    setSelectedIds((prev) =>
      prev.includes(documentId) ? prev.filter((id) => id !== documentId) : [...prev, documentId],
    )
  }

  async function handleCompare() {
    setLoading(true)
    setError(null)
    setResponse(null)
    try {
      setResponse(await compareDocuments(selectedIds))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo comparar los documentos.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="card">
      <p className="hint">Marca entre 2 y 5 documentos indexados para comparar su contenido.</p>

      {indexedDocuments.length === 0 ? (
        <p className="hint">Todavía no hay documentos indexados para comparar.</p>
      ) : (
        <ul className="document-list">
          {indexedDocuments.map((doc) => (
            <li key={doc.document_id} className="document-row">
              <label>
                <input
                  type="checkbox"
                  checked={selectedIds.includes(doc.document_id)}
                  disabled={!selectedIds.includes(doc.document_id) && selectedIds.length >= 5}
                  onChange={() => toggleSelected(doc.document_id)}
                />
                {doc.filename}
              </label>
            </li>
          ))}
        </ul>
      )}

      <button
        className="btn-primary"
        onClick={handleCompare}
        disabled={loading || selectedIds.length < 2}
      >
        {loading ? "Comparando…" : "Comparar"}
      </button>

      {error && <p className="status status-error">{error}</p>}

      {response && (
        <div
          className={
            response.has_sufficient_evidence ? "chat-answer" : "chat-answer chat-answer-insufficient"
          }
        >
          <p>{response.summary}</p>

          {response.similarities.length > 0 && (
            <>
              <h3>Similitudes</h3>
              <ul>
                {response.similarities.map((point, idx) => (
                  <li key={idx}>{point}</li>
                ))}
              </ul>
            </>
          )}

          {response.differences.length > 0 && (
            <>
              <h3>Diferencias</h3>
              <ul>
                {response.differences.map((diff, idx) => (
                  <li key={idx}>
                    <strong>{diff.topic}</strong>: {diff.details}
                  </li>
                ))}
              </ul>
            </>
          )}

          {response.sources.length > 0 && (
            <>
              <h3>Fuentes</h3>
              <ul className="sources-list">
                {response.sources.map((source, idx) => (
                  <li key={idx}>
                    <strong>{source.document_id}</strong>: {source.excerpt}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  )
}
