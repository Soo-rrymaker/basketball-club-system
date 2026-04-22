<template>
  <div class="home-page">
    <!-- 欢迎横幅 -->
    <div class="welcome-banner">
      <h2>欢迎回来，{{ username }}</h2>
      <p>享受篮球，挥洒汗水</p>
    </div>

    <!-- 快捷入口 -->
    <div class="quick-actions">
      <div class="action-card" @click="goTo('/courses')">
        <div class="icon">📅</div>
        <div class="title">课程预约</div>
      </div>
      <div class="action-card" @click="goTo('/venues')">
        <div class="icon">🏀</div>
        <div class="title">场地预约</div>
      </div>
      <div class="action-card" @click="goTo('/events')">
        <div class="icon">🏆</div>
        <div class="title">赛事报名</div>
      </div>
    </div>

    <!-- 推荐课程 -->
    <div class="section">
      <div class="section-header">
        <h3>推荐课程</h3>
        <span class="more" @click="goTo('/courses')">查看更多 ></span>
      </div>
      <div class="course-list">
        <div v-for="course in recommendCourses" :key="course.id" class="course-card">
          <div class="course-name">{{ course.name }}</div>
          <div class="course-info">教练：{{ course.coach }}</div>
          <div class="course-info">价格：¥{{ course.price }}</div>
          <el-button size="small" type="primary" @click.stop="goTo('/courses')">预约</el-button>
        </div>
      </div>
    </div>

    <!-- 近期赛事 -->
    <div class="section">
      <div class="section-header">
        <h3>近期赛事</h3>
        <span class="more" @click="goTo('/events')">查看更多 ></span>
      </div>
      <div class="event-list">
        <div v-for="event in recentEvents" :key="event.id" class="event-card">
          <div class="event-name">{{ event.name }}</div>
          <div class="event-info">{{ event.start_date }} 至 {{ event.end_date }}</div>
          <div class="event-info">{{ event.location }}</div>
          <el-button size="small" type="primary" @click.stop="goTo('/events')">报名</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getCourses, getEvents } from '@/api'

const router = useRouter()
const username = ref(localStorage.getItem('username') || '会员')
const recommendCourses = ref([])
const recentEvents = ref([])

const goTo = (path) => {
  router.push(path)
}

const fetchCourses = async () => {
  try {
    const res = await getCourses({ page_size: 3 })
    recommendCourses.value = res.results || res || []
  } catch (error) {
    console.error('获取课程失败', error)
  }
}

const fetchEvents = async () => {
  try {
    const res = await getEvents({ page_size: 2, status: 'registering' })
    recentEvents.value = res.results || res || []
  } catch (error) {
    console.error('获取赛事失败', error)
  }
}

onMounted(() => {
  fetchCourses()
  fetchEvents()
})
</script>

<script>
export default {
  name: 'HomePage'
}
</script>

<style scoped>
.home-page {
  padding-bottom: 10px;
}

.welcome-banner {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: white;
  padding: 30px 20px;
  border-radius: 16px;
  margin-bottom: 20px;
}

.welcome-banner h2 {
  margin-bottom: 8px;
}

.quick-actions {
  display: flex;
  gap: 16px;
  margin-bottom: 24px;
}

.action-card {
  flex: 1;
  background: white;
  padding: 16px;
  border-radius: 12px;
  text-align: center;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  transition: transform 0.2s;
}

.action-card:hover {
  transform: translateY(-2px);
}

.action-card .icon {
  font-size: 32px;
  margin-bottom: 8px;
}

.action-card .title {
  font-size: 14px;
  color: #333;
}

.section {
  margin-bottom: 24px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.section-header h3 {
  font-size: 18px;
  color: #333;
}

.more {
  color: #1a1a2e;
  font-size: 13px;
  cursor: pointer;
}

.course-list {
  display: flex;
  gap: 12px;
  overflow-x: auto;
}

.course-card {
  flex: 0 0 160px;
  background: white;
  padding: 12px;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.course-name {
  font-weight: bold;
  margin-bottom: 8px;
}

.course-info {
  font-size: 12px;
  color: #666;
  margin-bottom: 8px;
}

.event-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.event-card {
  background: white;
  padding: 16px;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.event-name {
  font-weight: bold;
  margin-bottom: 8px;
}

.event-info {
  font-size: 13px;
  color: #666;
  margin-bottom: 4px;
}
</style>