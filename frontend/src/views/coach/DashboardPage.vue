<template>
  <div class="dashboard">
    <div class="welcome-card">
      <h2>欢迎回来，{{ username }}教练！</h2>
      <p>今天是 {{ currentDate }}，祝您工作顺利！</p>
    </div>

    <div class="stats-cards">
      <el-row :gutter="20">
        <el-col :span="6">
          <el-card class="stat-card">
            <div class="stat-content">
              <div class="stat-icon" style="background-color: #409eff;">
                <el-icon><Calendar /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-value">{{ stats.courseCount || 0 }}</div>
                <div class="stat-label">我的课程</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card class="stat-card">
            <div class="stat-content">
              <div class="stat-icon" style="background-color: #67c23a;">
                <el-icon><User /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-value">{{ stats.teamCount || 0 }}</div>
                <div class="stat-label">我的球队</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card class="stat-card">
            <div class="stat-content">
              <div class="stat-icon" style="background-color: #e6a23c;">
                <el-icon><UserFilled /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-value">{{ stats.playerCount || 0 }}</div>
                <div class="stat-label">球员总数</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card class="stat-card">
            <div class="stat-content">
              <div class="stat-icon" style="background-color: #f56c6c;">
                <el-icon><Trophy /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-value">{{ stats.upcomingCourses || 0 }}</div>
                <div class="stat-label">即将开课</div>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </div>

    <div class="content-section">
      <el-row :gutter="20">
        <el-col :span="12">
          <el-card class="section-card">
            <template #header>
              <div class="card-header">
                <span>今日课程</span>
                <el-button type="primary" link @click="goToCourses">查看全部</el-button>
              </div>
            </template>
            <div v-if="todayCourses.length > 0">
              <div v-for="course in todayCourses" :key="course.id" class="course-item">
                <div class="course-info">
                  <div class="course-name">{{ course.course_name }}</div>
                  <div class="course-time">{{ formatTime(course.start_time) }} - {{ formatTime(course.end_time) }}</div>
                  <div class="course-venue">{{ course.venue_name }}</div>
                </div>
                <div class="course-stats">
                  <span class="enrolled">{{ course.enrolled }}/{{ course.max_students }}人</span>
                  <el-tag :type="course.status === 'available' ? 'success' : 'info'" size="small">
                    {{ getStatusText(course.status) }}
                  </el-tag>
                </div>
              </div>
            </div>
            <div v-else class="empty-state">
              <el-empty description="今日暂无课程" :image-size="80" />
            </div>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card class="section-card">
            <template #header>
              <div class="card-header">
                <span>我的球队</span>
                <el-button type="primary" link @click="goToTeams">查看全部</el-button>
              </div>
            </template>
            <div v-if="myTeams.length > 0">
              <div v-for="team in myTeams" :key="team.id" class="team-item">
                <div class="team-info">
                  <div class="team-name">{{ team.name }}</div>
                  <div class="team-details">
                    <span>成立时间：{{ formatDate(team.establish_date) }}</span>
                    <span>球员：{{ team.player_count || 0 }}人</span>
                  </div>
                </div>
                <div class="team-role">
                  <el-tag :type="team.role === '主教练' ? 'primary' : 'success'" size="small">
                    {{ team.role }}
                  </el-tag>
                </div>
              </div>
            </div>
            <div v-else class="empty-state">
              <el-empty description="暂无负责的球队" :image-size="80" />
            </div>
          </el-card>
        </el-col>
      </el-row>
    </div>

    <div class="content-section">
      <el-card class="section-card">
        <template #header>
          <div class="card-header">
            <span>近期课程安排</span>
          </div>
        </template>
        <el-calendar v-model="calendarDate">
          <template #date-cell="{ data }">
            <div class="calendar-cell">
              <div class="calendar-date">{{ data.day.split('-').slice(2).join('-') }}</div>
              <div v-if="getCoursesForDate(data.day).length > 0" class="calendar-courses">
                <div v-for="course in getCoursesForDate(data.day)" :key="course.id" class="calendar-course">
                  <div class="course-dot" :style="{ backgroundColor: getCourseColor(course) }"></div>
                  <div class="course-title">{{ course.course_name }}</div>
                </div>
              </div>
            </div>
          </template>
        </el-calendar>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Calendar, User, UserFilled, Trophy } from '@element-plus/icons-vue'
