import { useState } from 'react'
import { Database, FileText, FolderOpen, Sparkles, UploadCloud } from 'lucide-react'
import { isParsed, isUuid, dateText } from '../api.js'
import { Badge, Button, Empty, Field, PageHeading, Panel, Skills } from '../components/UI.jsx'

export default function Resumes({ resume, resumeEmbedded, busy, upload, load, parse, embed, navigate }) {
  const [file, setFile] = useState(null)
  const [resumeId, setResumeId] = useState('')
  const parsed = isParsed(resume)
  const data = resume?.parsed_data || {}
  const readyFile = file && /\.pdf$/i.test(file.name) && file.size > 0 && file.size <= 5 * 1024 * 1024
  return <>
    <PageHeading title="Resume workspace" description="Upload your resume or retrieve a previously saved record, then extract its professional profile." />
    <div className="two-col two-col-top">
      <Panel title="Upload a PDF" description="PDF only · Maximum 5 MB">
        <form onSubmit={(event) => { event.preventDefault(); if (readyFile) upload(file) }}>
          <label className="upload-zone"><UploadCloud size={35} /><b>{file ? file.name : 'Choose your resume'}</b><span>{file ? `${(file.size / 1024).toFixed(0)} KB · Click to replace` : 'Select a PDF from your computer'}</span><input type="file" accept=".pdf,application/pdf" onChange={(event) => setFile(event.target.files?.[0] || null)} /></label>
          {file && !readyFile && <p role="alert" className="field-error">Choose a nonempty PDF no larger than 5 MB.</p>}
          <Button type="submit" icon={UploadCloud} busy={busy === 'Uploading resume'} disabled={!readyFile || !!busy} className="full">Upload resume</Button>
        </form>
      </Panel>
      <Panel title="Open an existing resume" description="Use the UUID returned by Swagger or the upload API.">
        <form onSubmit={(event) => { event.preventDefault(); if (isUuid(resumeId)) load(resumeId.trim()) }}>
          <Field label="Resume UUID"><input placeholder="e.g. 9e18d1a9-…" value={resumeId} onChange={(event) => setResumeId(event.target.value)} required /></Field>
          <Button icon={FolderOpen} type="submit" variant="secondary" busy={busy === 'Loading resume'} disabled={!isUuid(resumeId) || !!busy}>Load resume</Button>
        </form>
      </Panel>
    </div>
    <Panel title="Selected resume">
      {!resume ? <Empty title="No resume selected" icon={FileText}>Upload a PDF or open an existing resume to start.</Empty> : <>
        <div className="record-head"><div className="record-icon"><FileText size={26} /></div><div><h3>{resume.filename}</h3><p className="subtle-id">{resume.id}</p><p className="muted">Uploaded {dateText(resume.created_at)}</p></div><Badge tone={parsed ? 'success' : 'warning'}>{parsed ? 'Parsed' : 'Not parsed'}</Badge></div>
        <div className="actions-line"><Button icon={Sparkles} busy={busy === 'Parsing resume'} disabled={!!busy} onClick={parse}>{parsed ? 'Parse again' : 'Parse with AI'}</Button><Button icon={Database} variant="secondary" disabled={!parsed || !!busy} busy={busy === 'Generating resume embedding'} onClick={embed}>Generate embedding</Button>{resumeEmbedded && <Badge tone="success">Embedding generated</Badge>}<Button variant="ghost" disabled={!parsed || !!busy} onClick={() => navigate('match')}>Go to matching</Button></div>
        <p className="small muted mt-3">Parsing and embedding generation use OpenAI. Parsing again invalidates the previously stored embedding.</p>
        {parsed && <div className="profile-details">
          <div><h3>Professional profile</h3><p>{data.full_name || 'Name not provided'}</p>{data.professional_summary && <p className="muted">{data.professional_summary}</p>}<p className="muted">{data.years_of_experience == null ? 'Experience not determined' : `${data.years_of_experience} years of experience`}</p></div>
          <div><h3>Technical skills</h3><Skills skills={data.technical_skills || []} /></div>
          {(data.work_experience || []).length > 0 && <div><h3>Work experience</h3><div className="mini-list">{data.work_experience.map((item, index) => <div key={index}><strong>{item.job_title || 'Role'}{item.company ? ` · ${item.company}` : ''}</strong><span>{[item.start_date, item.end_date].filter(Boolean).join(' – ')}</span></div>)}</div></div>}
        </div>}
      </>}
    </Panel>
  </>
}
