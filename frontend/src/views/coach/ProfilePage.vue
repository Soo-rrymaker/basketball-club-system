<template>
  <div class="profile-page">
    <div class="page-header">
      <h2>个人中心</h2>
      <p>管理个人信息和账户设置</p>
    </div>

    <div class="profile-container">
      <el-row :gutter="20">
        <el-col :span="8">
          <el-card class="profile-card">
            <div class="profile-header">
              <div class="avatar-container">
                <el-avatar :size="120" :src="userInfo.avatar" class="profile-avatar">
                  {{ userInfo.name ? userInfo.name.charAt(0) : '教' }}
                </el-avatar>
                <el-upload
                  class="avatar-uploader"
                  action="#"
                  :show-file-list="false"
                  :before-upload="beforeAvatarUpload"
                  :http-request="handleAvatarUpload"
                >
                  <el-button type="text" class="upload-btn">更换头像</el-button>
                </el-upload>
              </div>
              <div class="profile-info">
                <h3>{{ userInfo.name || '教练' }}</h3>
                <p class="role-tag">教练</p>
                <p class="join-date">加入时间：{{ userInfo.join_date || '2024-01-01' }}</p>
              </div>
            </div>
            
            <div class="profile-stats">
              <div class="stat-item">
                <div class="stat-value">{{ userInfo.course_count || 0 }}</div>
                <div class="stat-label">负责课程</div>
              </div>
              <div class="stat-item">
                <div class="stat-value">{{ userInfo.team_count || 0 }}</div>
                <div class="stat-label">负责球队</div>
              </div>
              <div class="stat-item">
                <div class="stat-value">{{ userInfo.player_count || 0 }}</div>
                <div class="stat-label">指导球员</div>
              </div>
            </div>
          </el-card>
        </el-col>
        
        <el-col :span="16">
          <el-card class="info-card">
            <el-tabs v-model="activeTab">
              <el-tab-pane label="基本信息" name="basic">
                <el-form :model="basicForm" :rules="basicRules" ref="basicFormRef" label-width="100px">
                  <el-form-item label="姓名" prop="name">
                    <el-input v-model="basicForm.name" placeholder="请输入姓名" />
                  </el-form-item>
                  
                  <el-form-item label="手机号" prop="phone">
                    <el-input v-model="basicForm.phone" placeholder="请输入手机号" />
                  </el-form-item>
                  
                  <el-form-item label="邮箱" prop="email">
                    <el-input v-model="basicForm.email" placeholder="请输入邮箱" />
                  </el-form-item>
                  
                  <el-form-item label="性别" prop="gender">
                    <el-radio-group v-model="basicForm.gender">
                      <el-radio label="male">男</el-radio>
                      <el-radio label="female">女</el-radio>
                    </el-radio-group>
                  </el-form-item>
                  
                  <el-form-item label="出生日期" prop="birthday">
                    <el-date-picker
                      v-model="basicForm.birthday"
                      type="date"
                      placeholder="选择出生日期"
                      value-format="YYYY-MM-DD"
                    />
                  </el-form-item>
                  
                  <el-form-item label="简介" prop="bio">
                    <el-input
                      v-model="basicForm.bio"
                      type="textarea"
                      :rows="4"
                      placeholder="请输入个人简介"
                      maxlength="200"
                      show-word-limit
                    />
                  </el-form-item>
                  
                  <el-form-item>
                    <el-button type="primary" @click="saveBasicInfo" :loading="saving">保存修改</el-button>
                    <el-button @click="resetBasicInfo">重置</el-button>
                  </el-form-item>
                </el-form>
              </el-tab-pane>
              
              <el-tab-pane label="账户安全" name="security">
                <div class="security-section">
                  <h4>修改密码</h4>
                  <el-form :model="passwordForm" :rules="passwordRules" ref="passwordFormRef" label-width="100px">
                    <el-form-item label="当前密码" prop="currentPassword">
                      <el-input
                        v-model="passwordForm.currentPassword"
                        type="password"
                        placeholder="请输入当前密码"
                        show-password
                      />
                    </el-form-item>
                    
                    <el-form-item label="新密码" prop="newPassword">
                      <el-input
                        v-model="passwordForm.newPassword"
                        type="password"
                        placeholder="请输入新密码"
                        show-password
                      />
                    </el-form-item>
                    
                    <el-form-item label="确认密码" prop="confirmPassword">
                      <el-input
                        v-model="passwordForm.confirmPassword"
                        type="password"
                        placeholder="请再次输入新密码"
                        show-password
                      />
                    </el-form-item>
                    
                    <el-form-item>
                      <el-button type="primary" @click="changePassword" :loading="changingPassword">修改密码</el-button>
                    </el-form-item>
                  </el-form>
                </div>
                
                <div class="security-section">
                  <h4>登录设备</h4>
                  <el-table :data="loginDevices" style="width: 100%">
                    <el-table-column prop="device" label="设备" width="180">
                      <template #default="{ row }">
                        <div class="device-info">
                          <el-icon><Monitor /></el-icon>
                          <span>{{ row.device }}</span>
                        </div>
                      </template>
                    </el-table-column>
                    <el-table-column prop="location" label="地点" width="120" />
                    <el-table-column prop="last_login" label="最后登录时间" width="180" />
                    <el-table-column label="操作" width="100">
                      <template #default="{ row }">
                        <el-button
                          v-if="!row.current"
                          type="text"
                          size="small"
                          @click="logoutDevice(row)"
                        >
                          退出登录
                        </el-button>
                        <span v-else class="current-device">当前设备</span>
                      </template>
                    </el-table-column>
                  </el-table>
                </div>
              </el-tab-pane>
              
              <el-tab-pane label="通知设置" name="notification">
                <div class="notification-section">
                  <h4>通知偏好</h4>
                  <el-form label-width="200px">
                    <el-form-item label="课程提醒">
                      <el-switch v-model="notificationSettings.courseReminder" />
                      <span class="setting-desc">课程开始前提醒</span>
                    </el-form-item>
                    
                    <el-form-item label="比赛提醒">
                      <el-switch v-model="notificationSettings.matchReminder" />
                      <span class="setting-desc">比赛开始前提醒</span>
                    </el-form-item>
                    
                    <el-form-item label="球员数据更新">
                      <el-switch v-model="notificationSettings.playerStatsUpdate" />
                      <span class="setting-desc">球员数据更新时通知</span>
                    </el-form-item>
                    
                    <el-form-item label="系统公告">
                      <el-switch v-model="notificationSettings.systemAnnouncement" />
                      <span class="setting-desc">接收系统公告</span>
                    </el-form-item>
                    
                    <el-form-item label="营销信息">
                      <el-switch v-model="notificationSettings.marketingInfo" />
                      <span class="setting-desc">接收营销信息</span>
                    </el-form-item>
                    
                    <el-form-item>
                      <el-button type="primary" @click="saveNotificationSettings">保存设置</el-button>
                    </el-form-item>
                  </el-form>
                </div>
              </el-tab-pane>
            </el-tabs>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Monitor } from '@element-plus/icons-vue'