import { getCourses, getSchedules } from '@/api/index'
import { getTeams } from '@/api/index'
import { getPlayers } from '@/api/index'

const router = useRouter()
const username = ref(localStorage.getItem('username') || '教练')
const currentDate = ref(new Date().toLocaleDateString('zh-CN', {
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'long'
}))

const stats = ref({
  courseCount: 0,
  teamCount: 0,
  playerCount: 0,
  upcomingCourses: 0
})

const todayCourses = ref([])
const myTeams = ref([])
const upcomingCourses = ref([])
const calendarDate = ref(new Date())

// 模拟数据 - 实际项目中应该从API获取
const mockData = {
  todayCourses: [
    {
      id: 1,
      course_name: '基础投篮训练',
      start_time: '2024-01-15T14:00:00',
      end_time: '2024-01-15T15:30:00',
      venue_name: '1号篮球场',
      enrolled: 12,
      max_students: 20,
      status: 'available'
    },
    {
      id: 2,
      course_name: '进阶运球技巧',
      start_time: '2024-01-15T16:00:00',
      end_time: '2024-01-15T17:30:00',
      venue_name: '2号篮球场',
      enrolled: 18,
      max_students: 20,
      status: 'full'
    }
  ],
  myTeams: [
    {
      id: 1,
      name: '猛龙队',
      establish_date: '2023-01-01',
      player_count: 12,
      role: '主教练'
    },
    {
      id: 2,
      name: '飞鹰队',
      establish_date: '2023-03-15',
      player_count: 10,
      role: '助理教练'
    }
  ],
  upcomingCourses: [
    {
      id: 3,
      course_name: '防守战术训练',
      date: '2024-01-16',
      color: '#409eff'
    },
    {
      id: 4,
      course_name: '体能训练',
      date: '2024-01-17',
      color: '#67c23a'
    }
  ]
}

onMounted(async () => {
  console.log('DashboardPage mounted, username:', username.value)
  console.log('LocalStorage user_id:', localStorage.getItem('user_id'))
  console.log('LocalStorage is_coach:', localStorage.getItem('is_coach'))
  await loadDashboardData()
})

const loadDashboardData = async () => {
  try {
    console.log('开始加载仪表盘数据...')
    
    // 获取教练ID（从localStorage）
    const coachId = localStorage.getItem('user_id')
    console.log('教练ID:', coachId)
    
    if (coachId) {
      try {
        // 获取我的课程 - 使用教练ID过滤
        console.log('获取课程数据...')
        const coursesResponse = await getCourses({ coach_id: coachId })
        console.log('课程响应:', coursesResponse)
        stats.value.courseCount = coursesResponse.data?.length || 0
        
        // 获取课程排期 - 今天
        const today = new Date().toISOString().split('T')[0]
        const tomorrow = new Date(new Date().setDate(new Date().getDate() + 1)).toISOString().split('T')[0]
        console.log('获取今日课程排期:', today, '到', tomorrow)
        const schedulesResponse = await getSchedules({ 
          start_time__gte: today,
          start_time__lt: tomorrow
        })
        console.log('排期响应:', schedulesResponse)
        todayCourses.value = schedulesResponse.data || []
        
        // 获取我的球队 - 使用教练ID
        console.log('获取球队数据...')
        const teamsResponse = await getTeams({ coach_id: coachId })
        console.log('球队响应:', teamsResponse)
        stats.value.teamCount = teamsResponse.data?.length || 0
        myTeams.value = teamsResponse.data || []
        
        // 获取球员总数
        console.log('获取球员数据...')
        const playersResponse = await getPlayers()
        console.log('球员响应:', playersResponse)
        stats.value.playerCount = playersResponse.data?.length || 0
        
        // 获取即将开课的课程
        console.log('获取即将开课数据...')
        const upcomingResponse = await getSchedules({
          start_time__gte: new Date().toISOString(),
          status: 'available'
        })
        console.log('即将开课响应:', upcomingResponse)
        stats.value.upcomingCourses = upcomingResponse.data?.length || 0
        
        console.log('仪表盘数据加载完成')
      } catch (apiError) {
        console.error('API调用失败，使用模拟数据:', apiError)
        useMockData()
      }
    } else {
      console.log('没有教练ID，使用模拟数据')
      // 如果没有教练ID，使用模拟数据
      useMockData()
    }
    
  } catch (error) {
    console.error('加载仪表盘数据失败:', error)
    // 使用模拟数据
    useMockData()
  }
}

