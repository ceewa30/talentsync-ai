import { useEffect, useState } from 'react'
import {
  BriefcaseBusiness, CheckCircle2, ChevronRight, CircleAlert, FileText, GitCompareArrows,
  History as HistoryIcon, LayoutDashboard, Menu, RefreshCw, Search as SearchIcon, X,
} from 'lucide-react'
import { api } from './api.js'
import { Status } from './components/UI.jsx'
import AccountMenu from './components/AccountMenu.jsx'
import Overview from './pages/Overview.jsx'
import Resumes from './pages/Resumes.jsx'
import Jobs from './pages/Jobs.jsx'
import Matches from './pages/Matches.jsx'
import Search from './pages/Search.jsx'
import History from './pages/History.jsx'

const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'resume', label: 'Resumes', icon: FileText },
  { id: 'jobs', label: 'Jobs', icon: BriefcaseBusiness },
  { id: 'match', label: 'Resume matching', icon: GitCompareArrows },
  { id: 'search', label: 'Semantic search', icon: SearchIcon },
  { id: 'history', label: 'Match history', icon: HistoryIcon },
]

function App() {
  const [page, setPage] = useState('overview')
  const [menuOpen, setMenuOpen] = useState(false)
  const [connection, setConnection] = useState('checking')
  const [resume, setResume] = useState(null)
  const [job, setJob] = useState(null)
  const [jobs, setJobs] = useState([])
  const [resumeEmbedded, setResumeEmbedded] = useState(false)
  const [jobEmbedded, setJobEmbedded] = useState(false)
  const [result, setResult] = useState(null)
  const [matches, setMatches] = useState([])
  const [searchResults, setSearchResults] = useState([])
  const [hasSearched, setHasSearched] = useState(false)
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    api.health(controller.signal).then(() => setConnection('online')).catch((err) => {
      if (err.name !== 'AbortError') setConnection('offline')
    })
    api.listJobs(controller.signal).then(setJobs).catch((err) => {
      if (err.name !== 'AbortError') setNotice({ status: 'error', message: `Saved jobs could not be loaded: ${err.message}` })
    })
    return () => controller.abort()
  }, [])

  const navigate = (id) => {
    setPage(id)
    setMenuOpen(false)
    if (id === 'history') void refreshHistory()
  }

  async function run(label, operation, message) {
    setBusy(label)
    setNotice(null)
    try {
      const value = await operation()
      if (message) setNotice({ status: 'success', message })
      return value
    } catch (error) {
      setNotice({ status: 'error', message: error.message || 'Something went wrong.' })
      return undefined
    } finally {
      setBusy('')
    }
  }

  const setSelectedResume = (value) => {
    setResume(value)
    setResumeEmbedded(false)
    setResult(null)
  }
  const setSelectedJob = (value) => {
    setJob(value)
    setJobEmbedded(false)
    setResult(null)
  }

  const upsertJob = (value) => setJobs((old) => {
    const alreadyPresent = old.some((item) => item.id === value.id)
    return alreadyPresent ? old.map((item) => item.id === value.id ? value : item) : [value, ...old].slice(0, 100)
  })

  const upload = (file) => run('Uploading resume', async () => {
    const value = await api.uploadResume(file)
    setSelectedResume(value)
    return value
  }, 'Resume uploaded. Parse it with AI to continue.')

  const loadResume = (id) => run('Loading resume', async () => {
    const value = await api.getResume(id)
    setSelectedResume(value)
    return value
  }, 'Resume loaded.')

  const parseResume = () => run('Parsing resume', async () => {
    const value = await api.parseResume(resume.id)
    setSelectedResume(value)
    return value
  }, 'Resume parsed successfully.')

  const embedResume = () => run('Generating resume embedding', async () => {
    const value = await api.embedResume(resume.id)
    setResumeEmbedded(true)
    return value
  }, 'Resume embedding saved.')

  const createJob = (payload) => run('Creating job', async () => {
    const value = await api.createJob(payload)
    setSelectedJob(value)
    upsertJob(value)
    return value
  }, 'Job saved. Extract its requirements to continue.')

  const selectJob = (id) => run('Loading job', async () => {
    const value = await api.getJob(id)
    setSelectedJob(value)
    upsertJob(value)
    return value
  })

  const parseJob = () => run('Parsing job', async () => {
    const value = await api.parseJob(job.id)
    setSelectedJob(value)
    upsertJob(value)
    return value
  }, 'Job requirements extracted successfully.')

  const embedJob = () => run('Generating job embedding', async () => {
    const value = await api.embedJob(job.id)
    setJobEmbedded(true)
    return value
  }, 'Job embedding saved.')

  const refreshJobs = () => run('Refreshing jobs', async () => setJobs(await api.listJobs()))

  const generate = (withRecommendations) => run('Generating match', async () => {
    const value = await api.createMatch(resume.id, job.id, withRecommendations)
    setResult(value)
    return value
  }, 'Compatibility analysis saved.')

  const doSearch = (query, limit) => run('Searching jobs', async () => {
    const value = await api.searchJobs(query, limit)
    setSearchResults(value)
    setHasSearched(true)
    return value
  })

  const recommend = (limit) => run('Finding jobs for resume', async () => {
    const value = await api.recommendJobs(resume.id, limit)
    setSearchResults(value)
    setHasSearched(true)
    return value
  })

  const refreshHistory = () => run('Loading match history', async () => setMatches(await api.listMatches()))

  const viewMatch = (id) => run('Loading saved match', async () => {
    const value = await api.getMatch(id)
    setResult(value)
    setPage('match')
    return value
  })

  async function checkApi() {
    setConnection('checking')
    try {
      await api.health()
      setConnection('online')
    } catch {
      setConnection('offline')
    }
  }

  const connLabel = connection === 'online' ? 'API connected' : connection === 'checking' ? 'Checking API' : 'API unavailable'
  return <div className="app-shell">
    {menuOpen && <button className="mobile-scrim" onClick={() => setMenuOpen(false)} aria-label="Close navigation" />}
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
      <a href="#overview" className="brand" onClick={(e) => { e.preventDefault(); if (!busy) navigate('overview') }}><div className="brand-icon"><GitCompareArrows size={25} strokeWidth={2.4} /></div><span>TalentSync<span className="brand-ai"> AI</span><small>Career workspace</small></span></a>
      <nav aria-label="Main navigation">{navigation.map((item) => <button key={item.id} aria-current={page === item.id ? 'page' : undefined} className={`nav-item ${page === item.id ? 'active' : ''}`} disabled={!!busy} onClick={() => navigate(item.id)}><item.icon size={19} /><span>{item.label}</span>{page === item.id && <ChevronRight size={15}/>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="sidebar-backend"><span className={`status-dot ${connection}`} />{connLabel}</div><a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">FastAPI documentation ↗</a></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={22} /></button><span>Workspace</span><ChevronRight size={15} /><strong>{navigation.find((item) => item.id === page)?.label}</strong></div>
        <div className="topbar-actions"><button className={`connection-button ${connection}`} onClick={checkApi} disabled={connection === 'checking' || !!busy} title="Recheck API connectivity">{connection === 'online' ? <CheckCircle2 size={17} /> : connection === 'offline' ? <CircleAlert size={17} /> : <RefreshCw size={17} className="animate-spin" />}{connLabel}</button><AccountMenu /></div></header>
      <main className="main-content">
        {connection === 'offline' && <div className="notice notice-info"><CircleAlert size={18} /><span>Backend unavailable. Start FastAPI on port 8000 and click the connection status to retry.</span></div>}
        {notice && <div className="dismissible"><Status status={notice.status}>{notice.message}</Status><button aria-label="Dismiss notification" onClick={() => setNotice(null)}><X size={16} /></button></div>}
        {busy && <div className="busy-line" role="status"><RefreshCw size={15} className="animate-spin" />{busy}…</div>}
        {page === 'overview' && <Overview resume={resume} job={job} jobs={jobs} match={result} navigate={navigate} />}
        {page === 'resume' && <Resumes resume={resume} resumeEmbedded={resumeEmbedded} busy={busy} upload={upload} load={loadResume} parse={parseResume} embed={embedResume} navigate={navigate} />}
        {page === 'jobs' && <Jobs job={job} jobs={jobs} jobEmbedded={jobEmbedded} busy={busy} create={createJob} select={selectJob} parse={parseJob} embed={embedJob} refresh={refreshJobs} navigate={navigate} />}
        {page === 'match' && <Matches resume={resume} job={job} result={result} busy={busy} generate={generate} navigate={navigate} />}
        {page === 'search' && <Search resume={resume} results={searchResults} hasSearched={hasSearched} busy={busy} search={doSearch} recommend={recommend} select={selectJob} navigate={navigate} />}
        {page === 'history' && <History matches={matches} jobs={jobs} busy={busy} refresh={refreshHistory} view={viewMatch} />}
      </main>
    </div>
  </div>
}

export default App
