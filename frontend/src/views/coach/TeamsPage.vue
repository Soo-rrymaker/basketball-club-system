<template>
  <div class="teams-page">
    <div class="page-header">
      <h2>我的球队</h2>
      <div class="header-actions">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索球队名称"
          clearable
          style="width: 200px; margin-right: 10px;"
          @input="handleSearch"
        />
        <el-select v-model="roleFilter" placeholder="角色筛选" @change="handleFilterChange">
          <el-option label="全部" value="" />
          <el-option label="主教练" value="主教练" />
          <el-option label="助理教练" value="助理教练" />
        </el-select>
      </div>
    </div>

    <el-card class="teams-card">
      <template #header>
        <div class="card-header">
          <span>球队列表</span>
          <span class="total-count">共 {{ filteredTeams.length }} 支球队</span>
        </div>
      </template>

      <div v-if="loading" class="loading-state">
        <el-skeleton :rows="5" animated />
      </div>

      <div v-else-if="filteredTeams.length === 0" class="empty-state">
        <el-empty description="暂无球队数据" :image-size="100" />
      </div>

      <div v-else class="teams-list">
        <div v-for="team in paginatedTeams" :key="team.id" class="team-card">
          <div class="team-header">
            <div class="team-title">
              <h3>{{ team.name }}</h3>
              <div class="team-tags">
                <el-tag :type="team.role === '主教练' ? 'primary' : 'success'" size="small">
                  {{ team.role }}
                </el-tag>
                <el-tag type="info" size="small">
                  {{ team.level || '普通球队' }}
                </el-tag>
              </div>
            </div>
            <div class="team-meta">
              <div class="meta-item">
                <el-icon><Calendar /></el-icon>
                <span>成立时间：{{ formatDate(team.establish_date) }}</span>
              </div>
              <div class="meta-item">
                <el-icon><User /></el-icon>
                <span>队长：{{ team.captain_name || '未指定' }}</span>
              </div>
            </div>
          </div>

          <div class="team-stats">
            <div class="stat-item">
              <div class="stat-value">{{ team.player_count || 0 }}</div>
              <div class="stat-label">球员数量</div>
            </div>
            <div class="stat-item">
              <div class="stat-value">{{ team.win_count || 0 }}</div>
              <div class="stat-label">胜场</div>
            </div>
            <div class="stat-item">
              <div class="stat-value">{{ team.loss_count || 0 }}</div>
              <div class="stat-label">负场</div>
            </div>
            <div class="stat-item">
              <div class="stat-value">{{ team.win_rate || '0%' }}</div>
              <div class="stat-label">胜率</div>
            </div>
          </div>

          <div class="team-description">
            <p>{{ team.description || '暂无球队描述' }}</p>
          </div>

          <div class="team-actions">
            <div class="coach-info">
              <div class="coach-item">
                <span class="coach-label">主教练：</span>
                <span class="coach-name">{{ team.coach || '未指定' }}</span>
              </div>
              <div class="coach-item">
                <span class="coach-label">助理教练：</span>
                <span class="coach-name">{{ team.assistant_coach || '未指定' }}</span>
              </div>
            </div>
            <div class="action-buttons">
              <el-button type="info" size="small" @click="viewTeamDetails(team)">
                查看详情
              </el-button>
              <el-button type="primary" size="small" @click="viewTeamPlayers(team)">
                查看球员
              </el-button>
              <el-button type="success" size="small" @click="viewTeamStats(team)">
                球队数据
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <div v-if="filteredTeams.length > 0" class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[5, 10, 20, 50]"
          :total="filteredTeams.length"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 球队详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="selectedTeam?.name"
      width="700px"
    >
      <div v-if="selectedTeam" class="team-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="球队名称">{{ selectedTeam.name }}</el-descriptions-item>
          <el-descriptions-item label="球队等级">
            <el-tag :type="getLevelType(selectedTeam.level)" size="small">
              {{ selectedTeam.level || '普通球队' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="成立时间">{{ formatDate(selectedTeam.establish_date) }}</el-descriptions-item>
          <el-descriptions-item label="球队队长">{{ selectedTeam.captain_name || '未指定' }}</el-descriptions-item>
          <el-descriptions-item label="主教练">{{ selectedTeam.coach || '未指定' }}</el-descriptions-item>
          <el-descriptions-item label="助理教练">{{ selectedTeam.assistant_coach || '未指定' }}</el-descriptions-item>
          <el-descriptions-item label="球员数量">{{ selectedTeam.player_count || 0 }}人</el-descriptions-item>
          <el-descriptions-item label="球队战绩">
            {{ selectedTeam.win_count || 0 }}胜 {{ selectedTeam.loss_count || 0 }}负
          </el-descriptions-item>
          <el-descriptions-item label="胜率">{{ selectedTeam.win_rate || '0%' }}</el-descriptions-item>
          <el-descriptions-item label="场均得分">{{ selectedTeam.avg_points || '0' }}</el-descriptions-item>
          <el-descriptions-item label="场均篮板">{{ selectedTeam.avg_rebounds || '0' }}</el-descriptions-item>
          <el-descriptions-item label="场均助攻">{{ selectedTeam.avg_assists || '0' }}</el-descriptions-item>
          <el-descriptions-item label="球队描述" :span="2">
            {{ selectedTeam.description || '暂无描述' }}
          </el-descriptions-item>
        </el-descriptions>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="detailDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 球队球员对话框 -->
    <el-dialog
      v-model="playersDialogVisible"
      :title="`${selectedTeam?.name} - 球员列表`"
      width="900px"
    >
      <div v-if="selectedTeam" class="team-players">
        <el-table :data="teamPlayers" style="width: 100%">
          <el-table-column prop="name" label="球员姓名" width="120" />
          <el-table-column prop="jersey_number" label="球衣号码" width="100" />
          <el-table-column prop="position" label="位置" width="100">
            <template #default="scope">
              <el-tag size="small" :type="getPositionType(scope.row.position)">
                {{ getPositionText(scope.row.position) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="height" label="身高(cm)" width="100" />
          <el-table-column prop="weight" label="体重(kg)" width="100" />
          <el-table-column prop="age" label="年龄" width="80" />
          <el-table-column prop="points" label="场均得分" width="100" />
          <el-table-column prop="rebounds" label="场均篮板" width="100" />
          <el-table-column prop="assists" label="场均助攻" width="100" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="scope">
              <el-tag size="small" :type="scope.row.status === 'active' ? 'success' : 'info'">
                {{ scope.row.status === 'active' ? '在队' : '离队' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="playersDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 球队数据对话框 -->
    <el-dialog
      v-model="statsDialogVisible"
      :title="`${selectedTeam?.name} - 球队数据`"
      width="800px"
    >
      <div v-if="selectedTeam" class="team-stats-detail">
        <div class="stats-overview">
          <el-row :gutter="20">
            <el-col :span="6">
              <el-statistic title="总比赛场次" :value="teamStats.total_games || 0" />
            </el-col>
            <el-col :span="6">
              <el-statistic title="胜场" :value="teamStats.win_count || 0" />
            </el-col>
            <el-col :span="6">
              <el-statistic title="负场" :value="teamStats.loss_count || 0" />
            </el-col>
            <el-col :span="6">
              <el-statistic title="胜率" :value="teamStats.win_rate || '0%'" />
            </el-col>
          </el-row>
        </div>

        <div class="stats-charts">
          <el-row :gutter="20">
            <el-col :span="12">
              <div class="chart-container">
                <h4>场均数据</h4>
                <el-descriptions :column="1" border>
                  <el-descriptions-item label="场均得分">{{ teamStats.avg_points || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="场均篮板">{{ teamStats.avg_rebounds || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="场均助攻">{{ teamStats.avg_assists || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="场均抢断">{{ teamStats.avg_steals || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="场均盖帽">{{ teamStats.avg_blocks || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="场均失误">{{ teamStats.avg_turnovers || '0' }}</el-descriptions-item>
                </el-descriptions>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="chart-container">
                <h4>投篮命中率</h4>
                <el-descriptions :column="1" border>
                  <el-descriptions-item label="投篮命中率">{{ teamStats.fg_percentage || '0%' }}</el-descriptions-item>
                  <el-descriptions-item label="三分命中率">{{ teamStats.three_pt_percentage || '0%' }}</el-descriptions-item>
                  <el-descriptions-item label="罚球命中率">{{ teamStats.ft_percentage || '0%' }}</el-descriptions-item>
                  <el-descriptions-item label="进攻篮板">{{ teamStats.offensive_rebounds || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="防守篮板">{{ teamStats.defensive_rebounds || '0' }}</el-descriptions-item>
                  <el-descriptions-item label="总篮板">{{ teamStats.total_rebounds || '0' }}</el-descriptions-item>
                </el-descriptions>
              </div>
            </el-col>
          </el-row>
        </div>

        <div class="recent-games">
          <h4>最近5场比赛</h4>
          <el-table :data="recentGames" style="width: 100%">
            <el-table-column prop="date" label="比赛日期" width="120">
              <template #default="scope">
                {{ formatDate(scope.row.date) }}
              </template>
            </el-table-column>
            <el-table-column prop="opponent" label="对手" width="120" />
            <el-table-column prop="result" label="结果" width="80">
              <template #default="scope">
                <el-tag size="small" :type="scope.row.result === 'win' ? 'success' : 'danger'">
                  {{ scope.row.result === 'win' ? '胜' : '负' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="score" label="比分" width="100" />
            <el-table-column prop="points" label="得分" width="80" />
            <el-table-column prop="rebounds" label="篮板" width="80" />
            <el-table-column prop="assists" label="助攻" width="80" />
          </el-table>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="statsDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Calendar, User } from '@element-plus/icons-vue'
import { getTeams, getPlayers } from '@/api/index'

const username = ref(localStorage.getItem('username') || '教练')
const loading = ref(true)
const teams = ref([])
const searchKeyword = ref('')
const roleFilter = ref('')
const currentPage = ref(1)
const pageSize = ref(5)

// 对话框相关
const detailDialogVisible = ref(false)
const playersDialogVisible = ref(false)
const statsDialogVisible = ref(false)
const selectedTeam = ref(null)
const teamPlayers = ref([])
const teamStats = ref({})
const recentGames = ref([])

// 模拟数据
const mockTeams = [
  {
    id: 1,
    name: '猛龙队',
    level: '精英队',
    establish_date: '2023-01-01',
    captain_name: '张三',
    coach: '张教练',
    assistant_coach: '李教练',
    player_count: 12,
    win_count: 8,
    loss_count: 4,
    win_rate: '66.7%',
    avg_points: 85.5,
    avg_rebounds: 42.3,
    avg_assists: 18.7,
    description: '一支以快速进攻和严密防守著称的球队，擅长快攻和外线投篮。',
    role: '主教练'
  },
  {
    id: 2,
    name: '飞鹰队',
    level: '普通队',
    establish_date: '2023-03-15',
    captain_name: '李四',
    coach: '王教练',
    assistant_coach: '赵教练',
    player_count: 10,
    win_count: 5,
    loss_count: 7,
    win_rate: '41.7%',
    avg_points: 78.2,
    avg_rebounds: 38.5,
    avg_assists: 15.3,
    description: '注重团队配合和战术执行的球队，球员技术全面。',
    role: '助理教练'
  },
  {
    id: 3,
    name: '雷霆队',
    level: '精英队',
    establish_date: '2023-05-20',
    captain_name: '王五',
    coach: '张教练',
    assistant_coach: '孙教练',
    player_count: 15,
    win_count: 10,
    loss_count: 2,
    win_rate: '83.3%',
    avg_points: 92.1,
    avg_rebounds: 45.8,
    avg_assists: 22.4,
    description: '以强大的内线实力和篮板控制力著称，防守端表现突出。',
    role: '主教练'
  }
]

const mockPlayers = [
  {
    id: 1,
    name: '张三',
    jersey_number: 23,
    position: 'SF',
    height: 195,
    weight: 85,
    age: 22,
    points: 18.5,
    rebounds: 6.2,
    assists: 3.8,
    status: 'active'
  },
  {
    id: 2,
    name: '李四',
    jersey_number: 11,
    position: 'PG',
    height: 185,
    weight: 78,
    age: 21,
    points: 12.3,
    rebounds: 3.5,
    assists: 8.9,
    status: 'active'
  },
  {
    id: 3,
    name: '王五',
    jersey_number: 34,
    position: 'C',
    height: 208,
    weight: 105,
    age: 24,
    points: 22.1,
    rebounds: 12.8,
    assists: 2.3,
    status: 'active'
  }
]

const mockTeamStats = {
  total_games: 12,
  win_count: 8,
  loss_count: 4,
  win_rate: '66.7%',
  avg_points: 85.5,
  avg_rebounds: 42.3,
  avg_assists: 18.7,
  avg_steals: 8.2,
  avg_blocks: 4.5,
  avg_turnovers: 12.3,
  fg_percentage: '48.2%',
  three_pt_percentage: '36.5%',
  ft_percentage: '78.9%',
  offensive_rebounds: 12.8,
  defensive_rebounds: 29.5,
  total_rebounds: 42.3
}

const mockRecentGames = [
  {
    id: 1,
    date: '2024-01-10',
    opponent: '飞鹰队',
    result: 'win',
    score: '92-85',
    points: 92,
    rebounds: 42,
    assists: 19
  },
  {
    id: 2,
    date: '2024-01-07',
    opponent: '雷霆队',
    result: 'loss',
    score: '88-95',
    points: 88,
    rebounds: 38,
    assists: 16
  },
  {
    id: 3,
    date: '2024-01-03',
    opponent: '猛虎队',
    result: 'win',
    score: '101-89',
    points: 101,
    rebounds: 45,
    assists: 22
  }
]

onMounted(async () => {
  await loadTeams()
})

const loadTeams = async () => {
  try {
    loading.value = true
    const coachName = username.value
    
    // 获取球队数据
    const response = await getTeams({ 
      coach: coachName,
      assistant_coach: coachName
    })
    
    // 处理数据，添加角色信息
    teams.value = (response.data || []).map(team => {
      let role = '助理教练'
      if (team.coach === coachName) {
        role = '主教练'
      }
      return {
        ...team,
        role: role,
        win_rate: team.win_count && team.loss_count 
          ? `${((team.win_count / (team.win_count + team.loss_count)) * 100).toFixed(1)}%`
          : '0%'
      }
    })
    
  } catch (error) {
    console.error('加载球队数据失败:', error)
    // 使用模拟数据
    teams.value = mockTeams
  } finally {
    loading.value = false
  }
}

// 计算属性
const filteredTeams = computed(() => {
  let result = [...teams.value]
  
  // 按角色筛选
  if (roleFilter.value) {
    result = result.filter(team => team.role === roleFilter.value)
  }
  
  // 按关键词搜索
  if (searchKeyword.value) {
    const keyword = searchKeyword.value.toLowerCase()
    result = result.filter(team => 
      team.name.toLowerCase().includes(keyword) ||
      (team.description && team.description.toLowerCase().includes(keyword))
    )
  }
  
  return result
})

const paginatedTeams = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return filteredTeams.value.slice(start, end)
})

// 工具函数
const formatDate = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('zh-CN')
}

const getLevelType = (level) => {
  const typeMap = {
    '精英队': 'warning',
    '普通队': 'info',
    '新手队': ''
  }
  return typeMap[level] || 'info'
}

const getPositionText = (position) => {
  const positionMap = {
    'PG': '控球后卫',
    'SG': '得分后卫',
    'SF': '小前锋',
    'PF': '大前锋',
    'C': '中锋'
  }
  return positionMap[position] || position
}

const getPositionType = (position) => {
  const typeMap = {
    'PG': 'primary',
    'SG': 'success',
    'SF': 'warning',
    'PF': 'danger',
    'C': 'info'
  }
  return typeMap[position] || 'info'
}

// 事件处理
const handleSearch = () => {
  currentPage.value = 1
}

const handleFilterChange = () => {
  currentPage.value = 1
}

const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
}

const handleCurrentChange = (page) => {
  currentPage.value = page
}

const viewTeamDetails = (team) => {
  selectedTeam.value = team
  detailDialogVisible.value = true
}

const viewTeamPlayers = async (team) => {
  selectedTeam.value = team
  try {
    // 获取球队球员
    const response = await getPlayers({ team: team.id })
    teamPlayers.value = response.data || []
  } catch (error) {
    console.error('加载球队球员失败:', error)
    // 使用模拟数据
    teamPlayers.value = mockPlayers
  }
  playersDialogVisible.value = true
}

const viewTeamStats = async (team) => {
  selectedTeam.value = team
  try {
    // 使用模拟数据，因为后端没有提供球队统计API
    teamStats.value = mockTeamStats
    recentGames.value = mockRecentGames
    
  } catch (error) {
    console.error('加载球队数据失败:', error)
    // 使用模拟数据
    teamStats.value = mockTeamStats
    recentGames.value = mockRecentGames
  }
  statsDialogVisible.value = true
}
</script>

<style scoped>
.teams-page {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0;
  font-size: 24px;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.teams-card {
  margin-bottom: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.total-count {
  color: #666;
  font-size: 14px;
}

.loading-state {
  padding: 40px 0;
}

.empty-state {
  padding: 60px 0;
}

.teams-list {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.team-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 20px;
  background-color: white;
  transition: box-shadow 0.3s;
}

.team-card:hover {
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
}

.team-header {
  margin-bottom: 16px;
}

.team-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.team-title h3 {
  margin: 0;
  font-size: 18px;
  color: #303133;
}

.team-tags {
  display: flex;
  gap: 8px;
}

.team-meta {
  display: flex;
  gap: 20px;
  font-size: 14px;
  color: #606266;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.team-stats {
  display: flex;
  justify-content: space-around;
  margin: 20px 0;
  padding: 16px 0;
  border-top: 1px solid #f0f0f0;
  border-bottom: 1px solid #f0f0f0;
}

.stat-item {
  text-align: center;
}

.stat-value {
  font-size: 24px;
  font-weight: bold;
  color: #409eff;
  margin-bottom: 4px;
}

.stat-label {
  font-size: 12px;
  color: #909399;
}

.team-description {
  margin: 16px 0;
  color: #606266;
  line-height: 1.6;
}

.team-description p {
  margin: 0;
}

.team-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid #f0f0f0;
}

.coach-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.coach-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.coach-label {
  color: #909399;
  font-size: 14px;
}

.coach-name {
  color: #303133;
  font-weight: 500;
}

.action-buttons {
  display: flex;
  gap: 8px;
}

.pagination {
  margin-top: 24px;
  display: flex;
  justify-content: center;
}

.team-detail {
  padding: 10px 0;
}

.team-players {
  padding: 10px 0;
}

.team-stats-detail {
  padding: 10px 0;
}

.stats-overview {
  margin-bottom: 24px;
}

.stats-charts {
  margin-bottom: 24px;
}

.chart-container {
  background-color: #f8f9fa;
  padding: 16px;
  border-radius: 8px;
}

.chart-container h4 {
  margin: 0 0 12px 0;
  color: #303133;
}

.recent-games {
  margin-top: 24px;
}

.recent-games h4 {
  margin: 0 0 12px 0;
  color: #303133;
}
</style>
