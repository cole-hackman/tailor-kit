import { useEffect, useRef } from 'react'
import Editor, { type OnMount } from '@monaco-editor/react'
import { setupMonaco } from '../lib/monacoSetup'
import { useApp } from '../store/appStore'

setupMonaco()

interface Props {
  value: string
  onChange: (v: string) => void
}

export default function MonacoLatex({ value, onChange }: Props) {
  const editorRef = useRef<Parameters<OnMount>[0] | null>(null)
  const theme = useApp((s) => s.settings?.theme ?? 'system')

  const resolvedTheme =
    theme === 'light'
      ? 'vs'
      : theme === 'dark'
        ? 'vs-dark'
        : window.matchMedia?.('(prefers-color-scheme: light)').matches
          ? 'vs'
          : 'vs-dark'

  const handleMount: OnMount = (editor, monaco) => {
    editorRef.current = editor
    // Cmd/Ctrl+S save, Cmd/Ctrl+Enter compile.
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => {
      void useApp.getState().saveActive()
    })
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
      void useApp.getState().compileNow()
    })
  }

  useEffect(() => {
    return () => {
      editorRef.current?.dispose?.()
    }
  }, [])

  return (
    <Editor
      language="latex"
      value={value}
      onChange={(v) => onChange(v ?? '')}
      onMount={handleMount}
      theme={resolvedTheme}
      options={{
        fontSize: 13,
        fontFamily:
          "'SF Mono', 'JetBrains Mono', 'Fira Code', Menlo, monospace",
        minimap: { enabled: false },
        wordWrap: 'on',
        lineNumbers: 'on',
        renderWhitespace: 'none',
        scrollBeyondLastLine: false,
        smoothScrolling: true,
        padding: { top: 12, bottom: 12 },
        tabSize: 2,
        automaticLayout: true
      }}
    />
  )
}
