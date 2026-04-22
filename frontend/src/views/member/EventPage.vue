<template>
  <div class="event-page">
    <h2 class="page-title">赛事报名</h2>
    
    <!-- 可报名赛事列表 -->
    <div class="section">
      <h3>可报名赛事</h3>
      <div v-if="availableEvents.length === 0" class="empty-tip">暂无进行中的赛事</div>
      <div v-else class="event-list">
        <div v-for="event in availableEvents" :key="event.id" class="event-card">
          <div class="event-header">
            <span class="event-name">{{ event.name }}</span>
            <el-tag type="success" size="small">报名中</el-tag>
          </div>
          <div class="event-info">
            <div>📅 {{ event.start_date }} 至 {{ event.end_date }}</div>
            <div>📍 {{ event.location }}</div>
            <div>🏆 类型：{{ getEventTypeText(event.type) }}</div>
            <div>💰 报名费：¥{{ event.entry_fee }}</div>
            <div>👥 已报名 {{ event.registered_teams }}/{{ event.max_teams }} 队</div>
          </div>
          <el-button 
            type="primary" 
            size="small" 
            @click="handleApply(event)"
            :disabled="registeredEventIds.includes(event.id) || event.registered_teams >= event.max_teams"
          >
            {{ registeredEventIds.includes(event.id) ? '已报名' : (event.registered_teams >= event.max_teams ? '名额已满' : '立即报名') }}
          </el-button>
        </div>
      </div>
    </div>

    <!-- 我的报名记录 -->
    <div class="section">
      <h3>我的报名记录</h3>
      <div v-if="myRegistrations.length === 0" class="empty-tip">暂无报名记录</div>
      <div v-else class="registration-list">
        <div v-for="reg in myRegistrations" :key="reg.id" class="registration-card">
          <div class="reg-header">
            <span class="event-name">{{ reg.event_name }}</span>
            <el-tag :type="reg.status === 'registered' ? 'success' : 'info'" size="small">
              {{ reg.status === 'registered' ? '已报名' : '已退赛' }}
            </el-tag>
          </div>
          <div class="reg-info">
            <div>队伍名称：{{ reg.team_name }}</div>
            <div>报名时间：{{ reg.registration_time }}</div>
            <div>支付状态：{{ reg.payment_status === 'paid' ? '已支付' : '未支付' }}</div>
          </div>
          <el-button 
            v-if="reg.status === 'registered'"
            link 
            type="danger" 
            size="small" 
            @click="handleWithdraw(reg)"
          >
            退赛
          </el-button>
        </div>
      </div>
    </div>

    <!-- 报名弹窗 -->
    <el-dialog v-model="applyDialogVisible" title="赛事报名" width="500px">
      <el-form :model="applyForm" :rules="applyRules" ref="applyFormRef" label-width="100px">
        <el-form-item label="赛事名称">
          <span>{{ currentEvent?.name }}</span>
        </el-form-item>
        <el-form-item label="队伍名称" prop="team_name">
          <el-input 
            v-model="applyForm.team_name" 
            placeholder="请输入队伍名称"
            :disabled="hasTeam"
          />
          <div v-if="hasTeam" style="font-size: 12px; color: #409eff; margin-top: 4px;">
            将使用您所在球队"{{ myTeamName }}"进行报名
          </div>
        </el-form-item>
        <el-form-item label="报名费">
          <span>¥{{ currentEvent?.entry_fee }}</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="applyDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitApply" :loading="submitting">确认报名</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getEvents, getEventRegistrations, createEventRegistration, cancelRegistration, getMyTeam } from '@/api'

const availableEvents = ref([])
const myRegistrations = ref([])
const registeredEventIds = ref([])
const hasTeam = ref(false)
const myTeamName = ref('')
const submitting = ref(false)

const applyDialogVisible = ref(false)
const currentEvent = ref(null)
const applyFormRef = ref()
const applyForm = ref({
  team_name: ''
})

const applyRules = {
  team_name: [{ required: true, message: '请输入队伍名称', trigger: 'blur' }]
}

const getEventTypeText = (type) => {
  const map = { '3v3': '3v3篮球赛', '5v5': '5v5篮球赛', 'skill': '技巧挑战赛' }
  return map[type] || type
}