const useMockData = () => {
  todayCourses.value = mockData.todayCourses
  myTeams.value = mockData.myTeams
  upcomingCourses.value = mockData.upcomingCourses
  stats.value = {
    courseCount: 8,
    teamCount: 2,
    playerCount: 22,
    upcomingCourses: 3
  }
}

const formatTime = (timeString) => {
  if (!timeString) return ''
  const date = new Date(timeString)
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

const formatDate = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('zh-CN')
}

const getStatusText = (status) => {
  const statusMap = {
    'available': '可预约',
    'full': '已满',
    'ended': '已结束'
  }
  return statusMap[status] || status
}

const getCoursesForDate = (date) => {
  return upcomingCourses.value.filter(course => course.date === date)
}

const getCourseColor = (course) => {
  return course.color || '#409eff'
}

const goToCourses = () => {
  router.push('/coach/courses')
}

const goToTeams = () => {
  router.push('/coach/teams')
}
</script>

<script>
export default {
  name: 'CoachDashboard'
}
</script>

<style scoped>
.dashboard {
  padding: 20px;
}

.welcome-card {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: white;
  padding: 24px;
  border-radius: 8px;
  margin-bottom: 24px;
}

.welcome-card h2 {
  margin: 0 0 8px 0;
  font-size: 24px;
}

.welcome-card p {
  margin: 0;
  opacity: 0.9;
}

.stats-cards {
  margin-bottom: 24px;
}

.stat-card {
  height: 120px;
}

.stat-content {
  display: flex;
  align-items: center;
  height: 100%;
}

.stat-icon {
  width: 60px;
  height: 60px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 16px;
}

.stat-icon .el-icon {
  font-size: 28px;
  color: white;
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  margin-bottom: 4px;
}

.stat-label {
  color: #666;
  font-size: 14px;
}

.content-section {
  margin-bottom: 24px;
}

.section-card {
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.course-item, .team-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid #eee;
}

.course-item:last-child, .team-item:last-child {
  border-bottom: none;
}

.course-info, .team-info {
  flex: 1;
}

.course-name, .team-name {
  font-weight: 500;
  margin-bottom: 4px;
}

.course-time, .course-venue, .team-details {
  font-size: 12px;
  color: #666;
}

.team-details {
  display: flex;
  gap: 12px;
}

.course-stats, .team-role {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.enrolled {
  font-size: 12px;
  color: #666;
}

.empty-state {
  padding: 40px 0;
}

.calendar-cell {
  height: 100%;
  padding: 4px;
}

.calendar-date {
  font-size: 12px;
  margin-bottom: 4px;
}

.calendar-courses {
  max-height: 60px;
  overflow-y: auto;
}

.calendar-course {
  display: flex;
  align-items: center;
  margin-bottom: 2px;
  font-size: 10px;
}

.course-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  margin-right: 4px;
}

.course-title {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>