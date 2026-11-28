<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button
              v-if="pipelineLabels[meta.key]"
              class="link"
              type="button"
              :data-testid="`view-${row.id}`"
              @click="loadPipeline(row)"
            >
              查看{{ pipelineLabels[meta.key].label }}
            </button>
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" required />
        </label>
        <!-- 跨模块引用字段输入 -->
        <label v-for="ref in refFields" :key="ref" class="create-field">
          <span>{{ ref }}</span>
          <input v-model="createValues[ref]" :data-testid="`create-${ref}`" :placeholder="`关联${ref}`" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <div v-if="showPipeline && pipelineData" class="risk-panel" data-testid="pipeline-panel">
      <header class="panel-head">
        <h3>{{ pipelineLabels[meta.key].label }}</h3>
        <button class="btn ghost" type="button" data-testid="close-pipeline" @click="closePipeline">
          收起
        </button>
      </header>

      <template v-if="pipelineData.found">
        <!-- 航线安全状态：结论、原因和三类记录同出一份依据 -->
        <template v-if="safetyView">
          <p class="risk-verdict" :class="safetyView.safe ? 'safe' : 'unsafe'" data-testid="safety-verdict">
            {{ safetyView.safe ? '可通航' : '不可通航' }}
            <span class="basis-id">依据 {{ safetyView.basisId }}</span>
          </p>
          <ul v-if="safetyView.warnings.length" class="risk-warnings" data-testid="safety-warnings">
            <li v-for="warning in safetyView.warnings" :key="warning">{{ warning }}</li>
          </ul>
          <p v-else class="panel-muted">本次研判未发现风险依据。</p>
        </template>

        <!-- 航次全程跟踪：按原先位置列出三类记录，风险依据取统一研判结果 -->
        <template v-if="trackView">
          <p class="panel-muted">
            航次 {{ trackView.voyageNo }} · 共 {{ trackView.stepCount }} 步
            <span v-if="trackView.basisId" class="basis-id">风险依据 {{ trackView.basisId }}</span>
          </p>
          <ul class="risk-warnings" data-testid="track-risk">
            <li v-for="warning in trackView.warnings" :key="warning">{{ warning }}</li>
          </ul>
          <div v-for="group in trackView.riskRecords" :key="group.module" class="track-group">
            <h4>{{ group.step }}</h4>
            <table class="data-table">
              <thead>
                <tr>
                  <th v-for="field in group.fields" :key="field">{{ field }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in group.rows" :key="String(item.id)">
                  <td v-for="field in group.fields" :key="field">{{ item[field] ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-if="!trackView.riskRecords.length" class="panel-muted">该航线没有水位、预警或禁限航记录。</p>
        </template>

        <!-- 发航复核：凭统一依据承认或暂缓，保留原排期与每次复核结论 -->
        <template v-if="meta.key === 'voyage'">
          <section class="review-block" data-testid="departure-review">
            <h4>发航复核</h4>
            <p v-if="reviewHistory?.['原排期']" class="panel-muted">
              原排期：{{ formatSchedule(reviewHistory['原排期']) }}
            </p>
            <p v-if="reviewMessage" class="panel-muted" data-testid="review-message">{{ reviewMessage }}</p>
            <div class="page-actions">
              <button class="btn primary" type="button" data-testid="review-admit" @click="submitReview('承认')">
                承认发航
              </button>
              <button class="btn" type="button" data-testid="review-hold" @click="submitReview('暂缓')">
                暂缓发航
              </button>
            </div>
            <table v-if="reviewHistory?.reviews?.length" class="data-table" data-testid="review-history">
              <thead>
                <tr><th>次序</th><th>结论</th><th>依据指纹</th><th>风险原因</th><th>复核时排期</th></tr>
              </thead>
              <tbody>
                <tr v-for="item in reviewHistory.reviews" :key="item.序号">
                  <td>{{ item.序号 }}</td>
                  <td>{{ item.decision }}</td>
                  <td>{{ item.basis_id }}</td>
                  <td>{{ item.risk_basis.warnings.join('；') || '无' }}</td>
                  <td>{{ formatSchedule(item.复核时排期) }}</td>
                </tr>
              </tbody>
            </table>
          </section>
        </template>
      </template>
      <p v-else class="panel-muted">没有查到对应记录。</p>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  loadVoyageReviews,
  moduleMeta,
  runAction as applyAction,
  submitDepartureReview,
} from '@/api/backend-service'
import { fetchJson } from '@/api/client'
import type {
  DepartureReviewHistory,
  EntryRow,
  RouteSafety,
  TrackStep,
  VoyageTrack,
} from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})

// 跨模块引用字段（从模块配置读取）
const refFieldMap: Record<string, string[]> = {
  vessel: [],
  crew: ['vessel_id'],
  route: [],
  voyage: ['vessel_id', 'route_id'],
  lock_booking: ['voyage_id'],
  cargo_manifest: ['voyage_id'],
  load_plan: ['voyage_id', 'cargo_manifest_id'],
  fuel_supply: ['vessel_id', 'voyage_id'],
  port_berth: ['vessel_id', 'voyage_id'],
  water_gauge: ['route_id'],
  weather_alert: ['route_id'],
  cargo_damage: ['voyage_id', 'cargo_manifest_id'],
  maintenance: ['vessel_id'],
  toll_fee: ['voyage_id', 'vessel_id'],
  ais_track: ['voyage_id', 'vessel_id'],
  incident_log: ['voyage_id', 'route_id'],
  discharge: ['voyage_id', 'cargo_manifest_id'],
  season_ban: ['route_id'],
}
const refFields = computed(() => refFieldMap[meta.key] ?? [])

