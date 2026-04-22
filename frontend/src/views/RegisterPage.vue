<template>
  <div class="register-container">
    <div class="register-card">
      <h1 class="title">注册新账号</h1>
      <el-form :model="form" :rules="rules" ref="formRef">
        <!-- 角色选择 -->
        <el-form-item label="注册类型" prop="role">
          <el-radio-group v-model="form.role" @change="handleRoleChange">
            <el-radio label="player">球员注册</el-radio>
            <el-radio label="coach">教练注册</el-radio>
          </el-radio-group>
        </el-form-item>
        
        <el-form-item prop="username">
          <el-input 
            v-model="form.username" 
            placeholder="用户名"
            prefix-icon="User"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="email">
          <el-input 
            v-model="form.email" 
            placeholder="邮箱（可选）"
            prefix-icon="Message"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input 
            v-model="form.password" 
            type="password" 
            placeholder="密码（至少6位）"
            prefix-icon="Lock"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="confirmPassword">
          <el-input 
            v-model="form.confirmPassword" 
            type="password" 
            placeholder="确认密码"
            prefix-icon="Lock"
            size="large"
            @keyup.enter="handleRegister"
          />
        </el-form-item>
        
        <!-- 教练注册额外字段 -->
        <div v-if="form.role === 'coach'" class="coach-fields">
          <el-form-item label="教练姓名" prop="coachName">
            <el-input 
              v-model="form.coachName" 
              placeholder="请输入您的真实姓名"
              size="large"
            />
          </el-form-item>
          <el-form-item label="手机号码" prop="coachPhone">
            <el-input 
              v-model="form.coachPhone" 
              placeholder="请输入手机号码"
              size="large"
            />
          </el-form-item>
          <el-form-item label="专长领域" prop="coachSpecialty">
            <el-input 
              v-model="form.coachSpecialty" 
              placeholder="例如：投篮训练、体能训练、战术指导等"
              size="large"
            />
          </el-form-item>
          <el-form-item label="从业年限" prop="coachExperience">
            <el-input-number 
              v-model="form.coachExperience" 
              :min="0" 
              :max="50" 
              placeholder="请输入从业年限"
              size="large"
              style="width: 100%"
            />
          </el-form-item>
        </div>
        
        <el-form-item>
          <el-button type="primary" size="large" @click="handleRegister" :loading="loading" class="register-btn">
            {{ form.role === 'coach' ? '注册教练账号' : '注册球员账号' }}
          </el-button>
        </el-form-item>
      </el-form>
      
      <div class="login-link">
        <span>已有账号？</span>
        <el-link type="primary" @click="goToLogin">立即登录</el-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { register } from '@/api'

const router = useRouter()
const formRef = ref()
const loading = ref(false)

const form = reactive({
  role: 'player', // 默认选择球员
  username: '',
  email: '',
  password: '',
  confirmPassword: '',
  // 教练字段
  coachName: '',
  coachPhone: '',
  coachSpecialty: '',
  coachExperience: 0
})

// 自定义密码确认验证规则
const validateConfirmPassword = (rule, value, callback) => {
  if (value === '') {
    callback(new Error('请再次输入密码'))
  } else if (value !== form.password) {
    callback(new Error('两次输入密码不一致'))
  } else {
    callback()
  }
}

const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 20, message: '用户名长度在 3 到 20 个字符', trigger: 'blur' }
  ],
  email: [
    { type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码长度至少为6位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, validator: validateConfirmPassword, trigger: 'blur' }
  ],
  // 教练字段验证规则
  coachName: [
    { required: true, message: '请输入教练姓名', trigger: 'blur' }
  ],
  coachPhone: [
    { required: true, message: '请输入手机号码', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号码', trigger: 'blur' }
  ],
  coachSpecialty: [
    { required: true, message: '请输入专长领域', trigger: 'blur' }
  ],
  coachExperience: [
    { required: true, message: '请输入从业年限', trigger: 'blur' }
  ]
}

// 角色切换处理函数
const handleRoleChange = (value) => {
  // 重置教练字段
  if (value === 'player') {
    form.coachName = ''
    form.coachPhone = ''
    form.coachSpecialty = ''
    form.coachExperience = 0
  }
}

const handleRegister = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      loading.value = true
      try {
        // 准备注册数据
        const registerData = {
          username: form.username,
          password: form.password,
          role: form.role
        }
        
        // 如果邮箱不为空，添加到注册数据
        if (form.email.trim()) {
          registerData.email = form.email
        }
        
        // 如果是教练注册，添加教练字段
        if (form.role === 'coach') {
          if (form.coachName.trim()) {
            registerData.coach_name = form.coachName
          }
          if (form.coachPhone.trim()) {
            registerData.coach_phone = form.coachPhone
          }
          if (form.coachSpecialty.trim()) {
            registerData.coach_specialty = form.coachSpecialty
          }
          registerData.coach_experience = form.coachExperience
        }
        
        // 调用注册API
        const res = await register(registerData)
        
        const successMessage = form.role === 'coach' 
          ? '教练账号注册成功！请登录' 
          : '球员账号注册成功！请登录'
        
        ElMessage.success(successMessage)
        
        // 注册成功后跳转到登录页面
        router.push('/login')
      } catch (error) {
        console.error('注册失败:', error)
        if (error.response && error.response.data) {
          // 显示后端返回的错误信息
          const errorData = error.response.data
          if (typeof errorData === 'object') {
            // 如果是对象，提取第一个错误信息
            const firstError = Object.values(errorData)[0]
            if (Array.isArray(firstError)) {
              ElMessage.error(firstError[0])
            } else {
              ElMessage.error(firstError)
            }
          } else {
            ElMessage.error(errorData || '注册失败，请稍后重试')
          }
        } else {
          ElMessage.error('注册失败，请检查网络连接')
        }
      } finally {
        loading.value = false
      }
    }
  })
}

const goToLogin = () => {
  router.push('/login')
}
</script>

<script>
export default {
  name: 'RegisterPage'
}
</script>

<style scoped>
.register-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
}

.register-card {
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

.register-btn {
  width: 100%;
  margin-top: 10px;
}

.coach-fields {
  margin-top: 20px;
  padding: 20px;
  background-color: #f8f9fa;
  border-radius: 8px;
  border: 1px solid #e9ecef;
}

.coach-fields .el-form-item {
  margin-bottom: 20px;
}

.coach-fields .el-form-item:last-child {
  margin-bottom: 0;
}

.login-link {
  text-align: center;
  margin-top: 20px;
  color: #666;
  font-size: 14px;
}

.login-link span {
  margin-right: 5px;
}
</style>