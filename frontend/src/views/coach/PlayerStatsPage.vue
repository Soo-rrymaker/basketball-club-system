<template>
  <div class="player-stats-page">
    <div class="page-header">
      <h2>球员数据</h2>
      <p>查看和分析球员的比赛数据</p>
    </div>

    <el-card class="filter-card">
      <el-form :inline="true" :model="filterForm">
        <el-form-item label="球员">
          <el-select v-model="filterForm.player" placeholder="请选择球员" clearable filterable>
            <el-option label="全部" value="" />
            <el-option v-for="player in players" :key="player.id" :label="player.name" :value="player.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="球队">
          <el-select v-model="filterForm.team" placeholder="请选择球队" clearable>
            <el-option label="全部" value="" />
            <el-option v-for="team in teams" :key="team.id" :label="team.name" :value="team.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="比赛类型">
          <el-select v-model="filterForm.match_type" placeholder="请选择比赛类型" clearable>
            <el-option label="全部" value="" />
            <el-option label="常规赛" value="regular" />
            <el-option label="季后赛" value="playoff" />
            <el-option label="友谊赛" value="friendly" />
          </el-select>
        </el-form-item>
        <el-form-item label="日期范围">
          <el-date-picker
            v-model="filterForm.dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadPlayerStats">搜索</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-row :gutter="20" class="stats-overview">
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background-color: #409eff;">
              <el-icon><Basketball /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.avgPoints || 0 }}</div>
              <div class="stat-label">场均得分</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background-color: #67c23a;">
              <el-icon><Basketball /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.avgRebounds || 0 }}</div>
              <div class="stat-label">场均篮板</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background-color: #e6a23c;">
              <el-icon><Basketball /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.avgAssists || 0 }}</div>
              <div class="stat-label">场均助攻</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background-color: #f56c6c;">
              <el-icon><Basketball /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.avgSteals || 0 }}</div>
              <div class="stat-label">场均抢断</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card>
      <template #header>
        <div class="table-header">
          <span>球员数据列表</span>
          <el-button type="primary" @click="exportData">导出数据</el-button>
        </div>
      </template>

      <el-table :data="playerStats" v-loading="loading" style="width: 100%">
        <el-table-column prop="player_name" label="球员" width="120" />
        <el-table-column prop="team_name" label="球队" width="120" />
        <el-table-column prop="match_date" label="比赛日期" width="120">
          <template #default="{ row }">
            {{ formatDate(row.match_date) }}
          </template>
        </el-table-column>
        <el-table-column prop="match_type" label="比赛类型" width="100">
          <template #default="{ row }">
            <el-tag :type="getMatchTypeTagType(row.match_type)" size="small">
              {{ getMatchTypeText(row.match_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="points" label="得分" width="80" sortable />
        <el-table-column prop="rebounds" label="篮板" width="80" sortable />
        <el-table-column prop="assists" label="助攻" width="80" sortable />
        <el-table-column prop="steals" label="抢断" width="80" sortable />
        <el-table-column prop="blocks" label="盖帽" width="80" sortable />
        <el-table-column prop="turnovers" label="失误" width="80" sortable />
        <el-table-column prop="field_goal_percentage" label="投篮命中率" width="120">
          <template #default="{ row }">
            {{ (row.field_goal_percentage * 100).toFixed(1) }}%
          </template>
        </el-table-column>
        <el-table-column prop="three_point_percentage" label="三分命中率" width="120">
          <template #default="{ row }">
            {{ (row.three_point_percentage * 100).toFixed(1) }}%
          </template>
        </el-table-column>
        <el-table-column prop="free_throw_percentage" label="罚球命中率" width="120">
          <template #default="{ row }">
            {{ (row.free_throw_percentage * 100).toFixed(1) }}%
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="viewStatDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 数据详情对话框 -->
    <el-dialog v-model="detailDialogVisible" title="数据详情" width="700px">
      <div v-if="selectedStat" class="stat-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="球员">{{ selectedStat.player_name }}</el-descriptions-item>
          <el-descriptions-item label="球队">{{ selectedStat.team_name }}</el-descriptions-item>
          <el-descriptions-item label="比赛日期">{{ formatDate(selectedStat.match_date) }}</el-descriptions-item>
          <el-descriptions-item label="比赛类型">{{ getMatchTypeText(selectedStat.match_type) }}</el-descriptions-item>
          <el-descriptions-item label="对手">{{ selectedStat.opponent || '未知' }}</el-descriptions-item>
          <el-descriptions-item label="比赛结果">{{ selectedStat.result || '未知' }}</el-descriptions-item>
        </el-descriptions>

        <el-divider>基础数据</el-divider>
        <el-row :gutter="20">
          <el-col :span="6">
            <div class="stat-box">
              <div class="stat-box-value">{{ selectedStat.points }}</div>
              <div class="stat-box-label">得分</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-box">
              <div class="stat-box-value">{{ selectedStat.rebounds }}</div>
              <div class="stat-box-label">篮板</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-box">
              <div class="stat-box-value">{{ selectedStat.assists }}</div>
              <div class="stat-box-label">助攻</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-box">
              <div class="stat-box-value">{{ selectedStat.steals }}</div>
              <div class="stat-box-label">抢断</div>
            </div>
          </el-col>
        </el-row>

        <el-divider>投篮数据</el-divider>
        <el-descriptions :column="3" border>
          <el-descriptions-item label="投篮命中率">{{ (selectedStat.field_goal_percentage * 100).toFixed(1) }}%</el-descriptions-item>
          <el-descriptions-item label="三分命中率">{{ (selectedStat.three_point_percentage * 100).toFixed(1) }}%</el-descriptions-item>
          <el-descriptions-item label="罚球命中率">{{ (selectedStat.free_throw_percentage * 100).toFixed(1) }}%</el-descriptions-item>
          <el-descriptions-item label="投篮命中数">{{ selectedStat.field_goals_made || '-' }}</el-descriptions-item>
          <el-descriptions-item label="投篮出手数">{{ selectedStat.field_goals_attempted || '-' }}</el-descriptions-item>
          <el-descriptions-item label="三分命中数">{{ selectedStat.three_points_made || '-' }}</el-descriptions-item>
          <el-descriptions-item label="三分出手数">{{ selectedStat.three_points_attempted || '-' }}</el-descriptions-item>
          <el-descriptions-item label="罚球命中数">{{ selectedStat.free_throws_made || '-' }}</el-descriptions-item>
          <el-descriptions-item label="罚球出手数">{{ selectedStat.free_throws_attempted || '-' }}</el-descriptions-item>
        </el-descriptions>

        <el-divider>其他数据</el-divider>
        <el-descriptions :column="2" border>
          <el-descriptions-item label="盖帽">{{ selectedStat.blocks }}</el-descriptions-item>
          <el-descriptions-item label="失误">{{ selectedStat.turnovers }}</el-descriptions-item>
          <el-descriptions-item label="犯规">{{ selectedStat.fouls || '-' }}</el-descriptions-item>
          <el-descriptions-item label="上场时间">{{ selectedStat.minutes_played || '-' }}分钟</el-descriptions-item>
          <el-descriptions-item label="效率值">{{ selectedStat.efficiency || '-' }}</el-descriptions-item>
          <el-descriptions-item label="正负值">{{ selectedStat.plus_minus || '-' }}</el-descriptions-item>
        </el-descriptions>

        <el-divider>备注</el-divider>
        <div class="notes">
          {{ selectedStat.notes || '暂无备注' }}
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="detailDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getPlayers } from '@/api/index'
import { getTeams } from '@/api/index'
import { getPlayerStats } from '@/api/index'

// 数据
const players = ref([])
const teams = ref([])
const playerStats = ref([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 统计数据概览
const overview = ref({
  avgPoints: 0,
  avgRebounds: 0,
  avgAssists: 0,
  avgSteals: 0
})

// 筛选表单
const filterForm = ref({
  player: '',
  team: '',
  match_type: '',
  dateRange: []
})

// 对话框
const detailDialogVisible = ref(false)
const selectedStat = ref(null)

// 比赛类型映射
const matchTypeMap = {
  'regular': '常规赛',
  'playoff': '季后赛',
  'friendly': '友谊赛'
}

const getMatchTypeText = (type) => {
  return matchTypeMap[type] || type
}

const getMatchTypeTagType = (type) => {
  const typeMap = {
    'regular': 'primary',
    'playoff': 'danger',
    'friendly': 'success'
  }
  return typeMap[type] || 'info'
}

const formatDate = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('zh-CN')
}

// 加载球员数据
const loadPlayers = async () => {
  try {
    const response = await getPlayers()
    players.value = response.data || []
  } catch (error) {
    console.error('加载球员数据失败:', error)
    players.value = [
      { id: 1, name: '张三' },
      { id: 2, name: '李四' },
      { id: 3, name: '王五' }
    ]
  }
}

// 加载球队数据
const loadTeams = async () => {
  try {
    const response = await getTeams()
    teams.value = response.data || []
  } catch (error) {
    console.error('加载球队数据失败:', error)
    teams.value = [
      { id: 1, name: '猛龙队' },
      { id: 2, name: '飞鹰队' }
    ]
  }
}

// 加载球员统计数据
const loadPlayerStats = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    
    // 添加筛选条件
    if (filterForm.value.player) {
      params.player = filterForm.value.player
    }
    if (filterForm.value.team) {
      params.team = filterForm.value.team
    }
    if (filterForm.value.match_type) {
      params.match_type = filterForm.value.match_type
    }
    if (filterForm.value.dateRange && filterForm.value.dateRange.length === 2) {
      params.match_date__gte = filterForm.value.dateRange[0]
      params.match_date__lte = filterForm.value.dateRange[1]
    }
    
    const response = await getPlayerStats(params)
    playerStats.value = response.data || []
    total.value = response.count || playerStats.value.length
    
    // 计算统计数据概览
    calculateOverview()
    
  } catch (error) {
    console.error('加载球员统计数据失败:', error)
    // 模拟数据
    playerStats.value = [
      {
        id: 1,
        player_name: '张三',
        team_name: '猛龙队',
        match_date: '2024-01-15',
        match_type: 'regular',
        opponent: '飞鹰队',
        result: '胜',
        points: 25,
        rebounds: 8,
        assists: 6,
        steals: 2,
        blocks: 1,
        turnovers: 3,
        field_goal_percentage: 0.52,
        three_point_percentage: 0.38,
        free_throw_percentage: 0.85,
        field_goals_made: 10,
        field_goals_attempted: 19,
        three_points_made: 3,
        three_points_attempted: 8,
        free_throws_made: 2,
        free_throws_attempted: 2,
        fouls: 2,
        minutes_played: 32,
        efficiency: 28,
        plus_minus: '+12',
        notes: '表现出色，关键三分'
      },
      {
        id: 2,
        player_name: '李四',
        team_name: '猛龙队',
        match_date: '2024-01-15',
        match_type: 'regular',
        opponent: '飞鹰队',
        result: '胜',
        points: 18,
        rebounds: 12,
        assists: 4,
        steals: 1,
        blocks: 3,
        turnovers: 2,
        field_goal_percentage: 0.45,
        three_point_percentage: 0.33,
        free_throw_percentage: 0.75,
        field_goals_made: 9,
        field_goals_attempted: 20,
        three_points_made: 2,
        three_points_attempted: 6,
        free_throws_made: 4,
        free_throws_attempted: 5,
        fouls: 3,
        minutes_played: 35,
        efficiency: 24,
        plus_minus: '+8',
        notes: '篮板表现出色'
      }
    ]
    total.value = playerStats.value.length
    calculateOverview()
  } finally {
    loading.value = false
  }
}

// 计算统计数据概览
const calculateOverview = () => {
  if (!playerStats.value || playerStats.value.length === 0) {
    overview.value = {
      avgPoints: 0,
      avgRebounds: 0,
      avgAssists: 0,
      avgSteals: 0
    }
    return
  }
  
  const total = playerStats.value.length
  const sum = playerStats.value.reduce((acc, stat) => {
    acc.points += stat.points || 0
    acc.rebounds += stat.rebounds || 0
    acc.assists += stat.assists || 0
    acc.steals += stat.steals || 0
    return acc
  }, { points: 0, rebounds: 0, assists: 0, steals: 0 })
  
  overview.value = {
    avgPoints: (sum.points / total).toFixed(1),
    avgRebounds: (sum.rebounds / total).toFixed(1),
    avgAssists: (sum.assists / total).toFixed(1),
    avgSteals: (sum.steals / total).toFixed(1)
  }
}

// 重置筛选条件
const resetFilter = () => {
  filterForm.value = {
    player: '',
    team: '',
    match_type: '',
    dateRange: []
  }
  currentPage.value = 1
  loadPlayerStats()
}

// 导出数据
const exportData = () => {
  if (!playerStats.value || playerStats.value.length === 0) {
    ElMessage.warning('暂无数据可导出')
    return
  }
  
  // 准备导出数据
  const exportColumns = [
    { label: '球员', prop: 'player_name' },
    { label: '球队', prop: 'team_name' },
    { label: '比赛日期', prop: 'match_date' },
    { label: '比赛类型', prop: 'match_type', formatter: (val) => getMatchTypeText(val) },
    { label: '对手', prop: 'opponent' },
    { label: '比赛结果', prop: 'result' },
    { label: '得分', prop: 'points' },
    { label: '篮板', prop: 'rebounds' },
    { label: '助攻', prop: 'assists' },
    { label: '抢断', prop: 'steals' },
    { label: '盖帽', prop: 'blocks' },
    { label: '失误', prop: 'turnovers' },
    { label: '投篮命中率', prop: 'field_goal_percentage', formatter: (val) => `${((val || 0) * 100).toFixed(1)}%` },
    { label: '三分命中率', prop: 'three_point_percentage', formatter: (val) => `${((val || 0) * 100).toFixed(1)}%` },
    { label: '罚球命中率', prop: 'free_throw_percentage', formatter: (val) => `${((val || 0) * 100).toFixed(1)}%` }
  ]
  
  // 转换为CSV格式
  const headers = exportColumns.map(col => col.label).join(',')
  const rows = playerStats.value.map(stat => {
    return exportColumns.map(col => {
      let value = stat[col.prop] || ''
      if (col.formatter && stat[col.prop] !== undefined) {
        value = col.formatter(stat[col.prop])
      }
      // 处理包含逗号的值
      if (typeof value === 'string' && value.includes(',')) {
        value = `"${value}"`
      }
      return value
    }).join(',')
  }).join('\n')
  
  const csvContent = `${headers}\n${rows}`
  const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' })
  const link = document.createElement('a')
  const url = URL.createObjectURL(blob)
  link.href = url
  link.setAttribute('download', `球员数据_${new Date().toISOString().slice(0, 19)}.csv`)
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
  
  ElMessage.success('导出成功')
}

// 查看数据详情
const viewStatDetail = (row) => {
  selectedStat.value = row
  detailDialogVisible.value = true
}

// 分页处理
const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
  loadPlayerStats()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  loadPlayerStats()
}

// 导入 ElMessage
import { ElMessage } from 'element-plus'
import { Basketball } from '@element-plus/icons-vue'

onMounted(() => {
  loadPlayers()
  loadTeams()
  loadPlayerStats()
})
</script>