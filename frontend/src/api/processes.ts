import { apiFetch } from './client'
import type { FunnelMetrics, Process } from '../types/api'

export async function listProcesses(activeOnly = true): Promise<Process[]> {
  const q = activeOnly ? '?active_only=true' : '?active_only=false'
  return apiFetch<Process[]>(`/api/v1/processes/${q}`)
}

export async function fetchFunnel(processId: string): Promise<FunnelMetrics> {
  return apiFetch<FunnelMetrics>(`/api/v1/analytics/processes/${processId}/funnel`)
}
