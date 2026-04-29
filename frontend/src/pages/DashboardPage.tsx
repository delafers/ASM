import { useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { fetchFunnel, listProcesses } from '../api/processes'
import { ApiError } from '../api/client'
import type { FunnelMetrics, Process } from '../types/api'
import { FunnelChart } from '../components/FunnelChart'
import './DashboardPage.css'

export function DashboardPage() {
  const { user, ready, logout } = useAuth()
  const [processes, setProcesses] = useState<Process[]>([])
  const [selectedId, setSelectedId] = useState<string>('')
  const [funnel, setFunnel] = useState<FunnelMetrics | null>(null)
  const [loadProc, setLoadProc] = useState(true)
  const [loadFunnel, setLoadFunnel] = useState(false)
  const [errProc, setErrProc] = useState<string | null>(null)
  const [errFunnel, setErrFunnel] = useState<string | null>(null)

  useEffect(() => {
    if (!user) return
    setLoadProc(true)
    setErrProc(null)
    listProcesses(true)
      .then((list) => {
        setProcesses(list)
        if (list.length && !selectedId) {
          setSelectedId(list[0].id)
        }
      })
      .catch((e) => {
        setErrProc(e instanceof ApiError ? e.message : 'Не удалось загрузить процессы')
      })
      .finally(() => setLoadProc(false))
  }, [user])

  useEffect(() => {
    if (!selectedId || !user) {
      setFunnel(null)
      return
    }
    setLoadFunnel(true)
    setErrFunnel(null)
    fetchFunnel(selectedId)
      .then(setFunnel)
      .catch((e) => {
        setFunnel(null)
        if (e instanceof ApiError) {
          if (e.status === 422) {
            setErrFunnel('Нет записей прогресса или этапов для этого процесса.')
          } else {
            setErrFunnel(e.message)
          }
        } else {
          setErrFunnel('Ошибка загрузки метрик')
        }
      })
      .finally(() => setLoadFunnel(false))
  }, [selectedId, user])

  if (!ready) {
    return (
      <div className="app-shell">
        <p className="muted">Загрузка…</p>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-brand">
          <strong>BPM</strong>
          <span className="muted">Воронка по этапам</span>
        </div>
        <div className="app-user">
          <span className="user-email">{user.email}</span>
          <button type="button" className="btn-ghost" onClick={logout}>
            Выйти
          </button>
        </div>
      </header>

      <main className="app-main">
        <section className="panel controls-row">
          <label className="process-select-label">
            <span>Процесс</span>
            <select
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              disabled={loadProc || processes.length === 0}
            >
              {processes.length === 0 && <option value="">— нет процессов —</option>}
              {processes.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          {errProc && <p className="inline-error">{errProc}</p>}
        </section>

        {loadFunnel && <p className="muted">Загрузка метрик…</p>}
        {errFunnel && !loadFunnel && <div className="banner-warn">{errFunnel}</div>}

        {funnel && !loadFunnel && (
          <>
            <section className="panel metrics-grid">
              <div className="metric-card">
                <span className="metric-label">P1</span>
                <span className="metric-value accent-blue">{funnel.P1.toFixed(2)}%</span>
                <span className="metric-desc">Средняя заполненность воронки</span>
              </div>
              <div className="metric-card">
                <span className="metric-label">P2</span>
                <span className="metric-value accent-green">{funnel.P2.toFixed(2)}%</span>
                <span className="metric-desc">Прошли все этапы</span>
              </div>
              <div className="metric-card">
                <span className="metric-label">a1</span>
                <span className="metric-value">
                  {funnel.a1 != null ? funnel.a1.toFixed(4) : '—'}
                </span>
                <span className="metric-desc">P1 ÷ P2</span>
              </div>
              <div className="metric-card">
                <span className="metric-label">a2</span>
                <span className="metric-value">{funnel.a2.toFixed(2)}%</span>
                <span className="metric-desc">P1 − P2</span>
              </div>
              <div className="metric-card wide">
                <span className="metric-label">Субъекты / этапы</span>
                <span className="metric-value">
                  {funnel.total_subjects} / {funnel.n_stages}
                </span>
                <span className="metric-desc">{funnel.process_name}</span>
              </div>
              <div className="metric-card wide">
                <span className="metric-label">Узкое место</span>
                <span className="metric-value text-sm">
                  {funnel.bottleneck_stage_name ?? '—'}
                </span>
                <span className="metric-desc">
                  {funnel.bottleneck_efficiency_pct != null
                    ? `${funnel.bottleneck_efficiency_pct.toFixed(2)}% на этапе`
                    : ''}
                </span>
              </div>
            </section>

            <section className="panel chart-panel">
              <h2>Эффективность по этапам</h2>
              <FunnelChart data={funnel} />
            </section>

            <section className="panel table-panel">
              <h2>Этапы и конверсии</h2>
              <div className="table-scroll">
                <table className="stages-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Этап</th>
                      <th>% субъектов</th>
                      <th>Конв. от пред.</th>
                      <th>Завершили</th>
                    </tr>
                  </thead>
                  <tbody>
                    {funnel.stages.map((s) => (
                      <tr
                        key={s.stage_id}
                        className={
                          s.stage_id === funnel.bottleneck_stage_id ? 'row-bottleneck' : ''
                        }
                      >
                        <td>{s.order_index}</td>
                        <td>{s.stage_name}</td>
                        <td>{s.efficiency_pct.toFixed(2)}%</td>
                        <td>
                          {s.conversion_from_prev_pct != null
                            ? `${s.conversion_from_prev_pct.toFixed(1)}%`
                            : '—'}
                        </td>
                        <td>
                          {s.completed_count} / {s.total_subjects}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  )
}
