import request from '@/utils/request'


// ==================== 认证相关 ====================
export const login = (username, password) => {
  return request.post('/auth/login/', { username, password })
}

export const register = (data) => {
  return request.post('/auth/register/', data)
}

export const getUserInfo = () => {
  return request.get('/auth/user/me/')
}

// ==================== 会员管理 ====================
export const getMembers = (params) => request.get('/members/', { params })
export const getMember = (id) => request.get(`/members/${id}/`)
export const createMember = (data) => request.post('/members/', data)
export const updateMember = (id, data) => request.put(`/members/${id}/`, data)
export const deleteMember = (id) => request.delete(`/members/${id}/`)

// ==================== 课程管理 ====================
export const getCourses = (params) => request.get('/courses/', { params })
export const getCourse = (id) => request.get(`/courses/${id}/`)
export const createCourse = (data) => request.post('/courses/', data)
export const updateCourse = (id, data) => request.put(`/courses/${id}/`, data)
export const deleteCourse = (id) => request.delete(`/courses/${id}/`)

// 课程排期
export const getSchedules = (params) => request.get('/course-schedules/', { params })
export const createSchedule = (data) => request.post('/course-schedules/', data)
export const updateSchedule = (id, data) => request.put(`/course-schedules/${id}/`, data)
export const deleteSchedule = (id) => request.delete(`/course-schedules/${id}/`)

// 课程预约
export const getBookings = (params) => request.get('/course-bookings/', { params })
export const createBooking = (data) => request.post('/course-bookings/', data)
export const cancelBooking = (id) => request.post(`/course-bookings/${id}/cancel/`)

// ==================== 场地管理 ====================
export const getVenues = (params) => request.get('/venues/', { params })
export const getVenue = (id) => request.get(`/venues/${id}/`)
export const createVenue = (data) => request.post('/venues/', data)
export const updateVenue = (id, data) => request.put(`/venues/${id}/`, data)
export const deleteVenue = (id) => request.delete(`/venues/${id}/`)

export const getVenueBookings = (params) => request.get('/venue-bookings/', { params })
export const createVenueBooking = (data) => request.post('/venue-bookings/', data)
export const cancelVenueBooking = (id) => request.post(`/venue-bookings/${id}/cancel/`)

// ==================== 赛事管理 ====================
export const getEvents = (params) => request.get('/events/', { params })
export const getEvent = (id) => request.get(`/events/${id}/`)
export const createEvent = (data) => request.post('/events/', data)
export const updateEvent = (id, data) => request.put(`/events/${id}/`, data)
export const deleteEvent = (id) => request.delete(`/events/${id}/`)
export const getEventMatches = (id) => request.get(`/events/${id}/matches/`)

// 赛程
export const getMatches = (params) => request.get('/matches/', { params })
export const createMatch = (data) => request.post('/matches/', data)
export const updateMatch = (id, data) => request.put(`/matches/${id}/`, data)
export const deleteMatch = (id) => request.delete(`/matches/${id}/`)

// 赛事报名（会员端）
export const getEventRegistrations = (params) => request.get('/event-registrations/', { params })
export const createEventRegistration = (data) => request.post('/event-registrations/', data)
export const cancelRegistration = (id) => request.post(`/event-registrations/${id}/cancel/`)

// 球队管理
export const getTeams = (params) => request.get('/teams/', { params })
export const getTeam = (id) => request.get(`/teams/${id}/`)
export const createTeam = (data) => request.post('/teams/', data)
export const updateTeam = (id, data) => request.put(`/teams/${id}/`, data)
export const deleteTeam = (id) => request.delete(`/teams/${id}/`)
export const getMyTeam = () => request.get('/my-team/info/')

// ==================== 球员数据 ====================
export const getPlayers = (params) => request.get('/players/', { params })
export const getPlayer = (id) => request.get(`/players/${id}/`)
export const createPlayer = (data) => request.post('/players/', data)
export const updatePlayer = (id, data) => request.put(`/players/${id}/`, data)
export const deletePlayer = (id) => request.delete(`/players/${id}/`)

export const getPlayerStats = (params) => request.get('/player-stats/', { params })
export const createPlayerStat = (data) => request.post('/player-stats/', data)

export const getRanking = (type) => request.get('/players/ranking/', { params: { type } })

// ======================教练管理======================
export const getCoaches = (params) => request.get('/coaches/', { params })
export const getCoach = (id) => request.get(`/coaches/${id}/`)
export const createCoach = (data) => request.post('/coaches/', data)
export const updateCoach = (id, data) => request.put(`/coaches/${id}/`, data)
export const deleteCoach = (id) => request.delete(`/coaches/${id}/`)

// ==================== 统计数据 ====================
export const getStatisticsOverview = () => request.get('/statistics/overview/')
export const getRevenueStats = () => request.get('/statistics/revenue/')

// ==================== 视频分析 ====================
// 管理员端API
export const getVideoAnalyses = (params) => request.get('/video-analysis/', { params })
export const getVideoAnalysis = (id) => request.get(`/video-analysis/${id}/`)
export const createVideoAnalysis = (data) => request.post('/video-analysis/', data)
export const deleteVideoAnalysis = (id) => request.delete(`/video-analysis/${id}/`)
export const retryVideoAnalysis = (id) => request.post(`/video-analysis/${id}/retry/`)
export const getVideoAnalysisStatus = (id) => request.get(`/video-analysis/${id}/status/`)
export const getVideoAnalysisResults = (id) => request.get(`/video-analysis/${id}/results/`)
export const analyzeVideoClip = (id, data) => request.post(`/video-analysis/${id}/analyze_clip/`, data)
export const getVideoClipAnalyses = (id) => request.get(`/video-analysis/${id}/clip_analyses/`)
export const getVideoClipAnalysisDetail = (id, clipId) => request.get(`/video-analysis/${id}/clip_analyses/${clipId}/`)

// 教练端API
export const getCoachVideoAnalyses = (params) => request.get('/coach/video-analysis/', { params })
export const getCoachVideoAnalysis = (id) => request.get(`/coach/video-analysis/${id}/`)

// ==================== 分片上传API ====================
export const initChunkedUpload = (data) => request.post('/chunked-upload/init/', data)
export const uploadChunk = (data) => request.post('/chunked-upload/chunk/', data, {
  headers: {
    'Content-Type': 'multipart/form-data'
  }
})
export const completeChunkedUpload = (data) => request.post('/chunked-upload/complete/', data)
export const getUploadStatus = (uploadId) => request.get(`/chunked-upload/status/?upload_id=${uploadId}`)
export const cancelUpload = (uploadId) => request.post('/chunked-upload/cancel/', { upload_id: uploadId })
