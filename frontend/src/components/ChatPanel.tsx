import { useState } from "react"
import { ApiError, askChat } from "../api/client"
import type { ChatResponse } from "../types"

interface Props {
  selectedDocumentIds: string[]
}

export function ChatPanel({ selectedDocumentIds }: Props) {
  const [question, setQuestion] = useState("")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [response, setResponse] = useState<ChatResponse | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!question.trim()) return

    setLoading(true)
    setError(null)
    setResponse(null)
    try {
      const result = await askChat(
        question,
        selectedDocumentIds.length > 0 ? selectedDocumentIds : undefined,
      )
      setResponse(result)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo obtener respuesta.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="card">
      <h2>Smart Chat</h2>
      <form onSubmit={handleSubmit} className="chat-form">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Pregunta algo sobre tus documentos…"
          rows={3}
          disabled={loading}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? "Pensando…" : "Preguntar"}
        </button>
      </form>

      {error && <p className="status status-error">{error}</p>}

      {response && (
        <div
          className={
            response.has_sufficient_evidence ? "chat-answer" : "chat-answer chat-answer-insufficient"
          }
        >
          <p>{response.answer}</p>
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
