<template>
  <div class="venue-page">
    <h2 class="page-title">场地预约</h2>

    <!-- 场地列表 -->
    <div v-if="venues.length === 0" class="empty-tip">暂无场地</div>
    <div v-else class="venue-list">
      <div v-for="venue in venues" :key="venue.id" class="venue-card">
        <div class="venue-header">
          <span class="venue-name">{{ venue.name }}</span>
          <el-tag :type="venue.status === 'available' ? 'success' : 'danger'" size="small">
            {{ venue.status === 'available' ? '可用' : '维护中' }}
          </el-tag>
        </div>
        <div class="venue-info">
          <div>🏀 类型：{{ venue.type === 'full' ? '全场' : '半场' }}</div>
          <div>💰 价格：¥{{ venue.price_per_hour }}/小时</div>
        </div>
        <el-button 
          type="primary" 
          size="small" 
          @click="handleBook(venue)"
          :disabled="venue.status !== 'available'"
        >
          立即预约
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
            <span class="venue-name">{{ booking.venue_name }}</span>
            <el-tag :type="getStatusType(booking.status)" size="small">
              {{ getStatusText(booking.status) }}
            </el-tag>
          </div>
          <div class="booking-info">
            <div>📅 日期：{{ formatDate(booking.start_time) }}</div>
            <div>⏰ 时间：{{ formatTimeSlot(booking.start_time, booking.end_time) }}</div>
            <div>💰 总价：¥{{ booking.total_price }}</div>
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

    <!-- 预约弹窗 -->
    <el-dialog v-model="bookDialogVisible" title="场地预约" width="500px">
      <el-form :model="bookForm" :rules="bookRules" ref="bookFormRef" label-width="100px">
        <el-form-item label="场地">
          <span>{{ currentVenue?.name }}</span>
        </el-form-item>
        <el-form-item label="预约日期" prop="date">
          <el-date-picker 
            v-model="bookForm.date" 
            type="date" 
            placeholder="选择日期"
            :disabled-date="disabledDate"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="时间段" prop="timeSlot">
          <el-select v-model="bookForm.timeSlot" style="width: 100%" placeholder="选择时间段">
            <el-option 
              v-for="slot in availableTimeSlots" 
              :key="slot.value"
              :label="slot.label"
              :value="slot.value"
              :disabled="isSlotBooked(slot)"
            >
              <span>{{ slot.label }}</span>
              <span v-if="isSlotBooked(slot)" style="color: #f56c6c; margin-left: 10px;">已预约</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="总价">
          <span>¥{{ calculateTotalPrice() }}</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="bookDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmBook" :loading="submitting">确认预约</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getVenues, getVenueBookings, createVenueBooking, cancelVenueBooking, getUserInfo } from '@/api'

const venues = ref([])
const myBookings = ref([])
const allBookings = ref([])  // 所有预约记录，用于冲突检测
const submitting = ref(false)
const bookDialogVisible = ref(false)
const currentVenue = ref(null)
const bookFormRef = ref()

const bookForm = ref({
  date: '',
  timeSlot: ''
})

// 时间段选项（1小时为单位）
const timeSlots = [
  { value: '09:00-10:00', label: '09:00 - 10:00', start: '09:00', end: '10:00' },
  { value: '10:00-11:00', label: '10:00 - 11:00', start: '10:00', end: '11:00' },
  { value: '11:00-12:00', label: '11:00 - 12:00', start: '11:00', end: '12:00' },
  { value: '12:00-13:00', label: '12:00 - 13:00', start: '12:00', end: '13:00' },
  { value: '13:00-14:00', label: '13:00 - 14:00', start: '13:00', end: '14:00' },
  { value: '14:00-15:00', label: '14:00 - 15:00', start: '14:00', end: '15:00' },
  { value: '15:00-16:00', label: '15:00 - 16:00', start: '15:00', end: '16:00' },
  { value: '16:00-17:00', label: '16:00 - 17:00', start: '16:00', end: '17:00' },
  { value: '17:00-18:00', label: '17:00 - 18:00', start: '17:00', end: '18:00' },
  { value: '18:00-19:00', label: '18:00 - 19:00', start: '18:00', end: '19:00' },
  { value: '19:00-20:00', label: '19:00 - 20:00', start: '19:00', end: '20:00' },
  { value: '20:00-21:00', label: '20:00 - 21:00', start: '20:00', end: '21:00' },
  { value: '21:00-22:00', label: '21:00 - 22:00', start: '21:00', end: '22:00' }
]

// 可用的时间段（过滤已过期的）
const availableTimeSlots = computed(() => {
  if (!bookForm.value.date) return timeSlots
  const selectedDate = new Date(bookForm.value.date)
  const today = new Date()
  const isToday = selectedDate.toDateString() === today.toDateString()
  
  return timeSlots.filter(slot => {
    if (isToday) {
      const slotHour = parseInt(slot.start.split(':')[0])
      const currentHour = today.getHours()
      return slotHour > currentHour
    }
    return true
  })
})

const bookRules = {
  date: [{ required: true, message: '请选择预约日期', trigger: 'change' }],
  timeSlot: [{ required: true, message: '请选择时间段', trigger: 'change' }]
}

const getStatusText = (status) => {
  const map = {
    pending: '待支付',
    confirmed: '已预约',
    cancelled: '已取消',
    completed: '已完成'
  }
  return map[status] || status
}

