<template>
  <div class="ranking-page">
    <div class="page-header">
      <h2>球员排行榜</h2>
      <p>查看球员各项数据排名</p>
    </div>

    <el-card class="filter-card">
      <div class="filter-container">
        <el-form :inline="true" :model="filterForm" class="filter-form">
          <el-form-item label="排名类型">
            <el-select v-model="filterForm.type" placeholder="请选择排名类型" @change="loadRanking">
              <el-option label="得分榜" value="points"></el-option>
              <el-option label="篮板榜" value="rebounds"></el-option>
              <el-option label="助攻榜" value="assists"></el-option>
              <el-option label="抢断榜" value="steals"></el-option>
              <el-option label="盖帽榜" value="blocks"></el-option>
            </el-select>
          </el-form-item>
          
          <el-form-item label="时间范围">
            <el-select v-model="filterForm.timeRange" placeholder="请选择时间范围">
              <el-option label="本周" value="week"></el-option>
              <el-option label="本月" value="month"></el-option>
              <el-option label="本季度" value="quarter"></el-option>
              <el-option label="本年" value="year"></el-option>
              <el-option label="全部" value="all"></el-option>
            </el-select>
          </el-form-item>
          
          <el-form-item>
            <el-button type="primary" @click="loadRanking">查询</el-button>
            <el-button @click="resetFilter">重置</el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-card>

    <el-card class="ranking-card">
      <div class="ranking-container">
        <div class="ranking-header">
          <h3>{{ rankingTitle }}</h3>
          <el-button type="primary" @click="exportRanking">导出数据</el-button>
        </div>
        
        <el-table :data="rankingData" v-loading="loading" style="width: 100%">
          <el-table-column type="index" label="排名" width="80" align="center">
            <template #default="{ $index }">
              <div class="rank-cell">
                <span v-if="$index < 3" :class="['rank-badge', `rank-${$index + 1}`]">
                  {{ $index + 1 }}
                </span>
                <span v-else class="rank-number">{{ $index + 1 }}</span>
              </div>
            </template>
          </el-table-column>
          
          <el-table-column prop="player_name" label="球员" width="180">
            <template #default="{ row }">
              <div class="player-info">
                <div class="player-name">{{ row.player_name }}</div>
                <div class="player-team">{{ row.team_name || '未分配球队' }}</div>
              </div>
            </template>
          </el-table-column>
          
          <el-table-column prop="value" :label="rankingLabel" width="120" align="center">
            <template #default="{ row }">
              <span class="ranking-value">{{ row.value }}</span>
            </template>
          </el-table-column>
          
          <el-table-column prop="games_played" label="比赛场次" width="100" align="center">
            <template #default="{ row }">
              {{ row.games_played || 0 }}
            </template>
          </el-table-column>
          
          <el-table-column prop="avg_value" :label="`场均${rankingLabel}`" width="120" align="center">
            <template #default="{ row }">
              {{ row.avg_value ? row.avg_value.toFixed(1) : '0.0' }}
            </template>
          </el-table-column>
          
          <el-table-column label="趋势" width="120" align="center">
            <template #default="{ row }">
              <div class="trend-indicator">
                <el-icon v-if="row.trend === 'up'" color="#67C23A">
                  <TrendCharts />
                </el-icon>
                <el-icon v-else-if="row.trend === 'down'" color="#F56C6C">
                  <TrendCharts />
                </el-icon>
                <span v-else>-</span>
              </div>
            </template>
          </el-table-column>
          
          <el-table-column label="操作" width="120" align="center">
            <template #default="{ row }">
              <el-button type="text" @click="viewPlayerDetail(row)">查看详情</el-button>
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
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { TrendCharts } from '@element-plus/icons-vue'
import { getRanking } from '@/api/index.js'

const filterForm = ref({
  type: 'points',
  timeRange: 'month'
})

