const app = getApp()

Page({
  data: {
    selectedMode: null,
    isTracking: false,
    isPaused: false,
    hasTrajectory: false,
    currentLocation: { lat: 39.9042, lng: 116.4074 },
    trackingData: {
      distance: 0,
      duration: 0,
      carbonSaved: 0,
      serverValidated: false
    },
    markers: [],
    polyline: [{
      points: [],
      color: '#4CAF50',
      width: 8,
      arrowLine: true
    }],
    trajectoryPoints: [],
    startTime: null,
    pauseTime: null,
    pauseDuration: 0,
    serverTimeOffset: 0,
    currentGroup: null,
    isGroupPickerOpen: false,
    myGroups: [],
    groupContribution: 0,
    recentActivities: [],
    activitiesPage: 1,
    activitiesHasMore: true,
    activitiesLoading: false,
    locationError: null,
    consecutiveLocationFailures: 0,
    maxConsecutiveFailures: 5,
    achievements: {
      unlocked: [],
      pending: []
    },
    syncRetryCount: 0,
    maxSyncRetries: 3
  },

  onLoad() {
    this.calibrateServerTime()
    this.loadMyGroups()
    this.loadRecentActivities(true)
    this.loadCachedAchievements()
  },

  onShow() {
    this.loadMyGroups()
  },

  onUnload() {
    if (this.data.isTracking) {
      this.stopLocationUpdates()
      this.syncPendingTrajectory()
    }
    if (this.durationTimer) {
      clearInterval(this.durationTimer)
    }
  },

  calibrateServerTime() {
    const token = wx.getStorageSync('token')
    if (!token) return

    const startTime = Date.now()
    app.request({
      url: '/health',
      method: 'GET',
      success: (res) => {
        const endTime = Date.now()
        const roundTripTime = endTime - startTime
        const estimatedServerTime = endTime - roundTripTime / 2
        this.setData({
          serverTimeOffset: estimatedServerTime - endTime
        })
        console.log('Server time calibrated, offset:', this.data.serverTimeOffset)
      },
      fail: () => {
        console.log('Server time calibration failed, using local time')
      }
    })
  },

  getServerTime() {
    return Date.now() + this.data.serverTimeOffset
  },

  selectMode(e) {
    const mode = e.currentTarget.dataset.mode
    this.setData({ selectedMode: mode })
  },

  toggleGroupPicker() {
    this.setData({
      isGroupPickerOpen: !this.data.isGroupPickerOpen
    })
  },

  selectGroup(e) {
    const group = e.currentTarget.dataset.group
    this.setData({
      currentGroup: group,
      isGroupPickerOpen: false
    })
  },

  loadMyGroups() {
    const token = wx.getStorageSync('token')
    if (!token) return

    app.request({
      url: '/group/list?my=true&per_page=50',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            myGroups: res.data.groups || []
          })
        }
      },
      fail: () => {
        console.log('Load groups failed, using cached data')
      }
    })
  },

  loadRecentActivities(reset = false) {
    const token = wx.getStorageSync('token')
    if (!token) return

    if (this.data.activitiesLoading) return

    const page = reset ? 1 : this.data.activitiesPage

    if (!reset && !this.data.activitiesHasMore) return

    this.setData({ activitiesLoading: true })

    app.request({
      url: `/activity/history?page=${page}&per_page=10`,
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          const newRecords = res.data.records || []
          const allRecords = reset 
            ? newRecords 
            : [...this.data.recentActivities, ...newRecords]
          
          this.setData({
            recentActivities: allRecords,
            activitiesPage: page + 1,
            activitiesHasMore: res.data.current_page < res.data.pages,
            activitiesLoading: false
          })
        }
      },
      fail: () => {
        this.setData({ activitiesLoading: false })
        console.log('Load activities failed')
      }
    })
  },

  onReachBottom() {
    if (!this.data.isTracking) {
      this.loadRecentActivities(false)
    }
  },

  onPullDownRefresh() {
    this.calibrateServerTime()
    this.loadMyGroups()
    this.loadRecentActivities(true)
    wx.stopPullDownRefresh()
  },

  startTracking() {
    if (!this.data.selectedMode) {
      app.showToast('请先选择出行方式')
      return
    }

    wx.getSetting({
      success: (res) => {
        if (res.authSetting['scope.userLocation']) {
          this.beginTracking()
        } else {
          this.requestLocationPermission()
        }
      },
      fail: () => {
        this.handleLocationError('PERMISSION_DENIED', '无法获取位置权限状态')
      }
    })
  },

  requestLocationPermission() {
    wx.authorize({
      scope: 'scope.userLocation',
      success: () => {
        this.beginTracking()
      },
      fail: () => {
        this.showPermissionDialog()
      }
    })
  },

  showPermissionDialog() {
    wx.showModal({
      title: '需要位置权限',
      content: '请授权位置权限以记录您的出行轨迹，位置数据仅用于计算碳减排量',
      confirmText: '去设置',
      success: (res) => {
        if (res.confirm) {
          wx.openSetting({
            success: (settingRes) => {
              if (settingRes.authSetting['scope.userLocation']) {
                this.beginTracking()
              } else {
                this.handleLocationError('PERMISSION_DENIED', '位置权限未授权')
              }
            }
          })
        }
      }
    })
  },

  handleLocationError(errorType, message) {
    console.log('Location error:', errorType, message)
    
    this.setData({
      locationError: {
        type: errorType,
        message: message
      }
    })

    switch (errorType) {
      case 'PERMISSION_DENIED':
        wx.showModal({
          title: '位置权限被拒绝',
          content: '无法记录轨迹。请在设置中开启位置权限后重试。',
          showCancel: false
        })
        break
      case 'SIGNAL_LOST':
        app.showToast('GPS信号弱，请移至开阔地带')
        break
      case 'NETWORK_ERROR':
        app.showToast('网络连接不稳定')
        break
      default:
        app.showToast(message || '定位失败')
    }
  },

  beginTracking() {
    const serverTime = this.getServerTime()

    this.setData({
      isTracking: true,
      isPaused: false,
      startTime: serverTime,
      pauseDuration: 0,
      trajectoryPoints: [],
      trackingData: {
        distance: 0,
        duration: 0,
        carbonSaved: 0,
        serverValidated: false
      },
      markers: [],
      polyline: [{
        points: [],
        color: '#4CAF50',
        width: 8,
        arrowLine: true
      }],
      consecutiveLocationFailures: 0,
      locationError: null
    })

    this.durationTimer = setInterval(() => {
      if (!this.data.isPaused) {
        this.updateDuration()
      }
    }, 1000)

    this.startLocationUpdatesWithRetry()

    wx.showToast({
      title: '开始追踪',
      icon: 'success'
    })
  },

  startLocationUpdatesWithRetry() {
    wx.startLocationUpdate({
      success: () => {
        console.log('Location update started')
        this.setData({ consecutiveLocationFailures: 0 })
      },
      fail: (err) => {
        console.log('Start location update failed:', err)
        this.handleLocationError('NETWORK_ERROR', '无法启动位置更新')
      }
    })

    wx.onLocationChange((location) => {
      if (!this.data.isPaused) {
        this.handleLocationUpdate(location)
      }
    })

    wx.onLocationChangeError((err) => {
      console.log('Location change error:', err)
      const failures = this.data.consecutiveLocationFailures + 1
      this.setData({ consecutiveLocationFailures: failures })

      if (failures >= this.data.maxConsecutiveFailures) {
        this.handleLocationError('SIGNAL_LOST', '连续定位失败')
      }
    })
  },

  handleLocationUpdate(location) {
    if (location.accuracy > 100) {
      console.log('Low accuracy location, accuracy:', location.accuracy)
      return
    }

    const newPoint = {
      latitude: location.latitude,
      longitude: location.longitude,
      timestamp: this.getServerTime(),
      accuracy: location.accuracy,
      speed: location.speed || 0
    }

    const points = this.data.trajectoryPoints

    if (points.length > 0) {
      const lastPoint = points[points.length - 1]
      const distance = this.haversineDistance(
        lastPoint.latitude, lastPoint.longitude,
        newPoint.latitude, newPoint.longitude
      )

      if (distance < 0.002) {
        return
      }
    }

    const updatedPoints = [...points, newPoint]

    const newMarkers = this.updateMarkers(updatedPoints)

    const polyline = this.data.polyline
    polyline[0].points = updatedPoints.map(p => ({
      latitude: p.latitude,
      longitude: p.longitude
    }))

    this.setData({
      trajectoryPoints: updatedPoints,
      currentLocation: {
        lat: location.latitude,
        lng: location.longitude
      },
      markers: newMarkers,
      polyline,
      hasTrajectory: updatedPoints.length > 1,
      consecutiveLocationFailures: 0,
      locationError: null
    })
  },

  updateMarkers(points) {
    const markers = []
    const keyPoints = []

    if (points.length > 0) {
      keyPoints.push({
        index: 0,
        type: 'start',
        point: points[0]
      })
    }

    if (points.length > 1) {
      keyPoints.push({
        index: points.length - 1,
        type: 'end',
        point: points[points.length - 1]
      })
    }

    const step = Math.floor(points.length / 5)
    if (step > 1 && points.length > 10) {
      for (let i = step; i < points.length - 1; i += step) {
        if (i !== 0 && i !== points.length - 1) {
          keyPoints.push({
            index: i,
            type: 'waypoint',
            point: points[i]
          })
        }
      }
    }

    keyPoints.forEach((kp, idx) => {
      let iconPath = ''
      if (kp.type === 'start') {
        iconPath = '/assets/icons/start.png'
      } else if (kp.type === 'end') {
        iconPath = '/assets/icons/end.png'
      } else {
        iconPath = '/assets/icons/waypoint.png'
      }

      markers.push({
        id: idx,
        latitude: kp.point.latitude,
        longitude: kp.point.longitude,
        iconPath: iconPath,
        width: kp.type === 'waypoint' ? 24 : 40,
        height: kp.type === 'waypoint' ? 24 : 40,
        anchor: { x: 0.5, y: 0.5 },
        callout: {
          content: kp.type === 'start' ? '起点' : kp.type === 'end' ? '终点' : '',
          color: '#2E7D32',
          fontSize: 12,
          borderRadius: 4,
          bgColor: '#FFFFFF',
          padding: 4,
          display: 'BYCLICK'
        }
      })
    })

    return markers
  },

  haversineDistance(lat1, lon1, lat2, lon2) {
    const R = 6371
    const dLat = this.toRad(lat2 - lat1)
    const dLon = this.toRad(lon2 - lon1)
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(this.toRad(lat1)) * Math.cos(this.toRad(lat2)) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2)
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))
    return R * c
  },

  toRad(deg) {
    return deg * (Math.PI / 180)
  },

  updateDuration() {
    const now = this.getServerTime()
    const elapsed = now - this.data.startTime - this.data.pauseDuration
    const minutes = Math.floor(elapsed / 60000)

    this.setData({
      trackingData: {
        ...this.data.trackingData,
        duration: minutes
      }
    })
  },

  pauseTracking() {
    this.setData({
      isPaused: true,
      pauseTime: this.getServerTime()
    })
    wx.showToast({
      title: '已暂停',
      icon: 'none'
    })
  },

  resumeTracking() {
    if (this.data.pauseTime) {
      const now = this.getServerTime()
      const pauseDuration = this.data.pauseDuration + (now - this.data.pauseTime)
      this.setData({
        isPaused: false,
        pauseDuration,
        pauseTime: null
      })
    }
    wx.showToast({
      title: '继续追踪',
      icon: 'none'
    })
  },

  stopTracking() {
    if (this.durationTimer) {
      clearInterval(this.durationTimer)
    }

    this.stopLocationUpdates()

    if (this.data.trajectoryPoints.length >= 2) {
      const totalDistance = this.calculateTotalDistance()
      const duration = this.data.trackingData.duration

      wx.showModal({
        title: '确认结束',
        content: `本次出行 ${totalDistance.toFixed(2)} 公里，用时 ${duration} 分钟\n是否保存记录？`,
        success: (res) => {
          if (res.confirm) {
            this.saveActivity()
          } else {
            this.resetTracking()
          }
        }
      })
    } else {
      this.resetTracking()
      app.showToast('未记录有效轨迹')
    }
  },

  calculateTotalDistance() {
    const points = this.data.trajectoryPoints
    let total = 0

    for (let i = 1; i < points.length; i++) {
      total += this.haversineDistance(
        points[i - 1].latitude, points[i - 1].longitude,
        points[i].latitude, points[i].longitude
      )
    }

    return total
  },

  stopLocationUpdates() {
    try {
      wx.stopLocationUpdate()
      wx.offLocationChange()
      wx.offLocationChangeError()
    } catch (e) {
      console.log('Stop location update error:', e)
    }
  },

  resetTracking() {
    this.setData({
      isTracking: false,
      isPaused: false,
      hasTrajectory: false,
      trackingData: {
        distance: 0,
        duration: 0,
        carbonSaved: 0,
        serverValidated: false
      },
      trajectoryPoints: [],
      markers: [],
      polyline: [{
        points: [],
        color: '#4CAF50',
        width: 8,
        arrowLine: true
      }],
      locationError: null,
      consecutiveLocationFailures: 0
    })
  },

  saveActivity() {
    app.showLoading('保存中...')

    const totalDistance = this.calculateTotalDistance()
    const duration = this.data.trackingData.duration
    const endTime = this.getServerTime()

    const data = {
      activity_type: this.data.selectedMode,
      value: totalDistance,
      duration_minutes: duration,
      trajectory: this.data.trajectoryPoints.map(p => [p.latitude, p.longitude]),
      start_time: this.data.startTime,
      end_time: endTime,
      pause_duration: this.data.pauseDuration
    }

    if (this.data.currentGroup) {
      data.group_id = this.data.currentGroup.id
    }

    if (this.data.trajectoryPoints.length > 0) {
      const lastPoint = this.data.trajectoryPoints[this.data.trajectoryPoints.length - 1]
      data.location_lat = lastPoint.latitude
      data.location_lng = lastPoint.longitude
    }

    this.sendActivityRequest(data, 0)
  },

  sendActivityRequest(data, retryCount) {
    const self = this

    app.request({
      url: '/activity/track',
      method: 'POST',
      data,
      success: (res) => {
        app.hideLoading()
        if (res.statusCode === 200) {
          self.handleSaveSuccess(res.data)
        } else {
          self.handleSaveError(res, retryCount, data)
        }
      },
      fail: (err) => {
        console.log('Network error:', err)
        self.handleNetworkError(retryCount, data)
      }
    })
  },

  handleSaveSuccess(result) {
    this.setData({
      trackingData: {
        ...this.data.trackingData,
        distance: result.carbon_saved ? result.carbon_saved / 0.21 : this.data.trackingData.distance,
        carbonSaved: result.carbon_saved,
        serverValidated: true
      }
    })

    let message = `保存成功！\n减少碳排放: ${result.carbon_saved} kg CO₂`

    const unlockedAchievements = result.achievements_unlocked || []
    if (unlockedAchievements.length > 0) {
      this.updateAchievements(unlockedAchievements)
      message += `\n\n🎉 解锁成就: ${unlockedAchievements.map(a => a.name).join('、')}`
    }

    if (result.discount_unlocked) {
      message += `\n🎁 获得折扣: ${result.discount_unlocked.merchant_name} ${result.discount_unlocked.discount_value}`
    }

    wx.showModal({
      title: '记录成功',
      content: message,
      showCancel: false,
      success: () => {
        this.resetTracking()
        this.loadRecentActivities(true)
      }
    })
  },

  handleSaveError(res, retryCount, data) {
    if (retryCount < this.data.maxSyncRetries) {
      wx.showModal({
        title: '保存失败',
        content: `服务器返回错误，是否重试？（第${retryCount + 1}次）`,
        success: (modalRes) => {
          if (modalRes.confirm) {
            this.sendActivityRequest(data, retryCount + 1)
          } else {
            this.cachePendingActivity(data)
            this.resetTracking()
            app.showToast('已保存到本地，稍后重试')
          }
        }
      })
    } else {
      this.cachePendingActivity(data)
      this.resetTracking()
      app.showToast('保存失败，已缓存到本地')
    }
  },

  handleNetworkError(retryCount, data) {
    if (retryCount < this.data.maxSyncRetries) {
      setTimeout(() => {
        app.showLoading('重试中...')
        this.sendActivityRequest(data, retryCount + 1)
      }, 2000)
    } else {
      app.hideLoading()
      this.cachePendingActivity(data)
      this.resetTracking()
      wx.showModal({
        title: '网络异常',
        content: '记录已保存到本地，请在网络恢复后手动上传',
        confirmText: '知道了',
        showCancel: false
      })
    }
  },

  cachePendingActivity(data) {
    try {
      const pending = wx.getStorageSync('pending_activities') || []
      pending.push({
        data,
        timestamp: this.getServerTime(),
        retry_count: 0
      })
      wx.setStorageSync('pending_activities', pending)
      console.log('Activity cached successfully')
    } catch (e) {
      console.error('Cache activity failed:', e)
    }
  },

  syncPendingTrajectory() {
    try {
      const pending = wx.getStorageSync('pending_activities') || []
      if (pending.length === 0) return

      const token = wx.getStorageSync('token')
      if (!token) return

      const self = this
      const toSync = pending.filter(p => p.retry_count < 5)

      if (toSync.length === 0) return

      console.log(`Syncing ${toSync.length} pending activities`)

      toSync.forEach((item, idx) => {
        setTimeout(() => {
          app.request({
            url: '/activity/track',
            method: 'POST',
            data: item.data,
            success: (res) => {
              if (res.statusCode === 200) {
                const allPending = wx.getStorageSync('pending_activities') || []
                const updated = allPending.filter(p =>
                  JSON.stringify(p.data) !== JSON.stringify(item.data)
                )
                wx.setStorageSync('pending_activities', updated)
                console.log('Pending activity synced successfully')
              }
            }
          })
        }, idx * 500)
      })
    } catch (e) {
      console.error('Sync pending failed:', e)
    }
  },

  loadCachedAchievements() {
    try {
      const cached = wx.getStorageSync('unlocked_achievements') || []
      this.setData({
        'achievements.unlocked': cached
      })
    } catch (e) {
      console.error('Load cached achievements failed:', e)
    }
  },

  updateAchievements(newAchievements) {
    if (!newAchievements || newAchievements.length === 0) return

    const unlocked = this.data.achievements.unlocked
    const existingKeys = unlocked.map(a => a.key || a.id)
    const toAdd = newAchievements.filter(a =>
      !existingKeys.includes(a.key || a.id)
    )

    if (toAdd.length > 0) {
      const updated = [...unlocked, ...toAdd]
      this.setData({
        'achievements.unlocked': updated
      })

      try {
        wx.setStorageSync('unlocked_achievements', updated)
      } catch (e) {
        console.error('Cache achievements failed:', e)
      }

      toAdd.forEach(achievement => {
        wx.showToast({
          title: `解锁: ${achievement.name}`,
          icon: 'none',
          duration: 2500
        })
      })
    }
  },

  getActivityIcon(type) {
    const icons = {
      walking: '🚶',
      biking: '🚴',
      vegetarian: '🥗',
      no_plastic: '🛍️',
      public_transport: '🚌'
    }
    return icons[type] || '🌱'
  },

  formatTime(dateStr) {
    const date = new Date(dateStr)
    const month = date.getMonth() + 1
    const day = date.getDate()
    return `${month}月${day}日`
  },

  getCarbonEquivalent(carbon) {
    if (carbon < 0.1) {
      return `相当于种植 ${Math.round(carbon * 200)} 棵小树苗`
    } else if (carbon < 1) {
      return `相当于少开 ${Math.round(carbon * 5)} 公里车`
    } else {
      return `相当于种植 ${Math.round(carbon * 200)} 棵树`
    }
  }
})
