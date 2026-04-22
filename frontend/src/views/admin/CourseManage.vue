<template>
  <div class="course-manage">
    <!-- 标签页切换 -->
    <el-tabs v-model="activeTab" @tab-click="handleTabClick">
      <el-tab-pane label="课程列表" name="course">
        <!-- 课程管理内容 -->
        <div class="page-header">
          <h2>课程管理</h2>
          <el-button type="primary" @click="handleAddCourse">+ 新增课程</el-button>
        </div>

        <!-- 搜索栏 -->
        <div class="search-bar">
          <el-input 
            v-model="courseSearch" 
            placeholder="搜索课程名称/教练" 
            clearable 
            style="width: 250px"
            @clear="fetchCourses"
            @keyup.enter="fetchCourses"
          />
          <el-button type="primary" @click="fetchCourses">搜索</el-button>
          <el-button @click="resetCourseSearch">重置</el-button>
        </div>

        <!-- 课程列表表格 -->
        <el-table :data="courseList" border stripe v-loading="courseLoading">
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="name" label="课程名称" width="150" />
          <el-table-column prop="coach" label="教练" width="100" />
          <el-table-column prop="type" label="课程类型" width="100">
            <template #default="{ row }">
              <el-tag>{{ getCourseTypeText(row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="price" label="价格" width="100">
            <template #default="{ row }">¥{{ row.price }}</template>
          </el-table-column>
          <el-table-column prop="duration" label="时长(分钟)" width="100" />
          <el-table-column prop="status" label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="row.status === 'active' ? 'success' : 'info'">
                {{ row.status === 'active' ? '上架' : '下架' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" fixed="right" width="250">
            <template #default="{ row }">
              <el-button link type="primary" @click="handleEditCourse(row)">编辑</el-button>
              <el-button link type="primary" @click="handleViewSchedules(row)">排期</el-button>
              <el-button link type="danger" @click="handleDeleteCourse(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <!-- 分页 -->
        <div class="pagination">
          <el-pagination
            v-model:current-page="coursePage"
            v-model:page-size="coursePageSize"
            :total="courseTotal"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="fetchCourses"
            @current-change="fetchCourses"
          />
        </div>
      </el-tab-pane>

      <el-tab-pane label="课程排期" name="schedule">
        <div class="page-header">
          <h2>课程排期</h2>
          <el-button type="primary" @click="handleAddSchedule">+ 新增排期</el-button>
        </div>

        <!-- 排期列表表格 -->
        <el-table :data="scheduleList" border stripe v-loading="scheduleLoading">
          <el-table-column label="序号" width="80" type="index" :index="rowIndex" />
          <el-table-column prop="course_name" label="课程名称" width="150" />
          <el-table-column prop="start_time" label="开始时间" width="160" />
          <el-table-column prop="end_time" label="结束时间" width="160" />
          <el-table-column prop="venue_name" label="场地" width="120" />
          <el-table-column prop="enrolled" label="已报名" width="80" />
          <el-table-column prop="max_students" label="最大人数" width="80" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getScheduleStatusType(row.status)">
                {{ getScheduleStatusText(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" fixed="right" width="200">
            <template #default="{ row }">
              <el-button link type="primary" @click="handleEditSchedule(row)">编辑</el-button>
              <el-button link type="primary" @click="handleViewBookings(row)">预约记录</el-button>
              <el-button link type="danger" @click="handleDeleteSchedule(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <!-- 分页 -->
        <div class="pagination">
          <el-pagination
            v-model:current-page="schedulePage"
            v-model:page-size="schedulePageSize"
            :total="scheduleTotal"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="fetchSchedules"
            @current-change="fetchSchedules"
          />
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 课程新增/编辑弹窗 -->
    <el-dialog v-model="courseDialogVisible" :title="courseDialogTitle" width="500px">
      <el-form :model="courseForm" :rules="courseRules" ref="courseFormRef" label-width="100px">
        <el-form-item label="课程名称" prop="name">
          <el-input v-model="courseForm.name" />
        </el-form-item>
        <el-form-item label="教练" prop="coach">
          <el-select v-model="courseForm.coach" style="width: 100%" placeholder="请选择教练">
            <el-option 
              v-for="coach in coachList" 
              :key="coach.id" 
              :label="`${coach.name} (${coach.role_name})`" 
              :value="coach.name" 
            />
          </el-select>
        </el-form-item>
        <el-form-item label="课程类型" prop="type">
          <el-select v-model="courseForm.type" style="width: 100%">
            <el-option label="基础课程" value="basic" />
            <el-option label="进阶课程" value="advanced" />
            <el-option label="私教课程" value="private" />
          </el-select>
        </el-form-item>
        <el-form-item label="价格" prop="price">
          <el-input-number v-model="courseForm.price" :min="0" :step="10" style="width: 100%" />
        </el-form-item>
        <el-form-item label="时长(分钟)" prop="duration">
          <el-input-number v-model="courseForm.duration" :min="30" :step="15" style="width: 100%" />
        </el-form-item>
        <el-form-item label="最大人数" prop="max_students">
          <el-input-number v-model="courseForm.max_students" :min="1" :max="50" style="width: 100%" />
        </el-form-item>
        <el-form-item label="课程描述" prop="description">
          <el-input v-model="courseForm.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="courseForm.status">
            <el-radio value="active">上架</el-radio>
            <el-radio value="inactive">下架</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="courseDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitCourse" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 排期新增/编辑弹窗 -->
    <el-dialog v-model="scheduleDialogVisible" :title="scheduleDialogTitle" width="500px">
      <el-form :model="scheduleForm" :rules="scheduleRules" ref="scheduleFormRef" label-width="100px">
        <el-form-item label="课程" prop="course">
          <el-select v-model="scheduleForm.course" style="width: 100%">
            <el-option 
              v-for="course in courseList" 
              :key="course.id" 
              :label="course.name" 
              :value="course.id" 
            />
          </el-select>
        </el-form-item>
        <el-form-item label="开始时间" prop="start_time">
          <el-date-picker 
            v-model="scheduleForm.start_time" 
            type="datetime" 
            placeholder="选择开始时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="结束时间" prop="end_time">
          <el-date-picker 
            v-model="scheduleForm.end_time" 
            type="datetime" 
            placeholder="选择结束时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="场地" prop="venue">
          <el-select v-model="scheduleForm.venue" style="width: 100%">
            <el-option 
              v-for="venue in venueList" 
              :key="venue.id" 
              :label="venue.name" 
              :value="venue.id" 
            />
          </el-select>
        </el-form-item>
        <el-form-item label="最大人数" prop="max_students">
          <el-input-number v-model="scheduleForm.max_students" :min="1" :max="50" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="scheduleDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitSchedule" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 预约记录弹窗 -->
    <el-dialog v-model="bookingDialogVisible" title="课程预约记录" width="800px">
      <el-table :data="bookingList" border stripe>
        <el-table-column prop="member_name" label="会员" width="120" />
        <el-table-column prop="booking_time" label="预约时间" width="160" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getBookingStatusType(row.status)">
              {{ getBookingStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="bookingDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { 
  getCourses, createCourse, updateCourse, deleteCourse,
  getSchedules, createSchedule, updateSchedule, deleteSchedule,
  getBookings, getVenues,getCoaches 
} from '@/api'

// ==================== 课程管理 ====================
const courseList = ref([])
const coachList = ref([])
const courseLoading = ref(false)
const courseTotal = ref(0)
const coursePage = ref(1)
const coursePageSize = ref(10)
const courseSearch = ref('')
const currentPage = ref(1)
const pageSize = ref(10)
const rowIndex = (index) => {
  return (currentPage.value - 1) * pageSize.value + index + 1
}

const courseDialogVisible = ref(false)
const courseDialogTitle = ref('新增课程')
const editingCourseId = ref(null)

const courseFormRef = ref()
const courseForm = reactive({
  name: '',
  coach: '',
  type: 'basic',
  price: 100,
  duration: 60,
  max_students: 20,
  description: '',
  status: 'active'
})

const courseRules = {
  name: [{ required: true, message: '请输入课程名称', trigger: 'blur' }],
  coach: [{ required: true, message: '请输入教练姓名', trigger: 'blur' }],
  type: [{ required: true, message: '请选择课程类型', trigger: 'change' }],
  price: [{ required: true, message: '请输入价格', trigger: 'blur' }],
  duration: [{ required: true, message: '请输入时长', trigger: 'blur' }]
}

const getCourseTypeText = (type) => {
  const map = { basic: '基础课程', advanced: '进阶课程', private: '私教课程' }
  return map[type] || type
}

const fetchCourses = async () => {
  courseLoading.value = true
  try {
    const params = { page: coursePage.value, page_size: coursePageSize.value, search: courseSearch.value }
    const res = await getCourses(params)
    courseList.value = res.results || res || []
    courseTotal.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取课程列表失败')
  } finally {
    courseLoading.value = false
  }
}

const resetCourseSearch = () => {
  courseSearch.value = ''
  coursePage.value = 1
  fetchCourses()
}

const handleAddCourse = () => {
  editingCourseId.value = null
  courseDialogTitle.value = '新增课程'
  Object.assign(courseForm, {
    name: '', coach: '', type: 'basic', price: 100, duration: 60,
    max_students: 20, description: '', status: 'active'
  })
  courseDialogVisible.value = true
}

const handleEditCourse = (row) => {
  editingCourseId.value = row.id
  courseDialogTitle.value = '编辑课程'
  Object.assign(courseForm, row)
  courseDialogVisible.value = true
}

const handleSubmitCourse = async () => {
  if (!courseFormRef.value) return
  await courseFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingCourseId.value) {
        await updateCourse(editingCourseId.value, courseForm)
        ElMessage.success('编辑成功')
      } else {
        await createCourse(courseForm)
        ElMessage.success('新增成功')
      }
      courseDialogVisible.value = false
      fetchCourses()
    } catch (error) {
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const handleDeleteCourse = (row) => {
  ElMessageBox.confirm(`确定删除课程"${row.name}"吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deleteCourse(row.id)
      ElMessage.success('删除成功')
      fetchCourses()
    })
    .catch(() => {})
}

// ==================== 排期管理 ====================
const scheduleList = ref([])
const scheduleLoading = ref(false)
const scheduleTotal = ref(0)
const schedulePage = ref(1)
const schedulePageSize = ref(10)

const scheduleDialogVisible = ref(false)
const scheduleDialogTitle = ref('新增排期')
const editingScheduleId = ref(null)

const scheduleFormRef = ref()
const scheduleForm = reactive({
  course: null,
  start_time: '',
  end_time: '',
  venue: null,
  max_students: 20
})

const scheduleRules = {
  course: [{ required: true, message: '请选择课程', trigger: 'change' }],
  start_time: [{ required: true, message: '请选择开始时间', trigger: 'change' }],
  end_time: [{ required: true, message: '请选择结束时间', trigger: 'change' }],
  venue: [{ required: true, message: '请选择场地', trigger: 'change' }]
}

const getScheduleStatusText = (status) => {
  const map = { available: '可预约', full: '已满', ended: '已结束' }
  return map[status] || status
}

const getScheduleStatusType = (status) => {
  const map = { available: 'success', full: 'danger', ended: 'info' }
  return map[status] || 'info'
}

const fetchSchedules = async () => {
  scheduleLoading.value = true
  try {
    const params = { page: schedulePage.value, page_size: schedulePageSize.value }
    const res = await getSchedules(params)
    scheduleList.value = res.results || res || []
    scheduleTotal.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取排期失败')
  } finally {
    scheduleLoading.value = false
  }
}

const handleAddSchedule = () => {
  editingScheduleId.value = null
  scheduleDialogTitle.value = '新增排期'
  Object.assign(scheduleForm, { course: null, start_time: '', end_time: '', venue: null, max_students: 20 })
  scheduleDialogVisible.value = true
}

const handleEditSchedule = (row) => {
  editingScheduleId.value = row.id
  scheduleDialogTitle.value = '编辑排期'
  Object.assign(scheduleForm, row)
  scheduleDialogVisible.value = true
}

const handleSubmitSchedule = async () => {
  if (!scheduleFormRef.value) return
  await scheduleFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingScheduleId.value) {
        await updateSchedule(editingScheduleId.value, scheduleForm)
        ElMessage.success('编辑成功')
      } else {
        await createSchedule(scheduleForm)
        ElMessage.success('新增成功')
      }
      scheduleDialogVisible.value = false
      fetchSchedules()
    } catch (error) {
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const handleDeleteSchedule = (row) => {
  ElMessageBox.confirm(`确定删除该排期吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deleteSchedule(row.id)
      ElMessage.success('删除成功')
      fetchSchedules()
    })
    .catch(() => {})
}

// ==================== 预约记录 ====================
const bookingDialogVisible = ref(false)
const bookingList = ref([])

const getBookingStatusText = (status) => {
  const map = { pending: '待支付', confirmed: '已预约', cancelled: '已取消', completed: '已完成' }
  return map[status] || status
}

const getBookingStatusType = (status) => {
  const map = { pending: 'warning', confirmed: 'success', cancelled: 'info', completed: '' }
  return map[status] || 'info'
}

const handleViewBookings = async (row) => {
  try {
    const res = await getBookings({ schedule: row.id })
    bookingList.value = res.results || res || []
    bookingDialogVisible.value = true
  } catch (error) {
    ElMessage.error('获取预约记录失败')
  }
}

const handleViewSchedules = () => {
  activeTab.value = 'schedule'
  fetchSchedules()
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

// ==================== 通用 ====================
const activeTab = ref('course')
const submitting = ref(false)
const venueList = ref([])

const fetchVenues = async () => {
  try {
    const res = await getVenues({ page_size: 100 })
    venueList.value = res.results || res || []
  } catch (error) {
    console.error('获取场地失败', error)
  }
}

const handleTabClick = () => {
  if (activeTab.value === 'course') {
    fetchCourses()
  } else if (activeTab.value === 'schedule') {
    fetchSchedules()
  }
}

onMounted(() => {
  fetchCourses()
  fetchSchedules()
  fetchVenues()
  fetchCoaches()
})
</script>

<script>
export default {
  name: 'CourseManage'
}
</script>

<style scoped>
.course-manage {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  margin-top: 10px;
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