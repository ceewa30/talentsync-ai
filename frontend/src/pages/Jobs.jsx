import { useState } from 'react'
import { BriefcaseBusiness, Database, Plus, RefreshCw, Sparkles } from 'lucide-react'
import { dateText, isParsed } from '../api.js'
import { Badge, Button, Empty, Field, PageHeading, Panel, Skills } from '../components/UI.jsx'

export default function Jobs({ job, jobs, jobEmbedded, busy, create, select, parse, embed, refresh, navigate }) {
  const [form, setForm] = useState({ title: '', company: '', location: '', description: '' })
  const parsed = isParsed(job)
  const data = job?.parsed_data || {}
  const change = (event) => setForm((old) => ({ ...old, [event.target.name]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault()
    const created = await create({ title: form.title.trim(), company: form.company.trim() || null, location: form.location.trim() || null, description: form.description.trim() })
    if (created) setForm({ title: '', company: '', location: '', description: '' })
  }
  return <>
    <PageHeading title="Job workspace" description="Manage saved jobs and extract required and preferred qualifications." actions={<Button variant="secondary" icon={RefreshCw} onClick={refresh} disabled={!!busy} busy={busy === 'Refreshing jobs'}>Refresh</Button>} />
    <div className="two-col two-col-top job-columns">
      <Panel title="Add job description">
        <form onSubmit={submit} className="form-stack">
          <Field label="Job title"><input name="title" value={form.title} onChange={change} required maxLength={255} placeholder="Senior Python Developer" /></Field>
          <div className="form-grid"><Field label="Company"><input name="company" value={form.company} onChange={change} maxLength={255} placeholder="Optional" /></Field><Field label="Location"><input name="location" value={form.location} onChange={change} maxLength={255} placeholder="Optional" /></Field></div>
          <Field label="Job description" hint="At least 20 characters."><textarea name="description" rows={6} value={form.description} onChange={change} required minLength={20} maxLength={50000} placeholder="Paste the job requirements here…" /></Field>
          <Button icon={Plus} type="submit" disabled={!!busy || !form.title.trim() || form.description.trim().length < 20} busy={busy === 'Creating job'}>Save job</Button>
        </form>
      </Panel>
      <Panel title="Saved jobs" description={`${jobs.length} records retrieved`}>
        {jobs.length === 0 ? <Empty title="No jobs loaded" icon={BriefcaseBusiness}>Create a job description or refresh to load existing records.</Empty> :
          <div className="job-list">{jobs.map((item) => <button key={item.id} className={`job-row ${job?.id === item.id ? 'selected' : ''}`} disabled={!!busy} onClick={() => select(item.id)}>
            <span className="job-icon"><BriefcaseBusiness size={19} /></span><span className="job-copy"><b>{item.title}</b><small>{[item.company, item.location].filter(Boolean).join(' · ') || 'No company or location'}</small></span><Badge tone={isParsed(item) ? 'success' : 'neutral'}>{isParsed(item) ? 'Parsed' : 'New'}</Badge>
          </button>)}</div>}
      </Panel>
    </div>
    <Panel title="Selected job">
      {!job ? <Empty title="No job selected" icon={BriefcaseBusiness}>Select a saved job or create one above.</Empty> : <>
        <div className="record-head"><div className="record-icon"><BriefcaseBusiness size={26} /></div><div><h3>{job.title}</h3><p>{[job.company, job.location].filter(Boolean).join(' · ')}</p><p className="subtle-id">{job.id}</p><p className="muted">{dateText(job.created_at)}</p></div><Badge tone={parsed ? 'success' : 'warning'}>{parsed ? 'Parsed' : 'Not parsed'}</Badge></div>
        <div className="actions-line"><Button icon={Sparkles} busy={busy === 'Parsing job'} disabled={!!busy} onClick={parse}>{parsed ? 'Parse again' : 'Extract requirements'}</Button><Button icon={Database} variant="secondary" busy={busy === 'Generating job embedding'} disabled={!parsed || !!busy} onClick={embed}>Generate embedding</Button>{jobEmbedded && <Badge tone="success">Embedding generated</Badge>}<Button variant="ghost" disabled={!parsed || !!busy} onClick={() => navigate('match')}>Use in match</Button></div>
        {parsed && <div className="profile-details">
          {data.job_summary && <div><h3>Job summary</h3><p>{data.job_summary}</p></div>}
          <div><h3>Required skills</h3><Skills skills={data.required_skills || []} /></div>
          <div><h3>Preferred skills</h3><Skills skills={data.preferred_skills || []} /></div>
          <div><h3>Minimum overall experience</h3><p>{data.minimum_years_of_experience == null ? 'Not specified' : `${data.minimum_years_of_experience} years`}</p></div>
        </div>}
        <details className="job-description"><summary>Original job description</summary><p>{job.description}</p></details>
      </>}
    </Panel>
  </>
}