const activeTab = ref('basic')
const saving = ref(false)
const changingPassword = ref(false)

const userInfo = ref({
  name: '教练姓名',
  avatar: '',
  join_date: '2024-01-01',
  course_count: 5,
  team_count: 2,
  player_count: 24
})

const basicForm = reactive({
  name: '教练姓名',
  phone: '13800138000',
  email: 'coach@example.com',
  gender: 'male',
  birthday: '1985-06-15',
  bio: '资深篮球教练，拥有10年教学经验，擅长青少年篮球培训。'
})

const basicRules = {
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }
  ],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '邮箱格式不正确', trigger: 'blur' }
  ]
}

const passwordForm = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: ''
})

const passwordRules = {
  currentPassword: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '密码长度不能少于6位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        if (value !== passwordForm.newPassword) {
          callback(new Error('两次输入密码不一致'))
        } else {
          callback()
        }
      },
      trigger: 'blur'
    }
  ]
}

const loginDevices = ref([
  { device: 'Windows Chrome', location: '北京', last_login: '2024-03-15 14:30:22', current: true },
  { device: 'iPhone Safari', location: '上海', last_login: '2024-03-14 09:15:33', current: false },
  { device: 'Mac Safari', location: '深圳', last_login: '2024-03-10 20:45:12', current: false }
])

const notificationSettings = reactive({
  courseReminder: true,
  matchReminder: true,
  playerStatsUpdate: true,
  systemAnnouncement: true,
  marketingInfo: false
})

