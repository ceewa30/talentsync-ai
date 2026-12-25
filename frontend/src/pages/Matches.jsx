import { useState } from 'react'
import { BriefcaseBusiness, FileText, GitCompareArrows, Sparkles } from 'lucide-react'
import { dateText, isParsed, shortId } from '../api.js'
import { Badge, Button, Empty, PageHeading, Panel, ScoreBar, Skills } from '../components/UI.jsx'

export function MatchResult({ result }) {
  const d = result.match_details || {}
  const score = result.match_score
  const rec = result.recommendations
  const groups = [
    ['Strengths', rec?.strengths],
    ['Skill gaps', rec?.skill_gaps],
    ['Resume improvements', rec?.resume_improvements],
    ['Learning recommendations', rec?.learning_recommendations],
    ['Interview preparation', rec?.interview_preparation],
  ]
  return <div className="result-stack">
    <Panel title="Compatibility analysis" description={`Saved ${dateText(result.created_at)} · Scoring version ${result.scoring_version || '—'}`}>
      <div className="score-summary">
        <div className="score-ring" style={{ '--progress': `${score == null ? 0 : Math.max(0, Math.min(100, score))}%` }}>
          <div><strong>{score == null ? '—' : `${score.toFixed(1)}%`}</strong><span>Compatibility</span></div>
        </div>
        <div className="score-breakdown">
          <ScoreBar label="Required skills" value={d.required_skill_score} />
          <ScoreBar label="Preferred skills" value={d.preferred_skill_score} tone="blue" />
          <ScoreBar label="Experience" value={d.experience_score} tone="violet" note={d.experience_status ? d.experience_status.replaceAll('_', ' ') : undefined} />
          <ScoreBar label="Scoring coverage" value={d.scoring_coverage} tone="amber" note="How much of the applicable criteria was evaluated." />
        </div>
      </div>
      <p className="result-note">Score reflects the evaluated criteria, not a probability of being hired. Missing skills mean they were not evidenced in the parsed resume.</p>
      <div className="match-ids"><span>Resume: {shortId(result.resume_id)}</span><span>Job: {shortId(result.job_id)}</span><span>Match: {shortId(result.id)}</span></div>
    </Panel>
    <div className="two-col two-col-top">
      <Panel title="Matched skills"><div className="skill-group"><h3>Required</h3><Skills tone="success" skills={d.matched_required_skills || []} empty="No required skills matched." /></div><div className="skill-group"><h3>Preferred</h3><Skills tone="success" skills={d.matched_preferred_skills || []} empty="No preferred skills matched." /></div></Panel>
      <Panel title="Skill gaps"><div className="skill-group"><h3>Required</h3><Skills tone="warning" skills={d.missing_required_skills || []} empty="No unevidenced required skills listed." /></div><div className="skill-group"><h3>Preferred</h3><Skills tone="warning" skills={d.missing_preferred_skills || []} empty="No unevidenced preferred skills listed." /></div></Panel>
    </div>
    <Panel title="AI recommendations" description="Career development suggestions for the candidate.">
      {rec ? <><p className="recommendation-summary">{rec.summary}</p><div className="recommendations-grid">{groups.filter(([,items]) => items?.length).map(([label, items]) => <div key={label}><h3>{label}</h3><ul>{items.map((item, index) => <li key={index}>{item}</li>)}</ul></div>)}</div></> : <Empty title="No AI recommendations saved" icon={Sparkles}>The feature may have been disabled, or the provider may have been unavailable. The deterministic score is still available.</Empty>}
    </Panel>
  </div>
}

export default function Matches({ resume, job, result, busy, generate, navigate }) {
  const [recommendations, setRecommendations] = useState(false)
  const ready = isParsed(resume) && isParsed(job)
  const historical = result && (result.resume_id !== resume?.id || result.job_id !== job?.id)
  return <>
    <PageHeading title="Resume matching" description="Compare the selected resume and job using your deterministic scoring engine." />
    <Panel title="New analysis">
      <div className="selection-grid">
        <div className="selection"><FileText size={21} /><div><span>Resume</span><b>{resume?.filename || 'No resume selected'}</b><Badge tone={isParsed(resume) ? 'success' : 'warning'}>{isParsed(resume) ? 'Parsed' : 'Not ready'}</Badge></div><Button variant="ghost" onClick={() => navigate('resume')}>Change</Button></div>
        <div className="selection"><BriefcaseBusiness size={21} /><div><span>Job</span><b>{job?.title || 'No job selected'}</b><Badge tone={isParsed(job) ? 'success' : 'warning'}>{isParsed(job) ? 'Parsed' : 'Not ready'}</Badge></div><Button variant="ghost" onClick={() => navigate('jobs')}>Change</Button></div>
      </div>
      <div className="match-controls"><label className="check-line"><input type="checkbox" checked={recommendations} onChange={(event) => setRecommendations(event.target.checked)} /><span><b>Generate AI recommendations</b><small>Optional additional OpenAI API request.</small></span></label><Button icon={GitCompareArrows} disabled={!ready || !!busy} busy={busy === 'Generating match'} onClick={() => generate(recommendations)}>Analyze match</Button></div>
      {!ready && <p className="small muted">Select and parse both records before matching.</p>}
    </Panel>
    {historical && <div className="notice notice-info">Viewing a saved analysis that may refer to different records than your current selection.</div>}
    {result ? <MatchResult result={result} /> : <Panel><Empty title="Your match report will appear here" icon={GitCompareArrows}>Analyze the selected resume and job to see the score breakdown, relevant skills, and learning opportunities.</Empty></Panel>}
  </>
}
