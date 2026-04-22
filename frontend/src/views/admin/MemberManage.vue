<template>
  <div class="member-manage">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>会员管理</h2>
      <el-button type="primary" @click="handleAdd">+ 新增会员</el-button>
    </div>

    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input 
        v-model="searchKeyword" 
        placeholder="搜索用户名/手机号" 
        clearable 
        style="width: 250px"
        @clear="fetchMembers"
        @keyup.enter="fetchMembers"
      />
      <el-button type="primary" @click="fetchMembers">搜索</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </div>

    <!-- 会员列表表格 -->
    <el-table :data="memberList" border stripe v-loading="loading">
      <el-table-column label="序号" width="80" type="index" :index="rowIndex" />
      <el-table-column prop="username" label="用户名" width="120" />
      <el-table-column prop="phone" label="手机号" width="130" />
      <el-table-column prop="level" label="会员等级" width="100">
        <template #default="{ row }">
          <el-tag :type="getLevelType(row.level)">{{ getLevelText(row.level) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="points" label="积分" width="80" />
      <el-table-column prop="status" label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'danger'">
            {{ row.status === 'active' ? '正常' : '冻结' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="join_date" label="入会日期" width="120" />
      <el-table-column label="操作" fixed="right" width="200">
        <template #default="{ row }">
          <el-button link type="primary" @click="handleView(row)">详情</el-button>
          <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="handleSizeChange"
        @current-change="handleCurrentChange"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <el-form :model="formData" :rules="formRules" ref="formRef" label-width="100px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="formData.username" :disabled="!!editingId" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!editingId">
          <el-input v-model="formData.password" type="password" />
        </el-form-item>
       <el-form-item label="手机号" prop="phone">
        <el-input v-model="formData.phone" placeholder="请输入11位手机号" />
         <div style="font-size: 12px; color: #909399; margin-top: 4px;">
         </div>
        </el-form-item>
        <el-form-item label="会员等级" prop="level">
          <el-select v-model="formData.level" style="width: 100%">
            <el-option label="普通会员" value="normal" />
            <el-option label="银卡会员" value="silver" />
            <el-option label="金卡会员" value="gold" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="formData.status">
            <el-radio value="active">正常</el-radio>
            <el-radio value="frozen">冻结</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 详情弹窗 -->
    <el-dialog v-model="detailVisible" title="会员详情" width="600px">
      <el-descriptions :column="2" border v-if="detailData">
        <el-descriptions-item label="用户名">{{ detailData.user?.username }}</el-descriptions-item>
        <el-descriptions-item label="手机号">{{ detailData.phone }}</el-descriptions-item>
        <el-descriptions-item label="性别">{{ detailData.gender === 'M' ? '男' : detailData.gender === 'F' ? '女' : '-' }}</el-descriptions-item>
        <el-descriptions-item label="生日">{{ detailData.birthday || '-' }}</el-descriptions-item>
        <el-descriptions-item label="会员等级">{{ getLevelText(detailData.level) }}</el-descriptions-item>
        <el-descriptions-item label="积分">{{ detailData.points }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ detailData.status === 'active' ? '正常' : '冻结' }}</el-descriptions-item>
        <el-descriptions-item label="入会日期">{{ detailData.join_date }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getMembers, createMember, updateMember, deleteMember, getMember } from '@/api'

// 列表数据
const memberList = ref([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const searchKeyword = ref('')
const rowIndex = (index) => {
  return (currentPage.value - 1) * pageSize.value + index + 1
}

// 弹窗相关
const dialogVisible = ref(false)
const dialogTitle = ref('新增会员')
const detailVisible = ref(false)
const detailData = ref(null)
const editingId = ref(null)
const submitting = ref(false)

// 表单
const formRef = ref()
const formData = reactive({
  username: '',
  password: '',
  phone: '',
  level: 'normal',
  status: 'active'
})

// 校验手机号
const validatePhone = (rule, value, callback) => {
  if (!value) {
    callback(new Error('请输入手机号'))
  } else if (!/^1[3-9]\d{9}$/.test(value)) {
    callback(new Error('请输入正确的11位手机号'))
  } else {
    callback()
  }
}

// 表单校验规则
const formRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, max: 20, message: '用户名长度2-20位', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度6-20位', trigger: 'blur' }
  ],
  phone: [
    { required: true, validator: validatePhone, trigger: 'blur' }
  ],
  level: [
    { required: true, message: '请选择会员等级', trigger: 'change' }
  ]
}

// 辅助函数
const getLevelText = (level) => {
  const map = { normal: '普通会员', silver: '银卡会员', gold: '金卡会员' }
  return map[level] || level
}

const getLevelType = (level) => {
  const map = { normal: 'info', silver: 'warning', gold: 'danger' }
  return map[level] || 'info'
}

// 获取会员列表
const fetchMembers = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      search: searchKeyword.value
    }
    const res = await getMembers(params)
    memberList.value = res.results || res || []
    total.value = res.count || (res.length || 0)
  } catch (error) {
    ElMessage.error('获取会员列表失败')
  } finally {
    loading.value = false
  }
}

