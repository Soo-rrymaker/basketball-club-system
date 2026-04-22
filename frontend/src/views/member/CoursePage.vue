<template>
  <div class="course-page">
    <h2 class="page-title">课程预约</h2>

    <!-- 课程排期列表 -->
    <div v-if="schedules.length === 0" class="empty-tip">暂无课程排期</div>
    <div v-else class="schedule-list">
      <div v-for="schedule in schedules" :key="schedule.id" class="schedule-card">
        <div class="schedule-header">
          <span class="course-name">{{ schedule.course_name }}</span>
          <el-tag :type="getStatusType(schedule.status)" size="small">
            {{ getStatusText(schedule.status) }}
          </el-tag>
        </div>
        <div class="schedule-info">
          <div>🏀 教练：{{ schedule.coach || schedule.course?.coach || '-' }}</div>
          <div>📅 时间：{{ formatTime(schedule.start_time) }}</div>
          <div>📍 场地：{{ schedule.venue_name }}</div>
          <div>👥 已报名：{{ schedule.enrolled }}/{{ schedule.max_students }}</div>
          <div>💰 价格：¥{{ schedule.course?.price || 0 }}</div>
        </div>
        <el-button 
          type="primary" 
          size="small" 
          @click="handleBook(schedule)"
          :disabled="hasBooked(schedule.id) || schedule.status !== 'available'"
          :loading="bookingLoading[schedule.id]"
        >
          {{ hasBooked(schedule.id) ? '已预约' : (schedule.status === 'available' ? '立即预约' : '不可预约') }}
        </el-button>
      </div>
    </div>

    <!-- 我的预约记录 -->
    <div class="section">
      <h3>我的预约记录</h3>
      <div v-if="myBookings.length === 0" class="empty-tip">暂无预约记录</div>
      <div v-else class="booking-list">
        <div v-for="booking in myBookings" :key="booking.id" class="booking-card">
          <div class="booking-header">
            <span class="course-name">{{ booking.course_name }}</span>
            <el-tag :type="getStatusType(booking.status)" size="small">
              {{ getStatusText(booking.status) }}
            </el-tag>
          </div>
            <div class="booking-info">
              <div>📅 时间：{{ formatTime(booking.schedule?.start_time || booking.start_time) }}</div>
              <div>📍 场地：{{ booking.venue_name || booking.schedule?.venue_name || '-' }}</div>
            </div>
          <el-button 
            v-if="booking.status === 'confirmed'"
            link 
            type="danger" 
            size="small" 
            @click="handleCancel(booking)"
          >
            取消预约
          </el-button>
        </div>
      </div>
    </div>

    <!-- 预约确认弹窗 -->
    <el-dialog v-model="bookDialogVisible" title="确认预约" width="400px">
      <div class="book-confirm">
        <p>课程：{{ currentSchedule?.course_name }}</p>
        <p>时间：{{ formatTime(currentSchedule?.start_time) }}</p>
        <p>价格：¥{{ currentSchedule?.course?.price || 0 }}</p>
      </div>
      <template #footer>
        <el-button @click="bookDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmBook" :loading="submitting">确认预约</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getSchedules, getBookings, createBooking, cancelBooking,getUserInfo } from '@/api'

const schedules = ref([])
const myBookings = ref([])
const bookingLoading = ref({})
const submitting = ref(false)
const bookDialogVisible = ref(false)
const currentSchedule = ref(null)

// 已预约的课程排期ID列表
const bookedScheduleIds = ref([])

const getStatusText = (status) => {
  const map = {
    available: '可预约',
    full: '已满',
    ended: '已结束',
    pending: '待支付',
    confirmed: '已预约',
    cancelled: '已取消',
    completed: '已完成'
  }
  return map[status] || status
}

const getStatusType = (status) => {
  const map = {
    available: 'success',
    full: 'danger',
    ended: 'info',
    pending: 'warning',
    confirmed: 'success',
    cancelled: 'info',
    completed: ''
  }
  return map[status] || 'info'
}

const formatTime = (time) => {
  if (!time) return '-'
  return new Date(time).toLocaleString('zh-CN')
}

const hasBooked = (scheduleId) => {
  return bookedScheduleIds.value.includes(Number(scheduleId))
}

// 获取课程排期
const fetchSchedules = async () => {
  try {
    const res = await getSchedules({ page_size: 20 })
    schedules.value = res.results || res || []
    console.log('排期数据:', schedules.value)
  } catch (error) {
    console.error('获取课程排期失败', error)
  }
}

// 获取我的预约记录
const fetchMyBookings = async () => {
  try {
    const res = await getBookings()
    myBookings.value = res.results || res || []
    // 已预约的排期ID（包括 pending 和 confirmed）
    bookedScheduleIds.value = myBookings.value
      .filter(b => b.status === 'confirmed' || b.status === 'pending')
      .map(b => b.schedule)
    console.log('已预约排期ID:', bookedScheduleIds.value)
  } catch (error) {
    console.error('获取预约记录失败', error)
  }
}

// 点击预约
const handleBook = (schedule) => {
  if (hasBooked(schedule.id)) {
    ElMessage.info('您已预约过该课程')
    return
  }
  currentSchedule.value = schedule
  bookDialogVisible.value = true
}

// 确认预约
const confirmBook = async () => {
  submitting.value = true
  try {
    const userInfo = await getUserInfo()
    const memberId = userInfo.member?.id
    
    if (!memberId) {
      ElMessage.error('请先完善会员信息')
      return
    }
    
    await createBooking({
      schedule: currentSchedule.value.id,
      member: memberId
    })
    ElMessage.success('预约成功，请等待确认')
    bookDialogVisible.value = false
    await Promise.all([fetchSchedules(), fetchMyBookings()])
  } catch (error) {
    console.error('预约失败', error)
    let errorMsg = '预约失败'
    if (error.response?.data?.non_field_errors) {
      errorMsg = error.response.data.non_field_errors[0]
    } else if (error.response?.data?.message) {
      errorMsg = error.response.data.message
    }
    ElMessage.error(errorMsg)
  } finally {
    submitting.value = false
  }
}

// 取消预约
const handleCancel = (booking) => {
  ElMessageBox.confirm('确定要取消预约吗？', '提示', { type: 'warning' })
    .then(async () => {
      try {
        await cancelBooking(booking.id)
        ElMessage.success('取消成功')
        fetchMyBookings()
      } catch (error) {
        ElMessage.error('取消失败')
      }
    })
    .catch(() => {})
}

onMounted(() => {
  fetchSchedules()
  fetchMyBookings()
})
</script>

<script>
export default {
  name: 'CoursePage'
}
</script>

<style scoped>
.course-page {
  padding: 16px;
}

.page-title {
  margin-bottom: 20px;
  font-size: 20px;
  color: #333;
}

.section {
  margin-top: 30px;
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

.schedule-list, .booking-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.schedule-card, .booking-card {
  background: white;
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.schedule-header, .booking-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.course-name {
  font-size: 16px;
  font-weight: bold;
  color: #333;
}

.schedule-info, .booking-info {
  font-size: 13px;
  color: #666;
  line-height: 1.8;
  margin-bottom: 12px;
}

.book-confirm {
  line-height: 2;
  color: #333;
}
</style>