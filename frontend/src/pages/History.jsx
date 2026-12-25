import { History as HistoryIcon, RefreshCw } from 'lucide-react'
import { dateText, shortId } from '../api.js'
import { Badge, Button, Empty, PageHeading, Panel } from '../components/UI.jsx'

export default function History({ matches, jobs, busy, refresh, view }) {
  const titleFor = (id) => jobs.find((job) => job.id === id)?.title || `Job ${shortId(id)}`
  return <>
    <PageHeading title="Match history" description="Review previously saved compatibility analyses." actions={<Button variant="secondary" icon={RefreshCw} disabled={!!busy} busy={busy === 'Loading match history'} onClick={refresh}>Refresh</Button>} />
    <Panel title="Saved analyses" description={`${matches.length} most recent records returned`}>
      {matches.length === 0 ? <Empty title="No saved analyses loaded" icon={HistoryIcon}>Run a match or refresh the history.</Empty> : <div className="table-wrap"><table><thead><tr><th>Job</th><th>Resume ID</th><th>Score</th><th>Coverage</th><th>Created</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>
        {matches.map((match) => <tr key={match.id}><td><b>{titleFor(match.job_id)}</b></td><td>{shortId(match.resume_id)}</td><td>{match.match_score == null ? '—' : <Badge tone="info">{match.match_score.toFixed(1)}%</Badge>}</td><td>{match.match_details?.scoring_coverage == null ? '—' : `${match.match_details.scoring_coverage.toFixed(1)}%`}</td><td>{dateText(match.created_at)}</td><td><Button variant="secondary" disabled={!!busy} onClick={() => view(match.id)}>View</Button></td></tr>)}
      </tbody></table></div>}
    </Panel>
  </>
}
