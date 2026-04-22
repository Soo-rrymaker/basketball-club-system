<!-- eslint-disable vue/multi-word-component-names -->
<template>
  <el-container class="layout-container">
    <el-aside width="220px" class="sidebar">
      <div class="logo">篮球俱乐部系统</div>
      <el-menu :default-active="$route.path" router>
      <el-menu :default-active="$route.path" router>
        <el-menu-item index="/admin/members">会员管理</el-menu-item>
        <el-menu-item index="/admin/venues">场地管理</el-menu-item>
        <el-menu-item index="/admin/courses">课程管理</el-menu-item>
        <el-menu-item index="/admin/events">赛事管理</el-menu-item>
        <el-menu-item index="/admin/teams">球队管理</el-menu-item>
        <el-menu-item index="/admin/players">球员管理</el-menu-item>
        <el-menu-item index="/admin/coaches">教练管理</el-menu-item>
      </el-menu>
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

const router = useRouter()
const username = ref(localStorage.getItem('username') || '用户')

const handleLogout = () => {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  ElMessage.success('已退出登录')
  router.push('/login')
}
</script>

<script>
export default {
  name: 'AdminLayout'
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
}
</style>