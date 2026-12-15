// Queue files for chunked upload through the outbox (/v1/uploads). Size limits come from
// /v1/config; the server enforces them, the check here only saves a pointless upload.
import { enqueueUpload, ref, type UploadBody } from './outbox'

export type QueuedFile = { upload_client_id: string; file_ref: string; filename: string; content_type: string; size: number }

export class FileTooLarge extends Error {
  filename: string
  limit: number
  constructor(filename: string, limit: number) { super(`${filename} is larger than ${Math.round(limit / 1048576)} MB`); this.filename = filename; this.limit = limit }
}

export async function queueFile(blob: Blob, filename: string, purpose: UploadBody['purpose'], maxBytes?: number, meta?: Record<string, unknown>): Promise<QueuedFile> {
  if (maxBytes && blob.size > maxBytes) throw new FileTooLarge(filename, maxBytes)
  const content_type = blob.type.split(';')[0].trim() || 'application/octet-stream' // drop codec parameters
  const id = await enqueueUpload(blob, { filename, content_type, purpose }, { ...meta, filename, size: blob.size })
  return { upload_client_id: id, file_ref: ref(id), filename, content_type, size: blob.size }
}
