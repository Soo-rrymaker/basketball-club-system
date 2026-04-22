<template>
  <div class="team-page">
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="hasTeam" class="team-info">
      <!-- 球队卡片 -->
      <div class="team-card">
        <h2>{{ teamInfo.team_name }}</h2>
        <p>主教练：{{ teamInfo.coach || '暂无' }}</p>
        <p>助理教练：{{ teamInfo.assistant_coach || '暂无' }}</p>
        <p>你的号码：{{ teamInfo.my_jersey }} 号</p>
        <p>你的位置：{{ teamInfo.my_position }}</p>
      </div>

      <!-- 队员列表 -->
      <div class="section">
        <h3>队员列表</h3>
        <div class="player-list">
          <div v-for="player in teamInfo.members" :key="player.id" class="player-card">
            <div class="player-name">
              {{ player.name }}
              <el-tag v-if="player.is_me" size="small" type="primary">我</el-tag>
            </div>
            <div class="player-info">{{ player.position }} · {{ player.jersey_number }}号</div>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="no-team">
      <el-empty description="您还未加入任何球队">
        <el-button type="primary" @click="goToEvents">去报名赛事加入球队</el-button>
      </el-empty>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getMyTeam } from '@/api'

const router = useRouter()
const loading = ref(true)
const hasTeam = ref(false)
const teamInfo = ref({})

const fetchMyTeam = async () => {
  loading.value = true
  try {
    const res = await getMyTeam()
    if (res) {
      hasTeam.value = true
      teamInfo.value = res
    }
  } catch (error) {
    if (error.response?.status === 404) {
      hasTeam.value = false
    } else {
      console.error('获取球队信息失败', error)
    }
  } finally {
    loading.value = false
  }
}

const goToEvents = () => {
  router.push('/events')
}

onMounted(() => {
  fetchMyTeam()
})
</script>

<script>
export default {
  name: 'TeamPage'
}
</script>

<style scoped>
.team-page { padding: 16px; }
.team-card {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: white;
  padding: 24px;
  border-radius: 16px;
  margin-bottom: 20px;
}
.team-card h2 { margin-bottom: 12px; }
.section { margin-bottom: 20px; }
.section h3 { margin-bottom: 12px; color: #333; }
.player-list { display: flex; flex-direction: column; gap: 10px; }
.player-card {
  background: white;
  padding: 12px 16px;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.05);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.player-name { font-weight: bold; display: flex; align-items: center; gap: 8px; }
.player-info { color: #666; font-size: 13px; }
.loading, .no-team { text-align: center; padding: 50px; }
</style>