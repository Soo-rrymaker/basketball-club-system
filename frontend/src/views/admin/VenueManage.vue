<template>
  <div class="venue-manage">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>场地管理</h2>
      <el-button type="primary" @click="handleAdd">+ 新增场地</el-button>
    </div>

    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input 
        v-model="searchKeyword" 
        placeholder="搜索场地名称" 
        clearable 
        style="width: 250px"
        @clear="fetchVenues"
        @keyup.enter="fetchVenues"
      />
      <el-button type="primary" @click="fetchVenues">搜索</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </div>

    <!-- 场地列表表格 -->
    <el-table :data="venueList" border stripe v-loading="loading">
      <el-table-column label="序号" width="80" type="index" :index="rowIndex" />
      <el-table-column prop="name" label="场地名称" width="150" />
      <el-table-column prop="type" label="类型" width="100">
        <template #default="{ row }">
          <el-tag :type="row.type === 'full' ? 'primary' : 'success'">
            {{ row.type === 'full' ? '全场' : '半场' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="price_per_hour" label="每小时价格" width="120">
        <template #default="{ row }">
          ¥{{ row.price_per_hour }}
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'available' ? 'success' : 'danger'">
            {{ row.status === 'available' ? '可用' : '维护中' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" fixed="right" width="200">
        <template #default="{ row }">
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
        <el-form-item label="场地名称" prop="name">
          <el-input v-model="formData.name" placeholder="例如：1号篮球场" />
        </el-form-item>
        <el-form-item label="场地类型" prop="type">
          <el-radio-group v-model="formData.type">
            <el-radio value="full">全场</el-radio>
            <el-radio value="half">半场</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="每小时价格" prop="price_per_hour">
          <el-input-number 
            v-model="formData.price_per_hour" 
            :min="0" 
            :step="10"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="formData.status">
            <el-radio value="available">可用</el-radio>
            <el-radio value="maintenance">维护中</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 预约记录标签页 -->
    <el-dialog v-model="bookingVisible" title="场地预约记录" width="800px">
      <el-table :data="bookingList" border stripe>
        <el-table-column prop="member_name" label="预约人" width="120" />
        <el-table-column prop="start_time" label="开始时间" width="160" />
        <el-table-column prop="end_time" label="结束时间" width="160" />
        <el-table-column prop="total_price" label="总金额" width="100">
          <template #default="{ row }">
            ¥{{ row.total_price }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getBookingStatusType(row.status)">
              {{ getBookingStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="bookingVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getVenues, createVenue, updateVenue, deleteVenue } from '@/api'

// 列表数据
const venueList = ref([])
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
const dialogTitle = ref('新增场地')
const editingId = ref(null)
const submitting = ref(false)

// 预约记录
const bookingVisible = ref(false)
const bookingList = ref([])

// 表单
const formRef = ref()
const formData = reactive({
  name: '',
  type: 'full',
  price_per_hour: 100,
  status: 'available'
})

// 表单校验规则
const formRules = {
  name: [
    { required: true, message: '请输入场地名称', trigger: 'blur' },
    { min: 1, max: 50, message: '长度1-50位', trigger: 'blur' }
  ],
  type: [
    { required: true, message: '请选择场地类型', trigger: 'change' }
  ],
  price_per_hour: [
    { required: true, message: '请输入每小时价格', trigger: 'blur' },
    { type: 'number', min: 0, message: '价格不能为负数', trigger: 'blur' }
  ]
}

// 辅助函数
const getBookingStatusText = (status) => {
  const map = { pending: '待支付', confirmed: '已预约', cancelled: '已取消', completed: '已完成' }
  return map[status] || status
}

const getBookingStatusType = (status) => {
  const map = { pending: 'warning', confirmed: 'success', cancelled: 'info', completed: '' }
  return map[status] || 'info'
}

// 获取场地列表
const fetchVenues = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      search: searchKeyword.value
    }
    const res = await getVenues(params)
    venueList.value = res.results || res || []
    total.value = res.count || (res.length || 0)
  } catch (error) {
    ElMessage.error('获取场地列表失败')
  } finally {
    loading.value = false
  }
}

// 重置搜索
const resetSearch = () => {
  searchKeyword.value = ''
  currentPage.value = 1
  fetchVenues()
}

// 分页处理
const handleSizeChange = (size) => {
  pageSize.value = size
  fetchVenues()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  fetchVenues()
}

// 新增场地
const handleAdd = () => {
  editingId.value = null
  dialogTitle.value = '新增场地'
  formData.name = ''
  formData.type = 'full'
  formData.price_per_hour = 100
  formData.status = 'available'
  dialogVisible.value = true
}

// 编辑场地
const handleEdit = (row) => {
  editingId.value = row.id
  dialogTitle.value = '编辑场地'
  formData.name = row.name
  formData.type = row.type
  formData.price_per_hour = row.price_per_hour
  formData.status = row.status
  dialogVisible.value = true
}

// 提交表单
const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    
    submitting.value = true
    try {
      if (editingId.value) {
        await updateVenue(editingId.value, formData)
        ElMessage.success('编辑成功')
      } else {
        await createVenue(formData)
        ElMessage.success('新增成功')
      }
      dialogVisible.value = false
      fetchVenues()
    } catch (error) {
      console.error('提交失败:', error)
      ElMessage.error(error.response?.data?.message || '操作失败')
    } finally {
      submitting.value = false
    }
  })
}

// 删除场地
const handleDelete = (row) => {
  ElMessageBox.confirm(`确定要删除场地 "${row.name}" 吗？`, '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    try {
      await deleteVenue(row.id)
      ElMessage.success('删除成功')
      fetchVenues()
    } catch (error) {
      ElMessage.error('删除失败，该场地可能有预约记录')
    }
  }).catch(() => {})
}

onMounted(() => {
  fetchVenues()
})
</script>

<script>
export default {
  name: 'VenueManage'
}
</script>

<style scoped>
.venue-manage {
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