import { useState } from "react"
import { ApiError, askChat } from "../api/client"
import type { ChatResponse } from "../types"

interface Props {
  selectedDocumentIds: string[]
}

export function ChatPanel({ selectedDocumentIds }: Props) {
  const [question, setQuestion] = useState("")
  const [askedQuestion, setAskedQuestion] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [response, setResponse] = useState<ChatResponse | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!question.trim()) return

    const asked = question
    setLoading(true)
    setError(null)
    setResponse(null)
    try {
      const result = await askChat(
        asked,
        selectedDocumentIds.length > 0 ? selectedDocumentIds : undefined,
      )
      setResponse(result)
      setAskedQuestion(asked)
      setQuestion("")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo obtener respuesta.")
      setAskedQuestion(asked)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat-column">
      <div className="chat-bg" aria-hidden="true" />
      <div className="chat-scroll">
        {!askedQuestion && !loading && (
          <div className="chat-empty">
            <img src="/aura-mark-transparent.png" alt="" className="chat-empty-glow" />
            <h1>Pregunta a tus documentos</h1>
            <p className="hint">
              AURA responde citando las fuentes y reconoce abiertamente cuándo la evidencia es
              insuficiente, en vez de inventar una respuesta.
            </p>
          </div>
        )}

        {askedQuestion && (
          <div className="chat-message chat-message-user">
            <p>{askedQuestion}</p>
          </div>
        )}

        {loading && <p className="hint">Pensando…</p>}

        {error && <p className="status status-error">{error}</p>}

        {response && (
          <div
            className={`chat-message chat-message-answer${
              response.has_sufficient_evidence ? "" : " chat-answer-insufficient"
            }`}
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
      </div>

      <form onSubmit={handleSubmit} className="chat-form-sticky">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Pregunta algo sobre tus documentos…"
          rows={2}
          disabled={loading}
        />
        <button type="submit" className="btn-primary" disabled={loading || !question.trim()}>
          {loading ? "Pensando…" : "Preguntar"}
        </button>
      </form>
    </div>
  )
}
