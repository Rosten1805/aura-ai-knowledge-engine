import type { DocumentMetadata } from "../types"

const STATUS_LABELS: Record<DocumentMetadata["status"], string> = {
  PENDING: "Pendiente de subida",
  INDEXING: "Indexando…",
  INDEXED: "Indexado",
  ERROR: "Error",
}

interface Props {
  documents: DocumentMetadata[]
  onDelete: (documentId: string) => void
  selectedIds: string[]
  onToggleSelected: (documentId: string) => void
}

export function DocumentList({ documents, onDelete, selectedIds, onToggleSelected }: Props) {
  if (documents.length === 0) {
    return (
      <section className="card">
        <h2>Documentos</h2>
        <p className="hint">Todavía no has subido ningún documento.</p>
      </section>
    )
  }

  return (
    <section className="card">
      <h2>Documentos</h2>
      <p className="hint">
        Marca uno o varios para limitar el chat a esos documentos; si no marcas ninguno, se
        consulta toda la base de conocimiento.
      </p>
      <ul className="document-list">
        {documents.map((doc) => (
          <li key={doc.document_id} className="document-row">
            <label>
              <input
                type="checkbox"
                checked={selectedIds.includes(doc.document_id)}
                disabled={doc.status !== "INDEXED"}
                onChange={() => onToggleSelected(doc.document_id)}
              />
              {doc.filename}
            </label>
            <span className={`status status-${doc.status.toLowerCase()}`}>
              {STATUS_LABELS[doc.status]}
            </span>
            <button onClick={() => onDelete(doc.document_id)} aria-label={`Eliminar ${doc.filename}`}>
              Eliminar
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