const rankingData = ref([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

const rankingTitle = computed(() => {
  const typeMap = {
    points: '得分榜',
    rebounds: '篮板榜',
    assists: '助攻榜',
    steals: '抢断榜',
    blocks: '盖帽榜'
  }
  return typeMap[filterForm.value.type] || '球员排行榜'
})

const rankingLabel = computed(() => {
  const typeMap = {
    points: '得分',
    rebounds: '篮板',
    assists: '助攻',
    steals: '抢断',
    blocks: '盖帽'
  }
  return typeMap[filterForm.value.type] || '数据'
})

const loadRanking = async () => {
  loading.value = true
  try {
    const response = await getRanking(filterForm.value.type)
    rankingData.value = response.data || []
    total.value = rankingData.value.length
    
    // 模拟数据
    if (rankingData.value.length === 0) {
      rankingData.value = generateMockData()
      total.value = rankingData.value.length
    }
  } catch (error) {
    console.error('加载排行榜失败:', error)
    ElMessage.error('加载排行榜失败')
    // 使用模拟数据
    rankingData.value = generateMockData()
    total.value = rankingData.value.length
  } finally {
    loading.value = false
  }
}

const generateMockData = () => {
  const players = [
    { id: 1, player_name: '张三', team_name: '猛龙队', games_played: 15 },
    { id: 2, player_name: '李四', team_name: '勇士队', games_played: 14 },
    { id: 3, player_name: '王五', team_name: '湖人队', games_played: 16 },
    { id: 4, player_name: '赵六', team_name: '凯尔特人队', games_played: 13 },
    { id: 5, player_name: '钱七', team_name: '热火队', games_played: 15 },
    { id: 6, player_name: '孙八', team_name: '雄鹿队', games_played: 14 },
    { id: 7, player_name: '周九', team_name: '篮网队', games_played: 12 },
    { id: 8, player_name: '吴十', team_name: '太阳队', games_played: 16 },
    { id: 9, player_name: '郑十一', team_name: '掘金队', games_played: 15 },
    { id: 10, player_name: '王十二', team_name: '76人队', games_played: 14 }
  ]
  
  const type = filterForm.value.type
  const typeMap = {
    points: { base: 25, range: 15 },
    rebounds: { base: 10, range: 8 },
    assists: { base: 8, range: 6 },
    steals: { base: 2, range: 1.5 },
    blocks: { base: 1.5, range: 1 }
  }
  
  const config = typeMap[type] || typeMap.points
  
  return players.map((player, index) => {
    const value = Math.round(config.base + (config.range * (1 - index / 10)) + Math.random() * 3)
    const avgValue = value / player.games_played
    const trend = Math.random() > 0.5 ? 'up' : Math.random() > 0.5 ? 'down' : 'stable'
    
    return {
      ...player,
      value,
      avg_value: avgValue,
      trend
    }
  }).sort((a, b) => b.value - a.value)
}

const resetFilter = () => {
  filterForm.value = {
    type: 'points',
    timeRange: 'month'
  }
  loadRanking()
}

const exportRanking = () => {
  ElMessage.success('导出功能开发中')
}

const viewPlayerDetail = (row) => {
  ElMessage.info(`查看球员 ${row.player_name} 的详情`)
}

const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
}

const handleCurrentChange = (page) => {
  currentPage.value = page
}

onMounted(() => {
  loadRanking()
})
</script>

<style scoped>
.ranking-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  color: #303133;
}

.page-header p {
  margin: 0;
  color: #666;
}

.filter-card {
  margin-bottom: 20px;
}

.filter-form {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}

.ranking-card {
  margin-bottom: 20px;
}

.ranking-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.ranking-header h3 {
  margin: 0;
  color: #303133;
}

.rank-cell {
  display: flex;
  justify-content: center;
  align-items: center;
}

.rank-badge {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: bold;
}

.rank-1 {
  background-color: #FFD700; /* 金牌 */
}

.rank-2 {
  background-color: #C0C0C0; /* 银牌 */
}

.rank-3 {
  background-color: #CD7F32; /* 铜牌 */
}

.rank-number {
  font-weight: bold;
  color: #606266;
}

.player-info {
  display: flex;
  flex-direction: column;
}

.player-name {
  font-weight: 500;
  color: #303133;
}

.player-team {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}

.ranking-value {
  font-size: 18px;
  font-weight: bold;
  color: #409EFF;
}

.trend-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
}

.trend-indicator .el-icon {
  transform: rotate(90deg);
}

.trend-indicator .el-icon[color="#67C23A"] {
  transform: rotate(0deg);
}

.trend-indicator .el-icon[color="#F56C6C"] {
  transform: rotate(180deg);
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>