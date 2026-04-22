<!-- eslint-disable vue/multi-word-component-names -->
<template>
  <div class="member-layout">
    <!-- 顶部导航栏 -->
    <div class="header">
      <div class="logo">篮球俱乐部</div>
      <div class="header-right">
        <span>{{ username }}</span>
        <el-button link type="primary" @click="handleLogout" style="color: white">退出</el-button>
      </div>
    </div>

    <!-- 主要内容区域 -->
    <div class="main-content">
      <router-view />
    </div>

    <!-- 底部 TabBar -->
    <div class="tab-bar">
      <div 
        v-for="item in tabBarList" 
        :key="item.path"
        class="tab-item"
        :class="{ active: $route.path === item.path }"
        @click="goTo(item.path)"
      >
        <el-icon :size="24">
          <component :is="item.icon" />
        </el-icon>
        <span>{{ item.name }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

const router = useRouter()
const username = ref(localStorage.getItem('username') || '会员')

const tabBarList = [
  { path: '/', name: '首页', icon: 'HomeFilled' },
  { path: '/courses', name: '课程', icon: 'Calendar' },
  { path: '/venues', name: '场地', icon: 'Location' },
  { path: '/events', name: '赛事', icon: 'Trophy' },
    { path: '/ranking', name: '排行', icon: 'Trophy' }, 
  { path: '/team', name: '球队', icon: 'User' },  // 新增
  { path: '/profile', name: '我的', icon: 'User' }
]

const goTo = (path) => {
  router.push(path)
}

const handleLogout = () => {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  localStorage.removeItem('is_admin')
  localStorage.removeItem('username')
  ElMessage.success('已退出登录')
  router.push('/login')
}
</script>

<script>
export default {
  name: 'MemberLayout'
}
</script>

<style scoped>
.member-layout {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background-color: #f5f7fa;
}

.header {
  height: 60px;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
}

.logo {
  font-size: 20px;
  font-weight: bold;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 15px;
}

.main-content {
  flex: 1;
  overflow-y: auto;
  padding: 70px 16px 70px 16px;
}

.tab-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 60px;
  background-color: white;
  display: flex;
  justify-content: space-around;
  align-items: center;
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.05);
  border-top: 1px solid #eee;
  z-index: 100;
}

.tab-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  color: #999;
  transition: all 0.3s;
  font-size: 12px;
}

.tab-item.active {
  color: #1a1a2e;
  font-weight: 500;
}

.tab-item .el-icon {
  font-size: 22px;
}
</style>