const getStatusType = (status) => {
  const map = {
    pending: 'warning',
    confirmed: 'success',
    cancelled: 'info',
    completed: ''
  }
  return map[status] || 'info'
}

const formatDate = (time) => {
  if (!time) return '-'
  return new Date(time).toLocaleDateString('zh-CN')
}

const formatTimeSlot = (startTime, endTime) => {
  if (!startTime || !endTime) return '-'
  const start = new Date(startTime)
  const end = new Date(endTime)
  return `${start.getHours()}:${String(start.getMinutes()).padStart(2, '0')} - ${end.getHours()}:${String(end.getMinutes()).padStart(2, '0')}`
}

// 禁止选择过去的日期
const disabledDate = (time) => {
  return time < new Date().setHours(0, 0, 0, 0)
}

// 检查时间段是否已被预约
const isSlotBooked = (slot) => {
  if (!bookForm.value.date || !currentVenue.value) return false
  
  const dateStr = new Date(bookForm.value.date).toISOString().split('T')[0]
  const startDateTime = `${dateStr} ${slot.start}:00`
  const endDateTime = `${dateStr} ${slot.end}:00`
  
  return allBookings.value.some(booking => {
    if (booking.venue !== currentVenue.value.id) return false
    if (booking.status !== 'confirmed') return false
    
    const bookingStart = new Date(booking.start_time)
    const bookingEnd = new Date(booking.end_time)
    const newStart = new Date(startDateTime)
    const newEnd = new Date(endDateTime)
    
    // 检查时间是否重叠
    return (newStart < bookingEnd && newEnd > bookingStart)
  })
}

// 计算总价
const calculateTotalPrice = () => {
  if (!currentVenue.value) return 0
  return currentVenue.value.price_per_hour
}

// 获取场地列表
const fetchVenues = async () => {
  try {
    const res = await getVenues({ page_size: 20 })
    venues.value = res.results || res || []
  } catch (error) {
    console.error('获取场地失败', error)
  }
}

// 获取所有预约记录（用于冲突检测）
const fetchAllBookings = async () => {
  try {
    const res = await getVenueBookings({ page_size: 100 })
    allBookings.value = res.results || res || []
  } catch (error) {
    console.error('获取预约记录失败', error)
  }
}

// 获取我的预约记录
const fetchMyBookings = async () => {
  try {
    const res = await getVenueBookings()
    myBookings.value = res.results || res || []
  } catch (error) {
    console.error('获取我的预约记录失败', error)
  }
}

// 点击预约
const handleBook = (venue) => {
  currentVenue.value = venue
  bookForm.value.date = ''
  bookForm.value.timeSlot = ''
  bookDialogVisible.value = true
}

// 确认预约
const confirmBook = async () => {
  if (!bookFormRef.value) return
  await bookFormRef.value.validate(async (valid) => {
    if (!valid) return
    
    const selectedSlot = timeSlots.find(s => s.value === bookForm.value.timeSlot)
    if (!selectedSlot) return
    
    const date = new Date(bookForm.value.date)
    const year = date.getFullYear()
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const day = String(date.getDate()).padStart(2, '0')
    const dateStr = `${year}-${month}-${day}`
    const startDateTime = `${dateStr} ${selectedSlot.start}:00`
    const endDateTime = `${dateStr} ${selectedSlot.end}:00`
    
    submitting.value = true
    try {
      const userInfo = await getUserInfo()
      const memberId = userInfo.member?.id
      
      if (!memberId) {
        ElMessage.error('请先完善会员信息')
        return
      }
      
      await createVenueBooking({
        venue: currentVenue.value.id,
        member: memberId,
        start_time: startDateTime,
        end_time: endDateTime,
        total_price: calculateTotalPrice()
      })
      ElMessage.success('预约成功')
      bookDialogVisible.value = false
      await Promise.all([fetchAllBookings(), fetchMyBookings()])
    } catch (error) {
      console.error('预约失败', error)
      let errorMsg = '预约失败'
      if (error.response?.data?.message) {
        errorMsg = error.response.data.message
      } else if (error.response?.data?.non_field_errors) {
        errorMsg = error.response.data.non_field_errors[0]
      }
      ElMessage.error(errorMsg)
    } finally {
      submitting.value = false
    }
  })
}

// 取消预约
const handleCancel = (booking) => {
  ElMessageBox.confirm('确定要取消预约吗？', '提示', { type: 'warning' })
    .then(async () => {
      try {
        await cancelVenueBooking(booking.id)
        ElMessage.success('取消成功')
        await Promise.all([fetchAllBookings(), fetchMyBookings()])
      } catch (error) {
        ElMessage.error('取消失败')
      }
    })
    .catch(() => {})
}

onMounted(() => {
  fetchVenues()
  fetchAllBookings()
  fetchMyBookings()
})
</script>

<script>
export default {
  name: 'VenuePage'
}
</script>

<style scoped>
.venue-page {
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

.venue-list, .booking-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.venue-card, .booking-card {
  background: white;
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.venue-header, .booking-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.venue-name {
  font-size: 16px;
  font-weight: bold;
  color: #333;
}

.venue-info, .booking-info {
  font-size: 13px;
  color: #666;
  line-height: 1.8;
  margin-bottom: 12px;
}
</style>