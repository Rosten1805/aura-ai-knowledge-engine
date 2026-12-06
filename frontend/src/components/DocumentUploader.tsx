import { useRef, useState } from "react"
import { ApiError, uploadAndIngest } from "../api/client"

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt", ".md"]

function hasAllowedExtension(filename: string): boolean {
  const lower = filename.toLowerCase()
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))
}

interface Props {
  onUploaded: () => void
}

export function DocumentUploader({ onUploaded }: Props) {
  const [status, setStatus] = useState<"idle" | "uploading" | "error">("idle")
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  async function handleFileSelected(file: File) {
    if (!hasAllowedExtension(file.name)) {
      setStatus("error")
      setError(`Formato no soportado. Usa: ${ALLOWED_EXTENSIONS.join(", ")}`)
      return
    }

    setStatus("uploading")
    setError(null)
    try {
      await uploadAndIngest(file)
      setStatus("idle")
    } catch (err) {
      setStatus("error")
      setError(err instanceof ApiError ? err.message : "No se pudo subir el documento.")
    } finally {
      if (inputRef.current) inputRef.current.value = ""
      // El documento puede haberse guardado en S3 aunque el paso de ingesta
      // falle después (p. ej. Bedrock no disponible); se refresca siempre.
      onUploaded()
    }
  }

  return (
    <section className="card uploader-card">
      <label className="upload-button">
        <input
          ref={inputRef}
          type="file"
          accept={ALLOWED_EXTENSIONS.join(",")}
          disabled={status === "uploading"}
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) void handleFileSelected(file)
          }}
        />
        <span>{status === "uploading" ? "Subiendo…" : "+ Añadir documento"}</span>
      </label>
      <p className="hint">PDF, DOCX, TXT, MD</p>
      {status === "uploading" && <p className="status status-indexing">Subiendo e indexando…</p>}
      {status === "error" && error && <p className="status status-error">{error}</p>}
    </section>
  )
}
