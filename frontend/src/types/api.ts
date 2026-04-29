export type Process = {
  id: string
  name: string
  description: string | null
  subject_type: string
  current_version: number
  is_active: boolean
  created_by: string
  created_at: string
  updated_at: string
}

export type StageEfficiency = {
  stage_id: string
  stage_name: string
  order_index: number
  completed_count: number
  total_subjects: number
  efficiency_pct: number
  conversion_from_prev_pct: number | null
}

export type FunnelMetrics = {
  process_id: string
  process_name: string
  total_subjects: number
  n_stages: number
  P1: number
  P2: number
  a1: number | null
  a2: number
  bottleneck_stage_id: string | null
  bottleneck_stage_name: string | null
  bottleneck_efficiency_pct: number | null
  stages: StageEfficiency[]
}

export type UserMe = {
  id: string
  email: string
  full_name: string
  role: string
  is_active: boolean
  subject_id: string | null
  created_at: string
  updated_at: string
}
