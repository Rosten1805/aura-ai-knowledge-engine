import { useState } from "react"
import { ApiError, runDeepResearch } from "../api/client"
import type { ResearchResponse } from "../types"

interface Props {
  selectedDocumentIds: string[]
}

export function ResearchPanel({ selectedDocumentIds }: Props) {
  const [question, setQuestion] = useState("")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [response, setResponse] = useState<ResearchResponse | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!question.trim()) return

    setLoading(true)
    setError(null)
    setResponse(null)
    try {
      const result = await runDeepResearch(
        question,
        selectedDocumentIds.length > 0 ? selectedDocumentIds : undefined,
      )
      setResponse(result)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo completar la investigación.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="card">
      <h2>Deep Research</h2>
      <p className="hint">
        Descompone tu pregunta en subpreguntas y sintetiza un informe a partir de varias
        consultas RAG encadenadas.
      </p>
      <form onSubmit={handleSubmit} className="chat-form">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Plantea una pregunta de investigación más amplia…"
          rows={3}
          disabled={loading}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? "Investigando…" : "Investigar"}
        </button>
      </form>

      {error && <p className="status status-error">{error}</p>}

      {response && (
        <div
          className={
            response.has_sufficient_evidence ? "chat-answer" : "chat-answer chat-answer-insufficient"
          }
        >
          <p>{response.report}</p>

          <h3>Subpreguntas</h3>
          <ul>
            {response.findings.map((finding, idx) => (
              <li key={idx}>
                <strong>{finding.sub_question}</strong>: {finding.answer}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
