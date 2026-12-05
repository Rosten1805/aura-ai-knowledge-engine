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

function hasPendingWork(documents: DocumentMetadata[]): boolean {
  return documents.some((d) => d.status === "PENDING" || d.status === "INDEXING")
}

function App() {
  const [documents, setDocuments] = useState<DocumentMetadata[]>([])
  const [selectedIds, setSelectedIds] = useState<string[]>([])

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
    <main className="app">
      <header>
        <h1>AURA — Smart Chat</h1>
        <p className="hint">AI Knowledge Engine: pregunta a tus propios documentos.</p>
      </header>

      <DocumentUploader onUploaded={refresh} />
      <DocumentList
        documents={documents}
        onDelete={handleDelete}
        selectedIds={selectedIds}
        onToggleSelected={handleToggleSelected}
      />
      <ChatPanel selectedDocumentIds={selectedIds} />
      <ResearchPanel selectedDocumentIds={selectedIds} />
      <ComparePanel documents={documents} />
    </main>
  )
}

export default App