// 获取可报名的赛事
const fetchAvailableEvents = async () => {
  console.log('开始获取赛事...')
  try {
    const eventsRes = await getEvents({ status: 'registering', page_size: 10 })
    console.log('eventsRes:', eventsRes)
    
    const myRegsRes = await getEventRegistrations()
    console.log('myRegsRes:', myRegsRes)
    
    const events = eventsRes.results || eventsRes || []
    const myRegs = myRegsRes.results || myRegsRes || []
    
    console.log('解析后的 events:', events)
    console.log('解析后的 myRegs:', myRegs)
    
    // 获取当前用户所在队伍名称
    let myTeamNameValue = ''
    try {
      const teamRes = await getMyTeam()
      console.log('teamRes:', teamRes)
      if (teamRes && teamRes.team_name) {
        myTeamNameValue = teamRes.team_name
      }
    } catch (e) {
      console.log('获取球队信息失败:', e)
    }
    
    console.log('当前队伍名称:', myTeamNameValue)
    
    // 找出当前队伍已报名的赛事ID
    const myTeamEvents = myRegs
      .filter(reg => {
        console.log('比较报名记录:', reg.team_name, myTeamNameValue)
        return reg.team_name === myTeamNameValue
      })
      .map(reg => Number(reg.event))
    
    console.log('已报名的赛事ID:', myTeamEvents)
    
    registeredEventIds.value = myTeamEvents
    availableEvents.value = events
  } catch (error) {
    console.error('获取赛事失败:', error)
  }
}

// 获取我的报名记录
const fetchMyRegistrations = async () => {
  try {
    const res = await getEventRegistrations()
    myRegistrations.value = res.results || res || []
  } catch (error) {
    console.error('获取报名记录失败', error)
  }
}

// 获取我的球队信息
const fetchMyTeam = async () => {
  try {
    const res = await getMyTeam()
    if (res && res.team_name) {
      hasTeam.value = true
      myTeamName.value = res.team_name
    }
  } catch (error) {
    hasTeam.value = false
  }
}

// 点击报名
const handleApply = (event) => {
  currentEvent.value = event
  if (hasTeam.value) {
    applyForm.value.team_name = myTeamName.value
  } else {
    applyForm.value.team_name = ''
  }
  applyDialogVisible.value = true
}

// 提交报名
const handleSubmitApply = async () => {
  if (!applyFormRef.value) return
  await applyFormRef.value.validate(async (valid) => {
    if (!valid) return
    
    submitting.value = true
    try {
      await createEventRegistration({
        event: currentEvent.value.id,
        team_name: applyForm.value.team_name
      })
      ElMessage.success('报名成功！')
      applyDialogVisible.value = false
      fetchAvailableEvents()
      fetchMyRegistrations()
    } catch (error) {
      console.error('报名错误:', error)
      let errorMsg = '报名失败'
      if (error.response?.data) {
        const errData = error.response.data
        if (errData.team_name && Array.isArray(errData.team_name)) {
          errorMsg = errData.team_name[0]
        } else if (errData.message) {
          errorMsg = errData.message
        } else if (typeof errData === 'string') {
          errorMsg = errData
        }
      }
      ElMessage.error(errorMsg)
    } finally {
      submitting.value = false
    }
  })
}

// 退赛
const handleWithdraw = (reg) => {
  ElMessageBox.confirm('确定要退赛吗？报名费将不予退还。', '提示', { type: 'warning' })
    .then(async () => {
      try {
        await cancelRegistration(reg.id)
        ElMessage.success('退赛成功')
        fetchMyRegistrations()
        fetchAvailableEvents()
      } catch (error) {
        ElMessage.error('退赛失败')
      }
    })
    .catch(() => {})
}

onMounted(() => {
  fetchAvailableEvents()
  fetchMyRegistrations()
  fetchMyTeam()
})
</script>

<script>
export default {
  name: 'EventPage'
}
</script>

<style scoped>
.event-page {
  padding: 16px;
}

.page-title {
  margin-bottom: 20px;
  font-size: 20px;
  color: #333;
}

.section {
  margin-bottom: 30px;
}

.section h3 {
  margin-bottom: 16px;
  font-size: 18px;
  color: #555;
}

.empty-tip {
  text-align: center;
  padding: 40px;
  color: #999;
  background: #f5f5f5;
  border-radius: 12px;
}

.event-list, .registration-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.event-card, .registration-card {
  background: white;
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.event-header, .reg-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.event-name {
  font-size: 16px;
  font-weight: bold;
  color: #333;
}

.event-info, .reg-info {
  font-size: 13px;
  color: #666;
  line-height: 1.8;
  margin-bottom: 12px;
}
</style>