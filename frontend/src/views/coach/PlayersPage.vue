<template>
  <div class="players-page">
    <div class="page-header">
      <h2>球员列表</h2>
      <p>查看和管理您负责的球员</p>
    </div>

    <el-card class="filter-card">
      <el-form :inline="true" :model="filterForm">
        <el-form-item label="球员姓名">
          <el-input v-model="filterForm.name" placeholder="请输入球员姓名" clearable />
        </el-form-item>
        <el-form-item label="球队">
          <el-select v-model="filterForm.team" placeholder="请选择球队" clearable>
            <el-option label="全部" value="" />
            <el-option v-for="team in teams" :key="team.id" :label="team.name" :value="team.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="位置">
          <el-select v-model="filterForm.position" placeholder="请选择位置" clearable>
            <el-option label="全部" value="" />
            <el-option label="控球后卫" value="PG" />
            <el-option label="得分后卫" value="SG" />
            <el-option label="小前锋" value="SF" />
            <el-option label="大前锋" value="PF" />
            <el-option label="中锋" value="C" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadPlayers">搜索</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card>
      <template #header>
        <div class="table-header">
          <span>球员列表</span>
          <el-button type="primary" @click="viewPlayerStats">查看球员数据</el-button>
        </div>
      </template>

      <el-table :data="players" v-loading="loading" style="width: 100%">
        <el-table-column prop="name" label="姓名" width="120" />
        <el-table-column prop="team_name" label="球队" width="120" />
        <el-table-column prop="position" label="位置" width="100">
          <template #default="{ row }">
            <el-tag :type="getPositionTagType(row.position)" size="small">
              {{ getPositionText(row.position) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="height" label="身高(cm)" width="100" />
        <el-table-column prop="weight" label="体重(kg)" width="100" />
        <el-table-column prop="age" label="年龄" width="80" />
        <el-table-column prop="jersey_number" label="球衣号码" width="100" />
        <el-table-column prop="join_date" label="加入时间" width="120">
          <template #default="{ row }">
            {{ formatDate(row.join_date) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="viewPlayerDetail(row)">查看</el-button>
            <el-button type="info" link @click="viewPlayerStatsDetail(row)">数据</el-button>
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

    <!-- 球员详情对话框 -->
    <el-dialog v-model="detailDialogVisible" title="球员详情" width="600px">
      <div v-if="selectedPlayer" class="player-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="姓名">{{ selectedPlayer.name }}</el-descriptions-item>
          <el-descriptions-item label="球队">{{ selectedPlayer.team_name }}</el-descriptions-item>
          <el-descriptions-item label="位置">{{ getPositionText(selectedPlayer.position) }}</el-descriptions-item>
          <el-descriptions-item label="球衣号码">{{ selectedPlayer.jersey_number }}</el-descriptions-item>
          <el-descriptions-item label="身高">{{ selectedPlayer.height }}cm</el-descriptions-item>
          <el-descriptions-item label="体重">{{ selectedPlayer.weight }}kg</el-descriptions-item>
          <el-descriptions-item label="年龄">{{ selectedPlayer.age }}</el-descriptions-item>
          <el-descriptions-item label="加入时间">{{ formatDate(selectedPlayer.join_date) }}</el-descriptions-item>
          <el-descriptions-item label="联系方式" :span="2">{{ selectedPlayer.contact || '暂无' }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ selectedPlayer.notes || '暂无' }}</el-descriptions-item>
        </el-descriptions>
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
import { useRouter } from 'vue-router'
import { getPlayers } from '@/api/index'
import { getTeams } from '@/api/index'

const router = useRouter()

// 数据
const players = ref([])
const teams = ref([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 筛选表单
const filterForm = ref({
  name: '',
  team: '',
  position: ''
})

// 对话框
const detailDialogVisible = ref(false)
const selectedPlayer = ref(null)

// 位置映射
const positionMap = {
  'PG': '控球后卫',
  'SG': '得分后卫',
  'SF': '小前锋',
  'PF': '大前锋',
  'C': '中锋'
}

const getPositionText = (position) => {
  return positionMap[position] || position
}

const getPositionTagType = (position) => {
  const typeMap = {
    'PG': 'primary',
    'SG': 'success',
    'SF': 'warning',
    'PF': 'danger',
    'C': 'info'
  }
  return typeMap[position] || 'info'
}

const formatDate = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('zh-CN')
}

// 加载球员数据
const loadPlayers = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    
    // 添加筛选条件
    if (filterForm.value.name) {
      params.name = filterForm.value.name
    }
    if (filterForm.value.team) {
      params.team = filterForm.value.team
    }
    if (filterForm.value.position) {
      params.position = filterForm.value.position
    }
    
    const response = await getPlayers(params)
    players.value = response.data || []
    total.value = response.count || players.value.length
    
  } catch (error) {
    console.error('加载球员数据失败:', error)
    // 模拟数据
    players.value = [
      {
        id: 1,
        name: '张三',
        team_name: '猛龙队',
        position: 'PG',
        height: 185,
        weight: 75,
        age: 22,
        jersey_number: 3,
        join_date: '2023-01-15',
        contact: '13800138000',
        notes: '控球技术出色'
      },
      {
        id: 2,
        name: '李四',
        team_name: '猛龙队',
        position: 'SG',
        height: 192,
        weight: 82,
        age: 24,
        jersey_number: 24,
        join_date: '2023-02-20',
        contact: '13900139000',
        notes: '投篮精准'
      },
      {
        id: 3,
        name: '王五',
        team_name: '飞鹰队',
        position: 'C',
        height: 205,
        weight: 95,
        age: 26,
        jersey_number: 15,
        join_date: '2023-03-10',
        contact: '13700137000',
        notes: '篮板能力强'
      }
    ]
    total.value = players.value.length
  } finally {
    loading.value = false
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

// 重置筛选
const resetFilter = () => {
  filterForm.value = {
    name: '',
    team: '',
    position: ''
  }
  currentPage.value = 1
  loadPlayers()
}

// 查看球员详情
const viewPlayerDetail = (player) => {
  selectedPlayer.value = player
  detailDialogVisible.value = true
}

// 查看球员数据详情
const viewPlayerStatsDetail = (player) => {
  router.push(`/coach/player-stats?player_id=${player.id}`)
}

// 查看球员数据页面
const viewPlayerStats = () => {
  router.push('/coach/player-stats')
}

// 分页处理
const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
  loadPlayers()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  loadPlayers()
}

// 初始化
onMounted(() => {
  loadTeams()
  loadPlayers()
})
</script>

<script>
export default {
  name: 'CoachPlayers'
}
</script>

<style scoped>
.players-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  font-size: 24px;
  color: #333;
}

.page-header p {
  margin: 0;
  color: #666;
}

.filter-card {
  margin-bottom: 20px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.player-detail {
  padding: 10px;
}
</style>