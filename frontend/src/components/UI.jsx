import { AlertCircle, ArrowRight, CheckCircle2, LoaderCircle, Inbox } from 'lucide-react'

export function Button({ children, icon: Icon, variant = 'primary', busy = false, className = '', disabled, ...props }) {
  return <button className={`btn btn-${variant} ${className}`} disabled={disabled || busy} {...props}>
    {busy ? <LoaderCircle size={17} className="animate-spin" /> : Icon ? <Icon size={17} /> : null}
    {children}
  </button>
}

export function Panel({ title, description, actions, children, className = '' }) {
  return <section className={`panel ${className}`}>
    {title && <div className="panel-head"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{actions && <div className="panel-actions">{actions}</div>}</div>}
    {children}
  </section>
}

export function PageHeading({ title, description, actions }) {
  return <div className="page-heading">
    <div><h1>{title}</h1><p>{description}</p></div>
    {actions && <div className="heading-actions">{actions}</div>}
  </div>
}

export function Badge({ children, tone = 'neutral' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

export function Empty({ title, children, icon: Icon = Inbox, action, onAction }) {
  return <div className="empty"><div className="empty-icon"><Icon size={24} /></div><h3>{title}</h3>{children && <p>{children}</p>}
    {action && <Button variant="secondary" icon={ArrowRight} onClick={onAction}>{action}</Button>}</div>
}

export function Status({ status, children }) {
  return <div role={status === 'error' ? 'alert' : 'status'} className={`notice notice-${status}`}>
    {status === 'error' ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}
    <span>{children}</span>
  </div>
}

export function Skills({ skills = [], tone = 'neutral', empty = 'No skills returned.' }) {
  return skills.length ? <div className="skills">{skills.map((skill, index) => <Badge key={`${skill}-${index}`} tone={tone}>{skill}</Badge>)}</div>
    : <p className="muted">{empty}</p>
}

export function Field({ label, children, hint }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>
}

export function Metric({ label, value, note, icon: Icon }) {
  return <div className="metric">
    <div className="metric-label">{label}{Icon && <Icon size={19} />}</div>
    <strong>{value}</strong>
    <p>{note}</p>
  </div>
}

export function ScoreBar({ label, value, tone = 'teal', note }) {
  const score = value == null ? null : Math.max(0, Math.min(100, Number(value)))
  return <div className="score-bar">
    <div><span>{label}</span><b>{score == null ? 'Not evaluated' : `${score.toFixed(1)}%`}</b></div>
    <div className="bar-track" role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={score ?? undefined}>
      <div className={`bar-fill ${tone}`} style={{ width: `${score ?? 0}%` }} />
    </div>
    {note && <p>{note}</p>}
  </div>
}