// 重置搜索
const resetSearch = () => {
  searchKeyword.value = ''
  currentPage.value = 1
  fetchMembers()
}

// 分页处理
const handleSizeChange = (size) => {
  pageSize.value = size
  fetchMembers()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  fetchMembers()
}

// 新增会员
const handleAdd = () => {
  editingId.value = null
  dialogTitle.value = '新增会员'
  formData.username = ''
  formData.password = ''
  formData.phone = ''
  formData.level = 'normal'
  formData.status = 'active'
  dialogVisible.value = true
}

// 编辑会员
const handleEdit = (row) => {
  editingId.value = row.id
  dialogTitle.value = '编辑会员'
  formData.username = row.username
  formData.phone = row.phone
  formData.level = row.level
  formData.status = row.status
  dialogVisible.value = true
}

// 查看详情
const handleView = async (row) => {
  try {
    const res = await getMember(row.id)
    detailData.value = res
    detailVisible.value = true
  } catch (error) {
    ElMessage.error('获取详情失败')
  }
}

// 提交表单
const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    
    submitting.value = true
    try {
      if (editingId.value) {
        // 编辑
        await updateMember(editingId.value, {
          phone: formData.phone,
          level: formData.level,
          status: formData.status
        })
        ElMessage.success('编辑成功')
        dialogVisible.value = false
        fetchMembers()
      } else {
        // 新增
        await createMember({
          username: formData.username,
          password: formData.password,
          phone: formData.phone,
          level: formData.level,
          status: formData.status
        })
        ElMessage.success('新增成功')
        dialogVisible.value = false
        fetchMembers()
      }
    } catch (error) {
      console.error('提交失败:', error)
      
      // 友好处理错误信息
      if (error.response?.data) {
        const errorData = error.response.data
        for (const [field, messages] of Object.entries(errorData)) {
          if (messages && messages.length > 0) {
            const fieldName = {
              'phone': '手机号',
              'username': '用户名',
              'password': '密码',
              'level': '会员等级',
              'user': '用户'
            }[field] || field
            ElMessage.error(`${fieldName}：${messages[0]}`)
            break
          }
        }
      } else {
        ElMessage.error('操作失败，请稍后重试')
      }
    } finally {
      submitting.value = false
    }
  })
}

// 删除会员
const handleDelete = (row) => {
  ElMessageBox.confirm(`确定要删除会员 "${row.username}" 吗？`, '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    try {
      await deleteMember(row.id)
      ElMessage.success('删除成功')
      fetchMembers()
    } catch (error) {
      ElMessage.error('删除失败')
    }
  }).catch(() => {})
}

onMounted(() => {
  fetchMembers()
})
</script>

<script>
export default {
  name: 'MemberManage'
}
</script>

<style scoped>
.member-manage {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.search-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
}
.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>