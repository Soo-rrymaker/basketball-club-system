<template>
  <div class="coach-manage">
    <div class="page-header">
      <h2>教练管理</h2>
      <el-button type="primary" @click="handleAdd">+ 新增教练</el-button>
    </div>

    <div class="search-bar">
      <el-input 
        v-model="searchKeyword" 
        placeholder="搜索教练姓名" 
        clearable 
        style="width: 250px"
        @clear="fetchCoaches"
        @keyup.enter="fetchCoaches"
      />
      <el-button type="primary" @click="fetchCoaches">搜索</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </div>

    <el-table :data="coachList" border stripe v-loading="loading">
      <el-table-column label="序号" width="60" type="index" :index="rowIndex" />
      <el-table-column prop="name" label="姓名" width="100" />
      <el-table-column prop="role_name" label="角色" width="100" />
      <el-table-column prop="specialty" label="专长" width="120" />
      <el-table-column prop="phone" label="手机号" width="130" />
      <el-table-column prop="experience" label="从业年限" width="80" />
      <el-table-column prop="status_name" label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'">
            {{ row.status === 'active' ? '在职' : '离职' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" fixed="right" width="150">
        <template #default="{ row }">
          <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="pagination">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="fetchCoaches"
        @current-change="fetchCoaches"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <el-form :model="formData" :rules="formRules" ref="formRef" label-width="100px">
        <!-- 账号信息 -->
        <el-form-item label="用户名" prop="username" v-if="!editingId">
          <el-input v-model="formData.username" placeholder="用于登录的用户名" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!editingId">
          <el-input v-model="formData.password" type="password" placeholder="登录密码" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email" v-if="!editingId">
          <el-input v-model="formData.email" placeholder="邮箱地址" />
        </el-form-item>
        
        <!-- 个人信息 -->
        <el-form-item label="姓名" prop="name">
          <el-input v-model="formData.name" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="formData.phone" />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="formData.role" style="width: 100%">
            <el-option label="主教练" value="head" />
            <el-option label="助理教练" value="assistant" />
            <el-option label="体能教练" value="fitness" />
            <el-option label="青训教练" value="youth" />
          </el-select>
        </el-form-item>
        <el-form-item label="专长" prop="specialty">
          <el-input v-model="formData.specialty" placeholder="如：进攻、防守、投篮" />
        </el-form-item>
        <el-form-item label="从业年限" prop="experience">
          <el-input-number v-model="formData.experience" :min="0" :max="50" style="width: 100%" />
        </el-form-item>
        <el-form-item label="简介" prop="bio">
          <el-input v-model="formData.bio" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="formData.status">
            <el-radio value="active">在职</el-radio>
            <el-radio value="inactive">离职</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getCoaches, createCoach, updateCoach, deleteCoach } from '@/api'

const coachList = ref([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const searchKeyword = ref('')

const dialogVisible = ref(false)
const dialogTitle = ref('新增教练')
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref()

const formData = reactive({
  name: '',
  phone: '',
  role: 'assistant',
  specialty: '',
  experience: 0,
  bio: '',
  status: 'active',
  // 账号创建字段
  username: '',
  password: '',
  email: ''
})

const formRules = {
  name: [{ required: true, message: '请输入教练姓名', trigger: 'blur' }],
  phone: [{ pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' }],
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  email: [{ type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' }]
}

const rowIndex = (index) => {
  return (currentPage.value - 1) * pageSize.value + index + 1
}

const fetchCoaches = async () => {
  loading.value = true
  try {
    const params = { page: currentPage.value, page_size: pageSize.value, search: searchKeyword.value }
    const res = await getCoaches(params)
    coachList.value = res.results || res || []
    total.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取教练列表失败')
  } finally {
    loading.value = false
  }
}

const resetSearch = () => {
  searchKeyword.value = ''
  currentPage.value = 1
  fetchCoaches()
}

const handleAdd = () => {
  editingId.value = null
  dialogTitle.value = '新增教练'
  Object.assign(formData, {
    name: '', phone: '', role: 'assistant', specialty: '', experience: 0, bio: '', status: 'active',
    username: '', password: '', email: ''
  })
  dialogVisible.value = true
}

const handleEdit = (row) => {
  editingId.value = row.id
  dialogTitle.value = '编辑教练'
  Object.assign(formData, row)
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingId.value) {
        await updateCoach(editingId.value, formData)
        ElMessage.success('编辑成功')
      } else {
        await createCoach(formData)
        ElMessage.success('新增成功')
      }
      dialogVisible.value = false
      fetchCoaches()
    } catch (error) {
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const handleDelete = (row) => {
  ElMessageBox.confirm(`确定删除教练"${row.name}"吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deleteCoach(row.id)
      ElMessage.success('删除成功')
      fetchCoaches()
    })
    .catch(() => {})
}

onMounted(() => {
  fetchCoaches()
})
</script>

<script>
export default {
  name: 'CoachManage'
}
</script>

<style scoped>
.coach-manage { padding: 20px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.search-bar { display: flex; gap: 10px; margin-bottom: 20px; }
.pagination { margin-top: 20px; display: flex; justify-content: flex-end; }
</style>