import { useState } from 'react'
import { ArrowRight, BriefcaseBusiness, FileText, Search as SearchIcon } from 'lucide-react'
import { Badge, Button, Empty, PageHeading, Panel } from '../components/UI.jsx'

export default function Search({ resume, results, hasSearched, busy, search, recommend, select, navigate }) {
  const [query, setQuery] = useState('')
  const [limit, setLimit] = useState(10)
  return <>
    <PageHeading title="Semantic job search" description="Discover relevant jobs in your own indexed job database, not external job boards." />
    <Panel title="Search jobs" description="Search by related technology, expertise, or job role.">
      <form onSubmit={(event) => { event.preventDefault(); if (query.trim()) search(query.trim(), limit) }}>
        <div className="search-input"><SearchIcon size={21} /><input aria-label="Natural-language search query" value={query} onChange={(event) => setQuery(event.target.value)} required maxLength={2000} placeholder="e.g. Python backend services with AI integration" /><Button icon={SearchIcon} type="submit" disabled={!!busy || !query.trim()} busy={busy === 'Searching jobs'}>Search</Button></div>
      </form>
      <div className="search-controls"><label>Results <select value={limit} onChange={(event) => setLimit(Number(event.target.value))}>{[5,10,20,50].map((n) => <option key={n}>{n}</option>)}</select></label><Button variant="secondary" icon={FileText} disabled={!resume || !!busy} busy={busy === 'Finding jobs for resume'} onClick={() => recommend(limit)}>Find jobs for selected resume</Button></div>
      <p className="small muted mt-3">Text search calls OpenAI; resume-based search uses a stored embedding. Generate the job and resume embeddings in their workspace first.</p>
    </Panel>
    <Panel title="Search results" description={hasSearched ? `${results.length} relevant jobs returned by your API.` : 'Generate a search to see related jobs.'}>
      {results.length ? <div className="search-results">{results.map((item) => <div className="search-row" key={item.job_id}>
        <span className="job-icon"><BriefcaseBusiness size={22} /></span><div className="search-row-copy"><h3>{item.title}</h3><p>{[item.company, item.location].filter(Boolean).join(' · ') || 'No company or location'}</p><span className="muted small">{item.job_id}</span></div>
        <div className="similarity"><Badge tone="info">{item.cosine_similarity?.toFixed(3) ?? '—'}</Badge><span>Cosine similarity</span></div>
        <Button variant="secondary" disabled={!!busy} icon={ArrowRight} onClick={async () => { if (await select(item.job_id)) navigate('match') }}>Compare</Button>
      </div>)}</div> : <Empty title={hasSearched ? 'No indexed jobs returned' : 'Ready to search'} icon={SearchIcon}>{hasSearched ? 'Check that saved jobs have current embeddings before searching again.' : 'Enter a query or search using your selected resume.'}</Empty>}
      <p className="small muted">Semantic similarity measures related meaning; it is not a compatibility score or a hiring probability.</p>
    </Panel>
  </>
}
