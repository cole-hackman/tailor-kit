export type DiffOp = { type: 'same' | 'add' | 'del'; text: string }

/**
 * A compact line-based diff using an LCS table. Fine for resume-sized files.
 */
export function diffLines(a: string, b: string): DiffOp[] {
  const aa = a.split('\n')
  const bb = b.split('\n')
  const n = aa.length
  const m = bb.length
  const lcs: number[][] = Array.from({ length: n + 1 }, () =>
    new Array(m + 1).fill(0)
  )
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      lcs[i][j] =
        aa[i] === bb[j]
          ? lcs[i + 1][j + 1] + 1
          : Math.max(lcs[i + 1][j], lcs[i][j + 1])
    }
  }
  const ops: DiffOp[] = []
  let i = 0
  let j = 0
  while (i < n && j < m) {
    if (aa[i] === bb[j]) {
      ops.push({ type: 'same', text: aa[i] })
      i++
      j++
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
      ops.push({ type: 'del', text: aa[i] })
      i++
    } else {
      ops.push({ type: 'add', text: bb[j] })
      j++
    }
  }
  while (i < n) ops.push({ type: 'del', text: aa[i++] })
  while (j < m) ops.push({ type: 'add', text: bb[j++] })
  return ops
}
