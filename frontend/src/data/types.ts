/** 纯前端数据层的公共类型：与全栈版后端返回的结构保持一致，换回后端时页面不用改。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

/** 航线研判依据：结论、原因和三类记录都出自同一份依据。 */
export type RiskEvidence = {
  kind: string
  module: string
  record_id: number | null
  id: number | null
  status?: string
  登记编号?: string
  生效版本?: string
  reason: string
  record: Record<string, unknown>
}

export type RiskBasis = {
  basis_id: string
  route_id: number | null
  safe_to_navigate: boolean
  warnings: string[]
  evidence: RiskEvidence[]
  water_gauges: Record<string, unknown>[]
  weather_alerts: Record<string, unknown>[]
  season_bans: Record<string, unknown>[]
}

export type RouteSafety = {
  found: boolean
  route_id: number
  route_from?: string
  route_to?: string
  safe_to_navigate?: boolean
  warnings?: string[]
  risk_basis?: RiskBasis
  water_gauges?: Record<string, unknown>[]
  weather_alerts?: Record<string, unknown>[]
  season_bans?: Record<string, unknown>[]
}

export type TrackStep = {
  step: string
  module: string
  data: EntryRow
}

export type VoyageTrack = {
  found: boolean
  voyage_id: number
  route_id: number | null
  risk_basis: RiskBasis | null
  summary?: Record<string, string | number>
  chain?: TrackStep[]
}

export type DepartureReviewRecord = {
  序号: number
  decision: '承认' | '暂缓'
  basis_id: string
  safe_to_navigate: boolean
  risk_basis: RiskBasis
  原排期: Record<string, string>
  复核时排期: Record<string, string>
}

export type DepartureReviewResult = {
  found: boolean
  ok: boolean
  decision?: '承认' | '暂缓'
  message?: string
  risk_basis?: RiskBasis
  review?: DepartureReviewRecord
  原排期?: Record<string, string>
}

export type DepartureReviewHistory = {
  found: boolean
  voyage_id: number
  原排期?: Record<string, string>
  reviews: DepartureReviewRecord[]
}
