<template>
  <div class="courses-page">
    <div class="page-header">
      <h2>我的课程</h2>
      <div class="header-actions">
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          @change="handleDateChange"
        />
        <el-select v-model="statusFilter" placeholder="状态筛选" @change="handleFilterChange">
          <el-option label="全部" value="" />
          <el-option label="可预约" value="available" />
          <el-option label="已满" value="full" />
          <el-option label="已结束" value="ended" />
        </el-select>
      </div>
    </div>

    <el-card class="courses-card">
      <template #header>
        <div class="card-header">
          <span>课程排期列表</span>
          <span class="total-count">共 {{ filteredCourses.length }} 个课程</span>
        </div>
      </template>

      <div v-if="loading" class="loading-state">
        <el-skeleton :rows="5" animated />
      </div>

      <div v-else-if="filteredCourses.length === 0" class="empty-state">
        <el-empty description="暂无课程数据" :image-size="100" />
      </div>

      <div v-else class="courses-list">
        <div v-for="course in paginatedCourses" :key="course.id" class="course-card">
          <div class="course-header">
            <div class="course-title">
              <h3>{{ course.course_name }}</h3>
              <el-tag :type="getStatusType(course.status)" size="small">
                {{ getStatusText(course.status) }}
              </el-tag>
            </div>
            <div class="course-time">
              <el-icon><Clock /></el-icon>
              <span>{{ formatDateTime(course.start_time) }} - {{ formatTime(course.end_time) }}</span>
            </div>
          </div>

          <div class="course-details">
            <div class="detail-item">
              <el-icon><Location /></el-icon>
              <span>{{ course.venue_name || '未指定场地' }}</span>
            </div>
            <div class="detail-item">
              <el-icon><User /></el-icon>
              <span>教练：{{ course.coach_name || username }}</span>
            </div>
            <div class="detail-item">
              <el-icon><UserFilled /></el-icon>
              <span>报名：{{ course.enrolled }}/{{ course.max_students }}人</span>
            </div>
            <div class="detail-item">
              <el-icon><Money /></el-icon>
              <span>价格：¥{{ course.price || '免费' }}</span>
            </div>
          </div>

          <div class="course-description">
            <p>{{ course.description || '暂无课程描述' }}</p>
          </div>

          <div class="course-actions">
            <div class="enrollment-info">
              <el-progress 
                :percentage="getEnrollmentPercentage(course)" 
                :stroke-width="8"
                :color="getProgressColor(course)"
              />
              <span class="enrollment-text">{{ getEnrollmentText(course) }}</span>
            </div>
            <div class="action-buttons">
              <el-button type="info" size="small" @click="viewCourseDetails(course)">
                查看详情
              </el-button>
              <el-button 
                type="primary" 
                size="small" 
                :disabled="course.status !== 'available'"
                @click="viewEnrollmentList(course)"
              >
                查看报名学员
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <div v-if="filteredCourses.length > 0" class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="filteredCourses.length"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 课程详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="selectedCourse?.course_name"
      width="600px"
    >
      <div v-if="selectedCourse" class="course-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="课程名称">{{ selectedCourse.course_name }}</el-descriptions-item>
          <el-descriptions-item label="课程状态">
            <el-tag :type="getStatusType(selectedCourse.status)" size="small">
              {{ getStatusText(selectedCourse.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="上课时间">
            {{ formatDateTime(selectedCourse.start_time) }} - {{ formatTime(selectedCourse.end_time) }}
          </el-descriptions-item>
          <el-descriptions-item label="上课场地">{{ selectedCourse.venue_name }}</el-descriptions-item>
          <el-descriptions-item label="教练">{{ selectedCourse.coach_name || username }}</el-descriptions-item>
          <el-descriptions-item label="最大人数">{{ selectedCourse.max_students }}人</el-descriptions-item>
          <el-descriptions-item label="已报名">{{ selectedCourse.enrolled }}人</el-descriptions-item>
          <el-descriptions-item label="剩余名额">{{ selectedCourse.max_students - selectedCourse.enrolled }}人</el-descriptions-item>
          <el-descriptions-item label="课程价格" :span="2">
            ¥{{ selectedCourse.price || '免费' }}
          </el-descriptions-item>
          <el-descriptions-item label="课程描述" :span="2">
            {{ selectedCourse.description || '暂无描述' }}
          </el-descriptions-item>
        </el-descriptions>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="detailDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 报名学员对话框 -->
    <el-dialog
      v-model="enrollmentDialogVisible"
      :title="`${selectedCourse?.course_name} - 报名学员`"
      width="800px"
    >
      <div v-if="selectedCourse" class="enrollment-list">
        <el-table :data="enrollmentList" style="width: 100%">
          <el-table-column prop="member_name" label="学员姓名" width="120" />
          <el-table-column prop="phone" label="手机号" width="130" />
          <el-table-column prop="gender" label="性别" width="80">
            <template #default="scope">
              {{ scope.row.gender === 'M' ? '男' : '女' }}
            </template>
          </el-table-column>
          <el-table-column prop="level" label="会员等级" width="100">
            <template #default="scope">
              <el-tag size="small" :type="getLevelType(scope.row.level)">
                {{ getLevelText(scope.row.level) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="booking_time" label="报名时间" width="180">
            <template #default="scope">
              {{ formatDateTime(scope.row.booking_time) }}
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="scope">
              <el-tag size="small" :type="scope.row.status === 'confirmed' ? 'success' : 'info'">
                {{ scope.row.status === 'confirmed' ? '已确认' : '待确认' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="enrollmentDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Clock, Location, User, UserFilled, Money } from '@element-plus/icons-vue'
import { getSchedules, getCourses, getBookings } from '@/api/index'

const username = ref(localStorage.getItem('coach_name') || localStorage.getItem('username') || '教练')
const loading = ref(true)
const courses = ref([])
const dateRange = ref([])
const statusFilter = ref('')
const currentPage = ref(1)
const pageSize = ref(10)

// 对话框相关
const detailDialogVisible = ref(false)
const enrollmentDialogVisible = ref(false)
const selectedCourse = ref(null)
const enrollmentList = ref([])

// 模拟数据
const mockCourses = [
  {
    id: 1,
    course_name: '基础投篮训练',
    start_time: '2024-01-15T14:00:00',
    end_time: '2024-01-15T15:30:00',
    venue_name: '1号篮球场',
    coach_name: '张教练',
    enrolled: 12,
    max_students: 20,
    price: 100,
    status: 'available',
    description: '适合初学者的投篮基础训练，包括投篮姿势、发力技巧等。'
  },
  {
    id: 2,
    course_name: '进阶运球技巧',
    start_time: '2024-01-15T16:00:00',
    end_time: '2024-01-15T17:30:00',
    venue_name: '2号篮球场',
    coach_name: '李教练',
    enrolled: 18,
    max_students: 20,
    price: 150,
    status: 'full',
    description: '提升运球技巧，包括变向、背后运球、胯下运球等高级技巧。'
  },
  {
    id: 3,
    course_name: '防守战术训练',
    start_time: '2024-01-16T09:00:00',
    end_time: '2024-01-16T11:00:00',
    venue_name: '3号篮球场',
    coach_name: '王教练',
    enrolled: 8,
    max_students: 15,
    price: 120,
    status: 'available',
    description: '学习防守站位、协防、包夹等防守战术。'
  },
  {
    id: 4,
    course_name: '体能训练',
    start_time: '2024-01-16T14:00:00',
    end_time: '2024-01-16T16:00:00',
    venue_name: '健身房',
    coach_name: '赵教练',
    enrolled: 10,
    max_students: 12,
    price: 80,
    status: 'available',
    description: '提升篮球专项体能，包括耐力、爆发力、核心力量训练。'
  },
  {
    id: 5,
    course_name: '团队配合训练',
    start_time: '2024-01-17T10:00:00',
    end_time: '2024-01-17T12:00:00',
    venue_name: '1号篮球场',
    coach_name: '张教练',
    enrolled: 15,
    max_students: 20,
    price: 200,
    status: 'available',
    description: '学习团队进攻配合，包括挡拆、传切、快攻等战术。'
  }
]

const mockEnrollment = [
  {
    id: 1,
    member_name: '张三',
    phone: '13800138001',
    gender: 'M',
    level: 'gold',
    booking_time: '2024-01-14T10:30:00',
    status: 'confirmed'
  },
  {
    id: 2,
    member_name: '李四',
    phone: '13800138002',
    gender: 'M',
    level: 'silver',
    booking_time: '2024-01-14T11:15:00',
    status: 'confirmed'
  },
  {
    id: 3,
    member_name: '王五',
    phone: '13800138003',
    gender: 'F',
    level: 'normal',
    booking_time: '2024-01-14T14:20:00',
    status: 'confirmed'
  }
]

onMounted(async () => {
  await loadCourses()
})

const loadCourses = async () => {
  try {
    loading.value = true
    const coachName = username.value
    
    // 获取课程排期
    const schedulesResponse = await getSchedules({})
    const schedules = schedulesResponse.data || []
    
    // 获取课程信息
    const coursesResponse = await getCourses({ coach: coachName })
    const courseMap = {}
    coursesResponse.data?.forEach(course => {
      courseMap[course.id] = course
    })
    
    // 合并数据
    courses.value = schedules.map(schedule => {
      const course = courseMap[schedule.course] || {}
      return {
        id: schedule.id,
        course_name: course.name || '未知课程',
        start_time: schedule.start_time,
        end_time: schedule.end_time,
        venue_name: schedule.venue?.name || '未指定场地',
        coach_name: course.coach || coachName,
        enrolled: schedule.enrolled || 0,
        max_students: schedule.max_students || 20,
        price: course.price || 0,
        status: schedule.status || 'available',
        description: course.description || ''
      }
    })
    
  } catch (error) {
    console.error('加载课程数据失败:', error)
    // 使用模拟数据
    courses.value = mockCourses
  } finally {
    loading.value = false
  }
}

// 计算属性
const filteredCourses = computed(() => {
  let result = [...courses.value]
  
  // 按状态筛选
  if (statusFilter.value) {
    result = result.filter(course => course.status === statusFilter.value)
  }
  
  // 按日期筛选
  if (dateRange.value && dateRange.value.length === 2) {
    const [startDate, endDate] = dateRange.value
    result = result.filter(course => {
      const courseDate = new Date(course.start_time)
      return courseDate >= startDate && courseDate <= endDate
    })
  }
  
  return result
})

const paginatedCourses = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return filteredCourses.value.slice(start, end)
})

// 工具函数
const formatDateTime = (dateTime) => {
  if (!dateTime) return ''
  const date = new Date(dateTime)
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const formatTime = (dateTime) => {
  if (!dateTime) return ''
  const date = new Date(dateTime)
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

const getStatusText = (status) => {
  const statusMap = {
    'available': '可预约',
    'full': '已满',
    'ended': '已结束'
  }
  return statusMap[status] || status
}

const getStatusType = (status) => {
  const typeMap = {
    'available': 'success',
    'full': 'warning',
    'ended': 'info'
  }
  return typeMap[status] || 'info'
}

const getEnrollmentPercentage = (course) => {
  if (!course.max_students) return 0
  return Math.round((course.enrolled / course.max_students) * 100)
}

const getProgressColor = (course) => {
  const percentage = getEnrollmentPercentage(course)
  if (percentage >= 90) return '#f56c6c'
  if (percentage >= 70) return '#e6a23c'
  return '#67c23a'
}

const getEnrollmentText = (course) => {
  const remaining = course.max_students - course.enrolled
  if (remaining <= 0) return '已满员'
  return `剩余 ${remaining} 个名额`
}

const getLevelText = (level) => {
  const levelMap = {
    'normal': '普通会员',
    'silver': '银卡会员',
    'gold': '金卡会员'
  }
  return levelMap[level] || level
}

const getLevelType = (level) => {
  const typeMap = {
    'normal': '',
    'silver': 'info',
    'gold': 'warning'
  }
  return typeMap[level] || ''
}

// 事件处理
const handleDateChange = () => {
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

const viewCourseDetails = (course) => {
  selectedCourse.value = course
  detailDialogVisible.value = true
}

const viewEnrollmentList = async (course) => {
  selectedCourse.value = course
  try {
    // 获取报名学员
    const response = await getBookings({ schedule: course.id })
    enrollmentList.value = response.data || []
  } catch (error) {
    console.error('加载报名学员失败:', error)
    // 使用模拟数据
    enrollmentList.value = mockEnrollment
  }
  enrollmentDialogVisible.value = true
}
</script>
