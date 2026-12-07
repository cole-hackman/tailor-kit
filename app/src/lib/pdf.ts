import * as pdfjs from 'pdfjs-dist'
// Vite resolves this to a same-origin URL, satisfying the CSP worker-src.
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl

export interface RenderedPdf {
  pageCount: number
  /** data URLs for each rendered page canvas */
  pages: string[]
}

function base64ToBytes(b64: string): Uint8Array {
  const binary = atob(b64)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
  return bytes
}

export async function renderPdf(
  base64: string,
  scale = 1.6
): Promise<RenderedPdf> {
  const data = base64ToBytes(base64)
  const doc = await pdfjs.getDocument({ data }).promise
  const pages: string[] = []
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  for (let i = 1; i <= doc.numPages; i++) {
    const page = await doc.getPage(i)
    const viewport = page.getViewport({ scale: scale * dpr })
    const canvas = document.createElement('canvas')
    canvas.width = viewport.width
    canvas.height = viewport.height
    const ctx = canvas.getContext('2d')!
    await page.render({ canvasContext: ctx, viewport }).promise
    pages.push(canvas.toDataURL('image/png'))
  }
  return { pageCount: doc.numPages, pages }
}
