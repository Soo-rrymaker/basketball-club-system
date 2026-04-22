<template>
  <div class="login-container">
    <div class="login-card">
      <h1 class="title">篮球俱乐部管理系统</h1>
      <el-form :model="form" :rules="rules" ref="formRef">
        <el-form-item prop="username">
          <el-input 
            v-model="form.username" 
            placeholder="用户名"
            prefix-icon="User"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input 
            v-model="form.password" 
            type="password" 
            placeholder="密码"
            prefix-icon="Lock"
            size="large"
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" @click="handleLogin" :loading="loading" class="login-btn">
            登录
          </el-button>
        </el-form-item>
      </el-form>
      
      <div class="register-link">
        <span>还没有账号？</span>
        <el-link type="primary" @click="goToRegister">立即注册</el-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { login, getUserInfo } from '@/api'

const router = useRouter()
const formRef = ref()
const loading = ref(false)

const form = reactive({
  username: '',
  password: ''
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const handleLogin = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      loading.value = true
        try {
          const res = await login(form.username, form.password)
          localStorage.setItem('access_token', res.access)
          localStorage.setItem('refresh_token', res.refresh)
          
          // 存储登录API返回的角色信息
          localStorage.setItem('is_admin', res.is_admin || false)
          localStorage.setItem('is_coach', res.is_coach || false)
          localStorage.setItem('user_id', res.user_id)
          localStorage.setItem('username', res.username)
          
          // 如果用户是教练，保存教练姓名
          if (res.is_coach && res.coach_name) {
            localStorage.setItem('coach_name', res.coach_name)
          }
          
          // 获取用户信息
          try {
            const userInfo = await getUserInfo()
            localStorage.setItem('username', userInfo.username)
          } catch (e) {
            // 如果获取用户信息失败，使用登录API返回的用户名
            console.log('获取用户信息失败，使用登录API返回的用户名')
          }
          
          ElMessage.success('登录成功')
          
          const isAdmin = localStorage.getItem('is_admin') === 'true'
          const isCoach = localStorage.getItem('is_coach') === 'true'
          
          if (isAdmin) {
            router.push('/admin')
          } else if (isCoach) {
            router.push('/coach')
          } else {
            router.push('/')
          }
      } catch (error) {
        ElMessage.error('用户名或密码错误')
      } finally {
        loading.value = false
      }
    }
  })
}

const goToRegister = () => {
  router.push('/register')
}
</script>

<script>
export default {
  name: 'LoginPage'
}
</script>

<style scoped>
.login-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
}
.login-card {
  width: 400px;
  padding: 40px;
  background: white;
  border-radius: 16px;
  box-shadow: 0 10px 40px rgba(0,0,0,0.2);
}
.title {
  text-align: center;
  margin-bottom: 30px;
  color: #333;
  font-size: 24px;
}
.login-btn {
  width: 100%;
}

.register-link {
  text-align: center;
  margin-top: 20px;
  color: #666;
  font-size: 14px;
}

.register-link span {
  margin-right: 5px;
}
</style>
