import { createRouter, createWebHistory } from 'vue-router'
import LoginPage from '@/views/LoginPage.vue'
import RegisterPage from '@/views/RegisterPage.vue'

// 会员端页面
import MemberLayout from '@/views/member/Layout.vue'
import HomePage from '@/views/member/HomePage.vue'
import CoursePage from '@/views/member/CoursePage.vue'
import VenuePage from '@/views/member/VenuePage.vue'
import EventPage from '@/views/member/EventPage.vue'
import ProfilePage from '@/views/member/ProfilePage.vue'
import TeamPage from '@/views/member/TeamPage.vue'

// 管理员端页面
import AdminLayout from '@/views/admin/Layout.vue'
import MemberManage from '@/views/admin/MemberManage.vue'
import VenueManage from '@/views/admin/VenueManage.vue'
import CourseManage from '@/views/admin/CourseManage.vue'
import EventManage from '@/views/admin/EventManage.vue'
import TeamManage from '@/views/admin/TeamManage.vue'
import PlayerManage from '@/views/admin/PlayerManage.vue'
import CoachManage from '@/views/admin/CoachManage.vue'
import RankingPage from '@/views/member/RankingPage.vue'

// 教练端页面
import CoachLayout from '@/views/coach/Layout.vue'
import CoachDashboardPage from '@/views/coach/DashboardPage.vue'
import CoachCoursesPage from '@/views/coach/CoursesPage.vue'
import CoachTeamsPage from '@/views/coach/TeamsPage.vue'
import CoachPlayersPage from '@/views/coach/PlayersPage.vue'
import CoachPlayerStatsPage from '@/views/coach/PlayerStatsPage.vue'
import CoachRankingPage from '@/views/coach/RankingPage.vue'
import CoachProfilePage from '@/views/coach/ProfilePage.vue'
import VideoAnalysisPage from '@/views/coach/VideoAnalysisPage.vue'

const routes = [
  { path: '/login', name: 'Login', component: LoginPage },
  { path: '/register', name: 'Register', component: RegisterPage },
  
  // 会员端路由
  {
    path: '/',
    component: MemberLayout,
    meta: { requiresAuth: true, role: 'member' },
    children: [
      { path: '', name: 'Home', component: HomePage },
      { path: 'courses', name: 'MemberCourse', component: CoursePage },
      { path: 'venues', name: 'MemberVenue', component: VenuePage },
      { path: 'events', name: 'MemberEvent', component: EventPage },
      { path: 'profile', name: 'Profile', component: ProfilePage },
      { path: 'team', name: 'Team', component: TeamPage },
      { path: 'ranking', name: 'Ranking', component: RankingPage }
    ]
  },
  
  // 管理员端路由
  {
    path: '/admin',
    component: AdminLayout,
    meta: { requiresAuth: true, role: 'admin' },
    children: [
      { path: '', redirect: '/admin/members' },
      { path: 'members', name: 'MemberManage', component: MemberManage },
      { path: 'venues', name: 'VenueManage', component: VenueManage },
      { path: 'courses', name: 'CourseManage', component: CourseManage },
      { path: 'events', name: 'EventManage', component: EventManage },
      { path: 'teams', name: 'TeamManage', component: TeamManage },
      { path: 'players', name: 'PlayerManage', component: PlayerManage },
      { path: 'coaches', component: CoachManage, meta: { requiresAuth: true } }
    ]
  },
  
  // 教练端路由
  {
    path: '/coach',
    component: CoachLayout,
    meta: { requiresAuth: true, role: 'coach' },
    children: [
      { path: '', name: 'CoachDashboard', component: CoachDashboardPage },
      { path: 'courses', name: 'CoachCourses', component: CoachCoursesPage },
      { path: 'teams', name: 'CoachTeams', component: CoachTeamsPage },
      { path: 'players', name: 'CoachPlayers', component: CoachPlayersPage },
      { path: 'player-stats', name: 'CoachPlayerStats', component: CoachPlayerStatsPage },
      { path: 'ranking', name: 'CoachRanking', component: CoachRankingPage },
      { path: 'profile', name: 'CoachProfile', component: CoachProfilePage },
      { path: 'video-analysis', name: 'CoachVideoAnalysis', component: VideoAnalysisPage }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('access_token')
  const isAdmin = localStorage.getItem('is_admin') === 'true'
  const isCoach = localStorage.getItem('is_coach') === 'true'
  
  if (to.meta.requiresAuth && !token) {
    next('/login')
  } else if (to.path === '/login' && token) {
    if (isAdmin) {
      next('/admin')
    } else if (isCoach) {
      next('/coach')
    } else {
      next('/')
    }
  } else if (to.meta.role === 'admin' && !isAdmin) {
    // 如果不是管理员，重定向到对应角色首页
    if (isCoach) {
      next('/coach')
    } else {
      next('/')
    }
  } else if (to.meta.role === 'coach' && !isCoach) {
    // 如果不是教练，重定向到对应角色首页
    if (isAdmin) {
      next('/admin')
    } else {
      next('/')
    }
  } else if (to.meta.role === 'member' && (isAdmin || isCoach)) {
    // 如果是管理员或教练，重定向到对应角色首页
    if (isAdmin) {
      next('/admin')
    } else if (isCoach) {
      next('/coach')
    }
  } else {
    next()
  }
})

export default router