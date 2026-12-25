import { ArrowRight, BriefcaseBusiness, FileText, GitCompareArrows, Search, Sparkles } from 'lucide-react'
import { isParsed } from '../api.js'
import { Badge, Button, Metric, PageHeading, Panel } from '../components/UI.jsx'

export default function Overview({ resume, job, jobs, match, navigate }) {
  const parsedResume = isParsed(resume)
  const parsedJob = isParsed(job)
  const steps = [
    { label: 'Upload and parse a resume', detail: parsedResume ? resume.filename : resume ? 'Uploaded — parse next' : 'Upload a PDF or load a saved UUID', done: parsedResume, icon: FileText, page: 'resume' },
    { label: 'Create and parse a job', detail: parsedJob ? job.title : job ? 'Created — parse next' : 'Select a saved job or add one', done: parsedJob, icon: BriefcaseBusiness, page: 'jobs' },
    { label: 'Analyze compatibility', detail: match ? 'A matching result is available' : 'Compare parsed skills and experience', done: !!match, icon: GitCompareArrows, page: 'match' },
  ]
  return <>
    <PageHeading title="Career workspace" description="Understand your resume, discover relevant jobs, and prepare for your next opportunity." actions={<Button icon={ArrowRight} onClick={() => navigate('match')}>Run a match</Button>} />
    <div className="hero">
      <div><div className="hero-icon"><Sparkles size={21} /></div><h2>{resume ? 'Find your next match' : 'Start with a PDF resume'}</h2><p>{resume ? 'Select a job and compare its requirements with your parsed resume.' : 'Upload a resume or load a saved record, then extract the skills and experience it demonstrates.'}</p>
        <Button variant="light" icon={resume ? BriefcaseBusiness : FileText} onClick={() => navigate(resume ? 'jobs' : 'resume')}>{resume ? 'Choose a job' : 'Manage resume'}</Button></div>
      <div className="hero-illustration" aria-hidden="true">
        <div className="hero-sheet sheet-back"><BriefcaseBusiness size={24} /><i /><i /><i /></div>
        <div className="hero-sheet sheet-front"><FileText size={27} /><i /><i /><i /><div className="hero-check"><GitCompareArrows size={25} /></div></div>
      </div>
    </div>
    <div className="metrics-grid">
      <Metric label="Selected resume" value={resume ? (parsedResume ? 'Parsed' : 'Uploaded') : 'None'} note={resume?.filename || 'Choose a resume to start'} icon={FileText} />
      <Metric label="Saved jobs" value={jobs.length} note="Up to 100 retrieved from your API" icon={BriefcaseBusiness} />
      <Metric label="Last viewed match" value={match?.match_score != null ? `${match.match_score.toFixed(1)}%` : '—'} note={match ? `Coverage: ${match.match_details?.scoring_coverage ?? '—'}%` : 'Run your first analysis'} icon={GitCompareArrows} />
    </div>
    <div className="two-col">
      <Panel title="Your workflow" description="Complete these steps to produce an analysis.">
        <div className="workflow-list">
          {steps.map((step) => <button key={step.page} className="workflow-row" onClick={() => navigate(step.page)}>
            <span className="workflow-icon"><step.icon size={20} /></span>
            <span className="workflow-copy"><b>{step.label}</b><small>{step.detail}</small></span>
            {step.done ? <Badge tone="success">Ready</Badge> : <ArrowRight size={18} className="muted" />}
          </button>)}
        </div>
      </Panel>
      <Panel title="Discover jobs" description="Find positions that use related technologies and terminology.">
        <div className="feature-box"><Search size={30} /><h3>Semantic job search</h3><p>Search using natural language or your stored resume embedding. Review relevant jobs, then run a qualification match.</p>
          <Button icon={Search} variant="secondary" onClick={() => navigate('search')}>Search saved jobs</Button></div>
      </Panel>
    </div>
  </>
}
