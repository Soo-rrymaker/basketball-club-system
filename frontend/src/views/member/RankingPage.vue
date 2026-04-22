<template>
  <div class="ranking-page">
    <h2 class="page-title">球员排行榜</h2>

    <!-- 统计类型切换 -->
    <div class="type-tabs">
      <el-button 
        v-for="item in statTypes" 
        :key="item.value"
        :type="activeStat === item.value ? 'primary' : 'default'"
        @click="activeStat = item.value; fetchRanking()"
      >
        {{ item.label }}
      </el-button>
    </div>

    <!-- 球队筛选 -->
    <div class="filter-bar">
      <el-select v-model="filterTeam" placeholder="全部球队" clearable @change="fetchRanking">
        <el-option 
          v-for="team in teamList" 
          :key="team.id" 
          :label="team.name" 
          :value="team.id" 
        />
      </el-select>
    </div>

    <!-- 排行榜表格 -->
    <el-table :data="rankingList" border stripe v-loading="loading" class="ranking-table">
      <el-table-column label="排名" width="70" type="index" :index="rowIndex">
        <template #default="{ $index }">
          <span class="rank-number">{{ $index + 1 }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="player_name" label="球员" min-width="100" />
      <el-table-column prop="team_name" label="球队" min-width="100" />
      <el-table-column prop="position" label="位置" width="100" />
      <el-table-column prop="jersey_number" label="号码" width="70" />
      <el-table-column :label="statTypeLabel" prop="total" width="100" sortable>
        <template #default="{ row }">
          <span class="stat-value">{{ row.total }}</span>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="rankingList.length === 0 && !loading" class="empty-tip">
      暂无数据
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getRanking, getTeams } from '@/api'

const loading = ref(false)
const rankingList = ref([])
const teamList = ref([])
const filterTeam = ref(null)
const activeStat = ref('points')

const statTypes = [
  { value: 'points', label: '得分榜' },
  { value: 'rebounds', label: '篮板榜' },
  { value: 'assists', label: '助攻榜' },
  { value: 'steals', label: '抢断榜' },
  { value: 'blocks', label: '盖帽榜' }
]

const statTypeLabel = computed(() => {
  const map = {
    points: '总得分',
    rebounds: '总篮板',
    assists: '总助攻',
    steals: '总抢断',
    blocks: '总盖帽'
  }
  return map[activeStat.value] || '总数'
})

const rowIndex = (index) => {
  return index + 1
}

// 获取球队列表
const fetchTeams = async () => {
  try {
    const res = await getTeams({ page_size: 50 })
    teamList.value = res.results || res || []
  } catch (error) {
    console.error('获取球队失败', error)
  }
}

// 获取排行榜
const fetchRanking = async () => {
  loading.value = true
  try {
    const params = { type: activeStat.value }
    if (filterTeam.value) {
      params.team = filterTeam.value
    }
    const res = await getRanking(params)
    rankingList.value = res || []
  } catch (error) {
    console.error('获取排行榜失败', error)
    rankingList.value = []
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchTeams()
  fetchRanking()
})
</script>

<script>
export default {
  name: 'RankingPage'
}
</script>

<style scoped>
.ranking-page {
  padding: 16px;
  padding-bottom: 80px;
}

.page-title {
  margin-bottom: 20px;
  font-size: 20px;
  color: #333;
}

.type-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}

.filter-bar {
  margin-bottom: 20px;
}

.ranking-table {
  width: 100%;
}

.rank-number {
  font-weight: bold;
  color: #1a1a2e;
}

.stat-value {
  font-weight: bold;
  color: #e6a23c;
  font-size: 16px;
}

.empty-tip {
  text-align: center;
  padding: 40px;
  color: #999;
  background: #f5f5f5;
  border-radius: 12px;
  margin-top: 20px;
}
</style>