// Audio recording with MediaRecorder. Chunks are saved to IndexedDB as they arrive, so a crash or
// a closed tab mid-interview keeps everything recorded up to the last few seconds.
import Dexie, { type Table } from 'dexie'

class RecorderDB extends Dexie {
  parts!: Table<{ id?: number; rec_id: string; seq: number; blob: Blob }, number>
  recs!: Table<{ rec_id: string; mime: string; started_at: number; stopped_at?: number }, string>
  constructor() {
    super('fieldsurvey-recorder')
    this.version(1).stores({ parts: '++id, rec_id, [rec_id+seq]', recs: 'rec_id' })
  }
}
const rdb = new RecorderDB()

export type Recording = { rec_id: string; blob: Blob; mime: string; started_at: number; duration_seconds: number }

const preferredMime = () => {
  const options = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
  return options.find((m) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(m)) ?? ''
}

export const recordingSupported = () => typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia

export const extensionFor = (mime: string) => (mime.includes('mp4') ? 'm4a' : mime.includes('ogg') ? 'ogg' : 'webm')

export class Recorder {
  private mr: MediaRecorder | null = null
  private stream: MediaStream | null = null
  private seq = 0
  private writes: Promise<unknown>[] = []
  rec_id = crypto.randomUUID()
  started_at = 0

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
    const mime = preferredMime()
    this.mr = new MediaRecorder(this.stream, mime ? { mimeType: mime } : undefined)
    this.started_at = Date.now()
    await rdb.recs.put({ rec_id: this.rec_id, mime: this.mr.mimeType || mime || 'audio/webm', started_at: this.started_at })
    this.mr.ondataavailable = (e) => {
      if (e.data.size > 0) this.writes.push(rdb.parts.add({ rec_id: this.rec_id, seq: this.seq++, blob: e.data }))
    }
    this.mr.start(5000) // save a chunk every 5 s
  }

  get recording() { return this.mr?.state === 'recording' }

  async stop(): Promise<Recording> {
    const mr = this.mr
    if (mr && mr.state !== 'inactive') {
      await new Promise<void>((resolve) => { mr.onstop = () => resolve(); mr.stop() })
    }
    this.stream?.getTracks().forEach((t) => t.stop())
    await Promise.all(this.writes)
    await rdb.recs.update(this.rec_id, { stopped_at: Date.now() })
    return assemble(this.rec_id)
  }

  /** Stop and throw the recording away. */
  async cancel() {
    if (this.mr && this.mr.state !== 'inactive') this.mr.stop()
    this.stream?.getTracks().forEach((t) => t.stop())
    await Promise.all(this.writes)
    await discardRecording(this.rec_id)
  }
}

async function assemble(rec_id: string): Promise<Recording> {
  const meta = await rdb.recs.get(rec_id)
  const parts = await rdb.parts.where('rec_id').equals(rec_id).sortBy('seq')
  const mime = meta?.mime || 'audio/webm'
  const started = meta?.started_at ?? Date.now()
  const stopped = meta?.stopped_at ?? Date.now()
  return { rec_id, blob: new Blob(parts.map((p) => p.blob), { type: mime }), mime, started_at: started, duration_seconds: Math.max(0, Math.round((stopped - started) / 1000)) }
}

/** Recordings left behind by a crash or closed tab (not yet handed to the outbox). */
export async function orphanRecordings(): Promise<Recording[]> {
  const recs = await rdb.recs.toArray()
  return Promise.all(recs.map((r) => assemble(r.rec_id)))
}

/** Call once the recording blob is safely in the outbox (or the user discarded it). */
export async function discardRecording(rec_id: string) {
  await rdb.transaction('rw', rdb.parts, rdb.recs, async () => {
    await rdb.parts.where('rec_id').equals(rec_id).delete()
    await rdb.recs.delete(rec_id)
  })
}