const beforeAvatarUpload = (file) => {
  const isJPG = file.type === 'image/jpeg' || file.type === 'image/png'
  const isLt2M = file.size / 1024 / 1024 < 2

  if (!isJPG) {
    ElMessage.error('上传头像图片只能是 JPG/PNG 格式!')
  }
  if (!isLt2M) {
    ElMessage.error('上传头像图片大小不能超过 2MB!')
  }
  return isJPG && isLt2M
}

const handleAvatarUpload = () => {
  // 模拟上传成功
  setTimeout(() => {
    ElMessage.success('头像上传成功')
    userInfo.value.avatar = 'https://cube.elemecdn.com/3/7c/3ea6beec64369c2642b92c6726f1epng.png'
  }, 1000)
}

const saveBasicInfo = () => {
  saving.value = true
  setTimeout(() => {
    userInfo.value.name = basicForm.name
    ElMessage.success('基本信息保存成功')
    saving.value = false
  }, 1000)
}

const resetBasicInfo = () => {
  Object.assign(basicForm, {
    name: '教练姓名',
    phone: '13800138000',
    email: 'coach@example.com',
    gender: 'male',
    birthday: '1985-06-15',
    bio: '资深篮球教练，拥有10年教学经验，擅长青少年篮球培训。'
  })
  ElMessage.info('已重置表单')
}

const changePassword = () => {
  changingPassword.value = true
  setTimeout(() => {
    ElMessage.success('密码修改成功')
    passwordForm.currentPassword = ''
    passwordForm.newPassword = ''
    passwordForm.confirmPassword = ''
    changingPassword.value = false
  }, 1000)
}

const logoutDevice = (device) => {
  ElMessageBox.confirm(
    `确定要退出设备 "${device.device}" 的登录吗？`,
    '退出登录',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(() => {
    loginDevices.value = loginDevices.value.filter(d => d !== device)
    ElMessage.success('设备已退出登录')
  })
}

const saveNotificationSettings = () => {
  ElMessage.success('通知设置已保存')
}

onMounted(() => {
  // 加载用户信息
  loadUserInfo()
})

const loadUserInfo = () => {
  // 模拟加载用户信息
  setTimeout(() => {
    // 这里可以调用API获取用户信息
  }, 500)
}
</script>

<style scoped>
.profile-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  color: #303133;
}

.page-header p {
  margin: 0;
  color: #666;
}

.profile-container {
  margin-top: 20px;
}

.profile-card {
  text-align: center;
}

.profile-header {
  margin-bottom: 24px;
}

.avatar-container {
  position: relative;
  margin-bottom: 16px;
}

.profile-avatar {
  margin: 0 auto 12px;
  background-color: #409EFF;
  font-size: 48px;
  font-weight: bold;
}

.avatar-uploader {
  position: absolute;
  bottom: 0;
  left: 50%;
  transform: translateX(-50%);
}

.upload-btn {
  color: #409EFF;
  font-size: 14px;
}

.profile-info h3 {
  margin: 0 0 8px 0;
  color: #303133;
  font-size: 20px;
}

.role-tag {
  display: inline-block;
  padding: 4px 12px;
  background-color: #e6f7ff;
  color: #1890ff;
  border-radius: 12px;
  font-size: 12px;
  margin-bottom: 8px;
}

.join-date {
  color: #909399;
  font-size: 14px;
  margin: 0;
}

.profile-stats {
  display: flex;
  justify-content: space-around;
  margin-top: 24px;
  padding-top: 24px;
  border-top: 1px solid #f0f0f0;
}

.stat-item {
  text-align: center;
}

.stat-value {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 4px;
}

.stat-label {
  font-size: 12px;
  color: #909399;
}

.info-card {
  height: 100%;
}

.security-section {
  margin-bottom: 32px;
}

.security-section h4 {
  margin: 0 0 16px 0;
  color: #303133;
  font-size: 16px;
}

.device-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.current-device {
  color: #67C23A;
  font-size: 12px;
}

.notification-section h4 {
  margin: 0 0 16px 0;
  color: #303133;
  font-size: 16px;
}

.setting-desc {
  margin-left: 12px;
  color: #909399;
  font-size: 12px;
}
</style>