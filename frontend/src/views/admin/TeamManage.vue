<template>
  <div class="team-manage">
    <div class="page-header">
      <h2>球队管理</h2>
      <el-button type="primary" @click="handleAdd">+ 新增球队</el-button>
    </div>

    <div class="search-bar">
      <el-input 
        v-model="searchKeyword" 
        placeholder="搜索球队名称" 
        clearable 
        style="width: 250px"
        @clear="fetchTeams"
        @keyup.enter="fetchTeams"
      />
      <el-button type="primary" @click="fetchTeams">搜索</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </div>

    <el-table :data="teamList" border stripe v-loading="loading">
      <el-table-column label="序号" width="60" type="index" :index="rowIndex" />
      <el-table-column prop="name" label="球队名称" width="150" />
      <el-table-column prop="coach" label="主教练" width="120" />
      <el-table-column prop="assistant_coach" label="助理教练" width="120" />
      <el-table-column prop="player_count" label="球员人数" width="100" />
      <el-table-column prop="establish_date" label="成立日期" width="120" />
      <el-table-column label="操作" fixed="right" width="250">
        <template #default="{ row }">
          <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleViewPlayers(row)">球员管理</el-button>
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
        @size-change="fetchTeams"
        @current-change="fetchTeams"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <el-form :model="formData" :rules="formRules" ref="formRef" label-width="100px">
        <el-form-item label="球队名称" prop="name">
          <el-input v-model="formData.name" />
        </el-form-item>
        <el-form-item label="主教练" prop="coach">
          <el-select v-model="formData.coach" clearable filterable style="width: 100%" placeholder="选择主教练">
            <el-option 
              v-for="coach in headCoaches" 
              :key="coach.id" 
              :label="`${coach.name} (${coach.role_name})`" 
              :value="coach.name" 
            />
          </el-select>
        </el-form-item>

        <el-form-item label="助理教练" prop="assistant_coach">
          <el-select v-model="formData.assistant_coach" clearable filterable style="width: 100%" placeholder="选择助理教练">
            <el-option 
              v-for="coach in assistantCoaches" 
              :key="coach.id" 
              :label="`${coach.name} (${coach.role_name})`" 
              :value="coach.name" 
            />
          </el-select>
        </el-form-item>
        
        <el-form-item label="成立日期" prop="establish_date">
          <el-date-picker v-model="formData.establish_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="球队描述" prop="description">
          <el-input v-model="formData.description" type="textarea" :rows="3" />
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
import { ref, reactive, onMounted,computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getTeams, createTeam, updateTeam, deleteTeam, getCoaches } from '@/api'

const router = useRouter()

const teamList = ref([])
const coachList = ref([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const searchKeyword = ref('')

const dialogVisible = ref(false)
const dialogTitle = ref('新增球队')
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref()

const formData = reactive({
  name: '',
  coach: '',
  assistant_coach: '',
  establish_date: '',
  description: ''
})

const formRules = {
  name: [{ required: true, message: '请输入球队名称', trigger: 'blur' }]
}

const rowIndex = (index) => {
  return (currentPage.value - 1) * pageSize.value + index + 1
}

// 获取教练列表
const fetchCoaches = async () => {
  try {
    const res = await getCoaches({ page_size: 100 })
    coachList.value = res.results || res || []
  } catch (error) {
    console.error('获取教练列表失败', error)
  }
}

// 主教练列表（角色为 head 的教练）
const headCoaches = computed(() => {
  return coachList.value?.filter(c => c.role === 'head') || []
})

// 助理教练列表（角色为 assistant 的教练）
const assistantCoaches = computed(() => {
  return coachList.value?.filter(c => c.role === 'assistant') || []
})

const fetchTeams = async () => {
  loading.value = true
  try {
    const params = { page: currentPage.value, page_size: pageSize.value, search: searchKeyword.value }
    const res = await getTeams(params)
    teamList.value = res.results || res || []
    total.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取球队列表失败')
  } finally {
    loading.value = false
  }
}

const resetSearch = () => {
  searchKeyword.value = ''
  currentPage.value = 1
  fetchTeams()
}

const handleAdd = () => {
  editingId.value = null
  dialogTitle.value = '新增球队'
  Object.assign(formData, { name: '', coach: '', assistant_coach: '', establish_date: '', description: '' })
  dialogVisible.value = true
}

const handleEdit = (row) => {
  editingId.value = row.id
  dialogTitle.value = '编辑球队'
  Object.assign(formData, {
    name: row.name,
    coach: row.coach || '',
    assistant_coach: row.assistant_coach || '',
    establish_date: row.establish_date,
    description: row.description || ''
  })
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingId.value) {
        await updateTeam(editingId.value, formData)
        ElMessage.success('编辑成功')
      } else {
        await createTeam(formData)
        ElMessage.success('新增成功')
      }
      dialogVisible.value = false
      fetchTeams()
    } catch (error) {
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const handleDelete = (row) => {
  ElMessageBox.confirm(`确定删除球队"${row.name}"吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deleteTeam(row.id)
      ElMessage.success('删除成功')
      fetchTeams()
    })
    .catch(() => {})
}

const handleViewPlayers = (row) => {
  router.push(`/admin/players?team=${row.id}`)
}

onMounted(() => {
  fetchCoaches()
  fetchTeams()
})
</script>

<script>
export default {
  name: 'TeamManage'
}
</script>

<style scoped>
.team-manage { padding: 20px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.search-bar { display: flex; gap: 10px; margin-bottom: 20px; }
.pagination { margin-top: 20px; display: flex; justify-content: flex-end; }
</style>