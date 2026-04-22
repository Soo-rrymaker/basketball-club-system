<template>
  <div class="profile-page">
    <!-- 用户信息卡片 -->
    <div class="info-card">
      <div class="avatar">
        <el-icon :size="48"><User /></el-icon>
      </div>
      <div class="username">{{ userInfo.username }}</div>
      <div class="phone">{{ userInfo.phone || '未绑定手机' }}</div>
      <div class="member-level">
        <el-tag :type="getLevelType(userInfo.level)">
          {{ getLevelText(userInfo.level) }}
        </el-tag>
      </div>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-row">
      <div class="stat-card" @click="activeTab = 'courses'">
        <div class="stat-value">{{ courseBookings.length }}</div>
        <div class="stat-label">课程预约</div>
      </div>
      <div class="stat-card" @click="activeTab = 'venues'">
        <div class="stat-value">{{ venueBookings.length }}</div>
        <div class="stat-label">场地预约</div>
      </div>
      <div class="stat-card" @click="activeTab = 'events'">
        <div class="stat-value">{{ eventRegistrations.length }}</div>
        <div class="stat-label">赛事报名</div>
      </div>
    </div>

    <!-- 标签页 -->
    <el-tabs v-model="activeTab">
      <el-tab-pane label="课程预约" name="courses">
        <div v-if="courseBookings.length === 0" class="empty-tip">暂无课程预约记录</div>
        <div v-else class="record-list">
          <div v-for="booking in courseBookings" :key="booking.id" class="record-card">
            <div class="record-title">{{ booking.course_name }}</div>
            <div class="record-info">时间：{{ formatDateTime(booking.start_time) }}</div>
            <div class="record-info">状态：{{ getBookingStatusText(booking.status) }}</div>
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="场地预约" name="venues">
        <div v-if="venueBookings.length === 0" class="empty-tip">暂无场地预约记录</div>
        <div v-else class="record-list">
          <div v-for="booking in venueBookings" :key="booking.id" class="record-card">
            <div class="record-title">{{ booking.venue_name }}</div>
            <div class="record-info">时间：{{ formatDateTime(booking.start_time) }} 至 {{ formatDateTime(booking.end_time) }}</div>
            <div class="record-info">总价：¥{{ booking.total_price }}</div>
            <div class="record-info">状态：{{ getBookingStatusText(booking.status) }}</div>
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="赛事报名" name="events">
        <div v-if="eventRegistrations.length === 0" class="empty-tip">暂无赛事报名记录</div>
        <div v-else class="record-list">
          <div v-for="reg in eventRegistrations" :key="reg.id" class="record-card">
            <div class="record-title">{{ reg.event_name }}</div>
            <div class="record-info">队伍：{{ reg.team_name }}</div>
            <div class="record-info">报名时间：{{ formatDateTime(reg.registration_time) }}</div>
            <div class="record-info">状态：{{ reg.status === 'registered' ? '已报名' : '已退赛' }}</div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { User } from '@element-plus/icons-vue'
import { getUserInfo } from '@/api'
import { getBookings as getCourseBookings } from '@/api'
import { getVenueBookings } from '@/api'
import { getEventRegistrations } from '@/api'

const activeTab = ref('courses')

const userInfo = ref({
  username: '',
  phone: '',
  level: 'normal'
})

const courseBookings = ref([])
const venueBookings = ref([])
const eventRegistrations = ref([])

const getLevelText = (level) => {
  const map = { normal: '普通会员', silver: '银卡会员', gold: '金卡会员' }
  return map[level] || level
}

const getLevelType = (level) => {
  const map = { normal: 'info', silver: 'warning', gold: 'danger' }
  return map[level] || 'info'
}

const getBookingStatusText = (status) => {
  const map = {
    pending: '待支付',
    confirmed: '已确认',
    cancelled: '已取消',
    completed: '已完成',
    registered: '已报名',
    withdrawn: '已退赛'
  }
  return map[status] || status
}

const formatDateTime = (time) => {
  if (!time) return '-'
  return new Date(time).toLocaleString('zh-CN')
}

// 获取用户信息
const fetchUserInfo = async () => {
  try {
    const res = await getUserInfo()
    userInfo.value.username = res.username
    if (res.member) {
      userInfo.value.phone = res.member.phone || ''
      userInfo.value.level = res.member.level || 'normal'
    }
  } catch (error) {
    console.error('获取用户信息失败', error)
  }
}

// 获取课程预约记录
const fetchCourseBookings = async () => {
  try {
    const res = await getCourseBookings()
    courseBookings.value = res.results || res || []
  } catch (error) {
    console.error('获取课程预约失败', error)
  }
}

// 获取场地预约记录
const fetchVenueBookings = async () => {
  try {
    const res = await getVenueBookings()
    venueBookings.value = res.results || res || []
  } catch (error) {
    console.error('获取场地预约失败', error)
  }
}

// 获取赛事报名记录
const fetchEventRegistrations = async () => {
  try {
    const res = await getEventRegistrations()
    eventRegistrations.value = res.results || res || []
  } catch (error) {
    console.error('获取赛事报名失败', error)
  }
}

onMounted(() => {
  fetchUserInfo()
  fetchCourseBookings()
  fetchVenueBookings()
  fetchEventRegistrations()
})
</script>

<script>
export default {
  name: 'ProfilePage'
}
</script>

<style scoped>
.profile-page {
  padding: 16px;
  padding-bottom: 80px;
}

.info-card {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: white;
  padding: 24px;
  border-radius: 16px;
  text-align: center;
  margin-bottom: 20px;
}

.avatar {
  margin-bottom: 12px;
}

.username {
  font-size: 20px;
  font-weight: bold;
  margin-bottom: 4px;
}

.phone {
  font-size: 14px;
  opacity: 0.8;
  margin-bottom: 8px;
}

.stats-row {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.stat-card {
  flex: 1;
  background: white;
  padding: 16px;
  border-radius: 12px;
  text-align: center;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  cursor: pointer;
  transition: transform 0.2s;
}

.stat-card:hover {
  transform: translateY(-2px);
}

.stat-value {
  font-size: 24px;
  font-weight: bold;
  color: #1a1a2e;
}

.stat-label {
  font-size: 12px;
  color: #666;
  margin-top: 4px;
}

.empty-tip {
  text-align: center;
  padding: 40px;
  color: #999;
  background: #f5f5f5;
  border-radius: 12px;
}

.record-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.record-card {
  background: white;
  padding: 16px;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.record-title {
  font-weight: bold;
  margin-bottom: 8px;
  color: #333;
}

.record-info {
  font-size: 13px;
  color: #666;
  margin-bottom: 4px;
}
</style>