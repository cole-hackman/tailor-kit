import { useState } from 'react'
import {
  Play,
  Download,
  Save,
  Plus,
  Loader2,
  Briefcase,
  History,
  ChevronDown,
  ClipboardList
} from 'lucide-react'
import { useApp } from '../store/appStore'
import MonacoLatex from './MonacoLatex'
import PdfPreview from './PdfPreview'
import ChatSidebar from './ChatSidebar'
import NewResumeModal from './NewResumeModal'
import SaveApplicationModal from './SaveApplicationModal'
import VersionsModal from './VersionsModal'
import CopyModeModal from './CopyModeModal'

export default function EditorView() {
  const {
    resumes,
    activeResumeId,
    editorContent,
    setEditorContent,
    dirty,
    saveActive,
    compileNow,
    compiling,
    exportPdf,
    autoCompile,
    setAutoCompile,
    openResume
  } = useApp()
  const [showNew, setShowNew] = useState(false)
  const [showApp, setShowApp] = useState(false)
  const [showVersions, setShowVersions] = useState(false)
  const [showCopy, setShowCopy] = useState(false)
  const [pickerOpen, setPickerOpen] = useState(false)

  const active = resumes.find((r) => r.id === activeResumeId)

  if (resumes.length === 0) {
    return (
      <>
        <div className="titlebar" />
        <div className="empty">
          <Briefcase size={30} />
          <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--text)' }}>
            Create your first resume
          </div>
          <div>Start from a Software Engineer, Product Manager, or Data template.</div>
          <button className="btn primary" onClick={() => setShowNew(true)}>
            <Plus size={15} /> New resume
          </button>
        </div>
        {showNew && <NewResumeModal onClose={() => setShowNew(false)} />}
      </>
    )
  }

  return (
    <>
      <div className="titlebar" />
      {/* Toolbar */}
      <div className="panel-head" style={{ borderTop: 'none' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, position: 'relative' }}>
          <button className="btn" onClick={() => setPickerOpen((o) => !o)}>
            <FileDot />
            {active?.name ?? 'Resume'}
            {active?.role && <span className="chip" style={{ marginLeft: 2 }}>{active.role}</span>}
            <ChevronDown size={14} />
          </button>
          {dirty && <span className="faint" style={{ fontSize: 11 }}>● unsaved</span>}

          {pickerOpen && (
            <div
              className="card"
              style={{
                position: 'absolute',
                top: 40,
                left: 0,
                zIndex: 30,
                width: 300,
                padding: 6,
                boxShadow: 'var(--shadow)',
                maxHeight: 360,
                overflow: 'auto'
              }}
            >
              {resumes.map((r) => (
                <button
                  key={r.id}
                  className="btn ghost"
                  style={{ width: '100%', justifyContent: 'space-between' }}
                  onClick={() => {
                    void openResume(r.id)
                    setPickerOpen(false)
                  }}
                >
                  <span>{r.name}</span>
                  <span className="chip">{r.role}</span>
                </button>
              ))}
              <div style={{ borderTop: '1px solid var(--border)', marginTop: 4, paddingTop: 4 }}>
                <button
                  className="btn ghost"
                  style={{ width: '100%', justifyContent: 'flex-start' }}
                  onClick={() => {
                    setShowNew(true)
                    setPickerOpen(false)
                  }}
                >
                  <Plus size={14} /> New resume
                </button>
              </div>
            </div>
          )}
        </div>

        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <label className="chip" style={{ cursor: 'pointer', userSelect: 'none' }}>
            <input
              type="checkbox"
              checked={autoCompile}
              onChange={(e) => setAutoCompile(e.target.checked)}
              style={{ margin: 0 }}
            />
            auto-compile
          </label>
          <button className="btn sm" onClick={() => setShowCopy(true)} title="Copy fields for application forms">
            <ClipboardList size={14} /> Copy fields
          </button>
          <button className="btn sm" onClick={() => setShowVersions(true)} title="Version history">
            <History size={14} />
          </button>
          <button className="btn sm" onClick={() => void saveActive()} disabled={!dirty}>
            <Save size={14} /> Save
          </button>
          <button className="btn sm" onClick={() => void compileNow()} disabled={compiling}>
            {compiling ? <Loader2 size={14} className="spin" /> : <Play size={14} />} Compile
          </button>
          <button className="btn sm primary" onClick={() => void exportPdf()}>
            <Download size={14} /> Export PDF
          </button>
          <button className="btn sm" onClick={() => setShowApp(true)} title="Save as job application">
            <Briefcase size={14} /> Apply
          </button>
        </div>
      </div>

      {/* 3-pane workspace */}
      <div
        style={{
          flex: 1,
          display: 'grid',
          gridTemplateColumns: 'minmax(320px, 1fr) minmax(340px, 1.1fr) minmax(340px, 400px)',
          minHeight: 0
        }}
      >
        <div style={{ borderRight: '1px solid var(--border)', minWidth: 0, height: '100%' }}>
          <MonacoLatex value={editorContent} onChange={setEditorContent} />
        </div>
        <PdfPreview />
        <ChatSidebar />
      </div>

      {showNew && <NewResumeModal onClose={() => setShowNew(false)} />}
      {showApp && <SaveApplicationModal onClose={() => setShowApp(false)} />}
      {showVersions && activeResumeId && (
        <VersionsModal resumeId={activeResumeId} onClose={() => setShowVersions(false)} />
      )}
      {showCopy && (
        <CopyModeModal
          latex={editorContent}
          resumeName={active?.name ?? 'Resume'}
          onClose={() => setShowCopy(false)}
        />
      )}
    </>
  )
}

function FileDot() {
  return (
    <span
      style={{
        width: 8,
        height: 8,
        borderRadius: 2,
        background: 'var(--accent)',
        display: 'inline-block'
      }}
    />
  )
}
