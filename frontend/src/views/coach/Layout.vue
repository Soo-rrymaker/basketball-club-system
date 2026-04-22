<!-- eslint-disable vue/multi-word-component-names -->
<template>
  <el-container class="layout-container">
    <el-aside width="220px" class="sidebar">
      <div class="logo">教练端</div>
      <el-menu :default-active="$route.path" router>
        <el-menu-item index="/coach">
          <el-icon><HomeFilled /></el-icon>
          <span>首页</span>
        </el-menu-item>
        <el-menu-item index="/coach/courses">
          <el-icon><Calendar /></el-icon>
          <span>我的课程</span>
        </el-menu-item>
        <el-menu-item index="/coach/teams">
          <el-icon><User /></el-icon>
          <span>我的球队</span>
        </el-menu-item>
        <el-menu-item index="/coach/players">
          <el-icon><UserFilled /></el-icon>
          <span>球员列表</span>
        </el-menu-item>
        <el-menu-item index="/coach/player-stats">
          <el-icon><TrendCharts /></el-icon>
          <span>球员数据</span>
        </el-menu-item>
        <el-menu-item index="/coach/ranking">
          <el-icon><Trophy /></el-icon>
          <span>排行榜</span>
        </el-menu-item>
        <el-menu-item index="/coach/video-analysis">
          <el-icon><VideoCamera /></el-icon>
          <span>视频分析</span>
        </el-menu-item>
        <el-menu-item index="/coach/profile">
          <el-icon><User /></el-icon>
          <span>个人中心</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span>欢迎，{{ username }}</span>
        <el-button link @click="handleLogout">退出登录</el-button>
      </el-header>
      <el-main>
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  HomeFilled,
  Calendar,
  User,
  UserFilled,
  Trophy,
  TrendCharts,
  VideoCamera
} from '@element-plus/icons-vue'

const router = useRouter()
const username = ref(localStorage.getItem('username') || '教练')

const handleLogout = () => {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  localStorage.removeItem('is_admin')
  localStorage.removeItem('is_coach')
  localStorage.removeItem('username')
  ElMessage.success('已退出登录')
  router.push('/login')
}
</script>

<script>
export default {
  name: 'CoachLayout'
}
</script>

<style scoped>
.layout-container {
  height: 100vh;
}
.sidebar {
  background-color: #1a1a2e;
  color: white;
}
.logo {
  height: 60px;
  line-height: 60px;
  text-align: center;
  font-size: 18px;
  font-weight: bold;
  background-color: #0f0f1a;
}
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: white;
  box-shadow: 0 1px 4px rgba(0,0,0,0.1);
  padding: 0 20px;
}
.el-menu {
  border-right: none;
  background-color: #1a1a2e;
}
.el-menu-item {
  color: #ccc;
}
.el-menu-item:hover {
  background-color: #2a2a3e;
  color: white;
}
.el-menu-item.is-active {
  background-color: #2a2a3e;
  color: #409eff;
}
</style>