// Pipeline 面板：每个入口只请求自己那份编排结果，不再共用 /full-track。
const pipelineLabels: Record<string, { label: string; path: string; suffix: string }> = {
  voyage: { label: '航次全程跟踪', path: '/api/pipeline/voyage/', suffix: '/full-track' },
  vessel: { label: '船舶运营全景', path: '/api/pipeline/vessel/', suffix: '/panorama' },
  cargo_damage: { label: '货损追溯链', path: '/api/pipeline/damage/', suffix: '/trace' },
  route: { label: '航线安全状态', path: '/api/pipeline/route/', suffix: '/safety' },
  cargo_manifest: { label: '运单装卸核验', path: '/api/pipeline/manifest/', suffix: '/delivery-check' },
}

const pipelineData = ref<Record<string, unknown> | null>(null)
const showPipeline = ref(false)
const pipelineVoyageId = ref<number | null>(null)
const reviewHistory = ref<DepartureReviewHistory | null>(null)
const reviewMessage = ref('')

async function loadPipeline(row: EntryRow) {
  const info = pipelineLabels[meta.key]
  if (!info) return
  try {
    pipelineData.value = await fetchJson(`${info.path}${row.id}${info.suffix}`)
    pipelineVoyageId.value = meta.key === 'voyage' ? Number(row.id) : null
    showPipeline.value = true
    reviewMessage.value = ''
    await loadReviews()
  } catch {
    pipelineData.value = null
    showPipeline.value = false
  }
}

function closePipeline() {
  showPipeline.value = false
  pipelineData.value = null
  pipelineVoyageId.value = null
  reviewHistory.value = null
}

async function loadReviews() {
  if (meta.key !== 'voyage' || pipelineVoyageId.value === null) return
  try {
    reviewHistory.value = await loadVoyageReviews(pipelineVoyageId.value)
  } catch {
    reviewHistory.value = null
  }
}

// 航线安全状态：结论、原因、依据指纹一起展示，都来自同一份研判结果。
const safetyView = computed(() => {
  if (meta.key !== 'route' || !pipelineData.value) return null
  const data = pipelineData.value as unknown as RouteSafety
  if (!data.found) return null
  return {
    safe: Boolean(data.safe_to_navigate),
    warnings: data.warnings ?? [],
    basisId: data.risk_basis?.basis_id ?? '',
  }
})

const RISK_MODULES = ['water_gauge', 'weather_alert', 'season_ban'] as const
const RISK_STEP_NAMES: Record<string, string> = {
  water_gauge: '水位监测',
  weather_alert: '气象预警',
  season_ban: '禁限航管理',
}

function recordFields(row: Record<string, unknown>): string[] {
  return Object.keys(row).filter(
    (key) => !['id', 'status', 'pending', 'abnormal', 'route_id'].includes(key),
  )
}

// 航次全程跟踪：三类记录仍按原先的步骤位置展示，风险依据取统一研判结果。
const trackView = computed(() => {
  if (meta.key !== 'voyage' || !pipelineData.value) return null
  const data = pipelineData.value as unknown as VoyageTrack
  if (!data.found) return null
  const chain: TrackStep[] = data.chain ?? []
  const riskRecords = RISK_MODULES.map((module) => {
    const rows = chain
      .filter((step) => step.module === module)
      .map((step) => step.data as unknown as Record<string, unknown>)
    return {
      module,
      step: RISK_STEP_NAMES[module],
      rows,
      fields: rows.length ? recordFields(rows[0]) : [],
    }
  }).filter((group) => group.rows.length)
  return {
    voyageNo: String(data.summary?.voyage_no ?? ''),
    stepCount: Number(data.summary?.step_count ?? chain.length),
    basisId: data.risk_basis?.basis_id ?? '',
    warnings: data.risk_basis?.warnings ?? [],
    riskRecords,
  }
})

function formatSchedule(schedule: Record<string, string> | null | undefined): string {
  if (!schedule) return '—'
  return Object.entries(schedule)
    .map(([key, value]) => `${key} ${value ?? '—'}`)
    .join(' / ')
}

async function submitReview(decision: '承认' | '暂缓') {
  if (pipelineVoyageId.value === null) return
  reviewMessage.value = ''
  try {
    const result = await submitDepartureReview(pipelineVoyageId.value, decision)
    reviewMessage.value = result.ok
      ? `第 ${result.review?.序号 ?? ''} 次复核：${result.decision}（依据 ${result.review?.basis_id ?? ''}）`
      : result.message ?? '发航复核未通过'
    await loadReviews()
    await reload()
  } catch (error) {
    reviewMessage.value = error instanceof Error ? error.message : '发航复核失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

// 覆盖原 runAction 以显示 pipeline 提示
async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    // 执行成功后尝试刷新 pipeline 数据
    if (pipelineLabels[meta.key]) {
      await loadPipeline(row)
    }
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === meta.statuses[meta.statuses.length - 1]).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function reload() {
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.risk-panel {
  margin-top: 16px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px 16px;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.panel-head h3 { margin: 0; font-size: 15px; }
.panel-muted { color: var(--muted); font-size: 13px; }
.risk-verdict { font-size: 15px; font-weight: 600; margin: 8px 0; }
.risk-verdict.safe { color: #15803d; }
.risk-verdict.unsafe { color: #b42318; }
.basis-id { font-size: 12px; font-weight: 400; color: var(--muted); margin-left: 8px; }
.risk-warnings { margin: 6px 0 10px; padding-left: 18px; font-size: 13px; }
.track-group { margin-top: 12px; }
.track-group h4 { margin: 0 0 6px; font-size: 13px; }
.review-block { margin-top: 16px; border-top: 1px solid var(--border); padding-top: 12px; }
.review-block h4 { margin: 0 0 8px; font-size: 14px; }
.review-block .data-table { margin-top: 10px; }
</style>