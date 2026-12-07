import * as monaco from 'monaco-editor'
import editorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import { loader } from '@monaco-editor/react'

// Use the locally bundled Monaco instead of the default CDN loader so the app
// works offline and satisfies the strict Content-Security-Policy.
self.MonacoEnvironment = {
  getWorker() {
    return new editorWorker()
  }
}

let configured = false

export function setupMonaco(): void {
  if (configured) return
  configured = true

  loader.config({ monaco })

  monaco.languages.register({ id: 'latex' })

  monaco.languages.setMonarchTokensProvider('latex', {
    defaultToken: '',
    tokenizer: {
      root: [
        [/%.*$/, 'comment'],
        [/\\(begin|end)\b/, 'keyword.control'],
        [/\\[a-zA-Z@]+/, 'keyword'],
        [/\\[^a-zA-Z@]/, 'keyword'],
        [/[{}]/, 'delimiter.curly'],
        [/[[\]]/, 'delimiter.square'],
        [/\$[^$]*\$/, 'string'],
        [/&/, 'operator'],
        [/#\d/, 'variable']
      ]
    }
  })

  monaco.languages.setLanguageConfiguration('latex', {
    comments: { lineComment: '%' },
    brackets: [
      ['{', '}'],
      ['[', ']']
    ],
    autoClosingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '$', close: '$' }
    ]
  })

  // Snippet completions for common resume structures.
  monaco.languages.registerCompletionItemProvider('latex', {
    provideCompletionItems(model, position) {
      const word = model.getWordUntilPosition(position)
      const range = {
        startLineNumber: position.lineNumber,
        endLineNumber: position.lineNumber,
        startColumn: word.startColumn,
        endColumn: word.endColumn
      }
      const k = monaco.languages.CompletionItemKind.Snippet
      const rule =
        monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet
      return {
        suggestions: [
          {
            label: '\\role',
            kind: k,
            insertText: '\\role{${1:Title}}{${2:Dates}}{${3:Company}}{${4:Location}}\n\\begin{itemize}\n  \\item ${5:Impact bullet}\n\\end{itemize}',
            insertTextRules: rule,
            range,
            documentation: 'Experience entry'
          },
          {
            label: 'itemize',
            kind: k,
            insertText: '\\begin{itemize}\n  \\item ${1:}\n\\end{itemize}',
            insertTextRules: rule,
            range
          },
          {
            label: '\\section',
            kind: k,
            insertText: '\\section{${1:Section}}',
            insertTextRules: rule,
            range
          }
        ]
      }
    }
  })
}

export { monaco }
