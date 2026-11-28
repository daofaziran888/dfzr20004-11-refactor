import { fetchJson, request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  DepartureReviewHistory,
  DepartureReviewResult,
  EntryRow,
  OverviewResult,
  PageResult,
  RouteSafety,
  VoyageTrack,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}?${query}`)
  if (!response.ok) throw new Error('业务数据读取失败')
  return await response.json()
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ── 航线安全研判与发航复核（跨模块编排） ─────────────────────────────

export async function loadRouteSafety(routeId: number): Promise<RouteSafety> {
  return await fetchJson<RouteSafety>(`/api/pipeline/route/${routeId}/safety`)
}

export async function loadVoyageTrack(voyageId: number): Promise<VoyageTrack> {
  return await fetchJson<VoyageTrack>(`/api/pipeline/voyage/${voyageId}/full-track`)
}

export async function loadVoyageReviews(voyageId: number): Promise<DepartureReviewHistory> {
  return await fetchJson<DepartureReviewHistory>(
    `/api/pipeline/voyage/${voyageId}/departure-reviews`,
  )
}

export async function submitDepartureReview(
  voyageId: number,
  decision?: '承认' | '暂缓',
): Promise<DepartureReviewResult> {
  const response = await request(`/api/pipeline/voyage/${voyageId}/departure-review`, {
    method: 'POST',
    body: JSON.stringify(decision ? { decision } : {}),
  })
  if (!response.ok) throw new Error(`发航复核失败：接口返回 ${response.status}`)
  return (await response.json()) as DepartureReviewResult
}
