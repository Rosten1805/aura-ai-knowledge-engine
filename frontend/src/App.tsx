import { useCallback, useEffect, useState } from "react"
import "./App.css"
import { deleteDocument, listDocuments } from "./api/client"
import { ChatPanel } from "./components/ChatPanel"
import { ComparePanel } from "./components/ComparePanel"
import { DocumentList } from "./components/DocumentList"
import { DocumentUploader } from "./components/DocumentUploader"
import { ResearchPanel } from "./components/ResearchPanel"
import type { DocumentMetadata } from "./types"

const POLL_INTERVAL_MS = 4000

type Tool = "research" | "compare"

const TOOLS: Array<{ id: Tool; icon: string; label: string; description: string }> = [
  { id: "research", icon: "\u{1F50E}", label: "Deep Research", description: "Investigación multi-documento" },
  { id: "compare", icon: "\u{21C4}", label: "Document Compare", description: "Comparar documentos" },
]

function hasPendingWork(documents: DocumentMetadata[]): boolean {
  return documents.some((d) => d.status === "PENDING" || d.status === "INDEXING")
}

function App() {
  const [documents, setDocuments] = useState<DocumentMetadata[]>([])
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [activeTool, setActiveTool] = useState<Tool | null>(null)

  const refresh = useCallback(async () => {
    const docs = await listDocuments()
    setDocuments(docs)
    setSelectedIds((prev) =>
      prev.filter((id) => docs.some((d) => d.document_id === id && d.status === "INDEXED")),
    )
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  useEffect(() => {
    if (!hasPendingWork(documents)) return
    const timeoutId = setTimeout(refresh, POLL_INTERVAL_MS)
    return () => clearTimeout(timeoutId)
  }, [documents, refresh])

  async function handleDelete(documentId: string) {
    await deleteDocument(documentId)
    await refresh()
  }

  function handleToggleSelected(documentId: string) {
    setSelectedIds((prev) =>
      prev.includes(documentId) ? prev.filter((id) => id !== documentId) : [...prev, documentId],
    )
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <img src="/aura-mark.png" alt="" className="brand-mark" />
          <div className="brand-text">
            <span className="brand-name">AURA</span>
            <span className="brand-tagline">AI Knowledge Engine</span>
          </div>
        </div>
      </header>

      <div className="workspace">
        <aside className="col col-sources">
          <h2 className="col-title">Fuentes</h2>
          <DocumentUploader onUploaded={refresh} />
          <DocumentList
            documents={documents}
            onDelete={handleDelete}
            selectedIds={selectedIds}
            onToggleSelected={handleToggleSelected}
          />
        </aside>

        <section className="col col-chat">
          <ChatPanel selectedDocumentIds={selectedIds} />
        </section>

        <aside className="col col-tools">
          <h2 className="col-title">Herramientas</h2>
          <div className="tool-grid">
            {TOOLS.map((tool) => (
              <button
                key={tool.id}
                type="button"
                className={`tool-card${activeTool === tool.id ? " tool-card-active" : ""}`}
                onClick={() => setActiveTool((prev) => (prev === tool.id ? null : tool.id))}
              >
                <span className="tool-icon">{tool.icon}</span>
                <span className="tool-label">{tool.label}</span>
                <span className="tool-description">{tool.description}</span>
              </button>
            ))}
          </div>

          {activeTool === "research" && <ResearchPanel selectedDocumentIds={selectedIds} />}
          {activeTool === "compare" && <ComparePanel documents={documents} />}
          {!activeTool && (
            <p className="hint tool-empty-hint">
              Elige una herramienta para investigar en profundidad o comparar documentos.
            </p>
          )}
        </aside>
      </div>
    </div>
  )
}

export default App
