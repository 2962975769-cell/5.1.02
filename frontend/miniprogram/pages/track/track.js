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
      carbonSaved: 0
    },
    markers: [],
    polyline: [{
      points: [],
      color: '#4CAF50',
      width: 8,
      arrowLine: true
    }],
    trajectory: [],
    startTime: null,
    pauseTime: null,
    pauseDuration: 0,
    currentGroup: null,
    isGroupPickerOpen: false,
    myGroups: [],
    groupContribution: 0,
    recentActivities: []
  },

  onLoad() {
    this.loadMyGroups()
    this.loadRecentActivities()
  },

  onShow() {
    this.loadMyGroups()
    this.loadRecentActivities()
  },

  onUnload() {
    if (this.data.isTracking) {
      this.stopLocationUpdates()
    }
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
      url: '/group/list?my=true',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            myGroups: res.data.groups || []
          })
        }
      }
    })
  },

  loadRecentActivities() {
    const token = wx.getStorageSync('token')
    if (!token) return

    app.request({
      url: '/activity/history?per_page=5',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            recentActivities: res.data.records || []
          })
        }
      }
    })
  },

  startTracking() {
    if (!this.data.selectedMode) {
      app.showToast('请先选择出行方式')
      return
    }

    wx.authorize({
      scope: 'scope.userLocation',
      success: () => {
        this.beginTracking()
      },
      fail: () => {
        wx.showModal({
          title: '需要位置权限',
          content: '请授权位置权限以记录您的出行轨迹',
          confirmText: '去设置',
          success: (res) => {
            if (res.confirm) {
              wx.openSetting()
            }
          }
        })
      }
    })
  },

  beginTracking() {
    this.setData({
      isTracking: true,
      isPaused: false,
      startTime: Date.now(),
      pauseDuration: 0,
      trajectory: [],
      trackingData: {
        distance: 0,
        duration: 0,
        carbonSaved: 0
      },
      markers: [],
      polyline: [{
        points: [],
        color: '#4CAF50',
        width: 8,
        arrowLine: true
      }]
    })

    this.durationTimer = setInterval(() => {
      if (!this.data.isPaused) {
        this.updateDuration()
      }
    }, 1000)

    wx.startLocationUpdate({
      success: () => {
        console.log('Location update started')
      }
    })

    wx.onLocationChange((location) => {
      if (!this.data.isPaused) {
        this.handleLocationUpdate(location)
      }
    })

    wx.showToast({
      title: '开始追踪',
      icon: 'success'
    })
  },

  handleLocationUpdate(location) {
    const newPoint = {
      latitude: location.latitude,
      longitude: location.longitude
    }

    const trajectory = this.data.trajectory
    trajectory.push(newPoint)

    let distance = this.data.trackingData.distance
    if (trajectory.length >= 2) {
      const lastPoint = trajectory[trajectory.length - 2]
      const segmentDistance = this.calculateDistance(
        lastPoint.latitude, lastPoint.longitude,
        newPoint.latitude, newPoint.longitude
      )
      distance += segmentDistance
    }

    const carbonSaved = this.calculateCarbonSaved(distance)

    const polyline = this.data.polyline
    polyline[0].points = trajectory.map(p => ({
      latitude: p.latitude,
      longitude: p.longitude
    }))

    const markers = []
    if (trajectory.length > 0) {
      markers.push({
        id: 0,
        latitude: trajectory[0].latitude,
        longitude: trajectory[0].longitude,
        iconPath: '/assets/icons/start.png',
        width: 40,
        height: 40
      })
    }

    this.setData({
      trajectory,
      currentLocation: {
        lat: location.latitude,
        lng: location.longitude
      },
      trackingData: {
        ...this.data.trackingData,
        distance: parseFloat(distance.toFixed(2)),
        carbonSaved: parseFloat(carbonSaved.toFixed(4))
      },
      polyline,
      markers,
      hasTrajectory: trajectory.length > 0
    })
  },

  calculateDistance(lat1, lon1, lat2, lon2) {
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

  calculateCarbonSaved(distance) {
    const factors = {
      walking: 0.21,
      biking: 0.21,
      public_transport: 0.13
    }
    return distance * (factors[this.data.selectedMode] || 0.2)
  },

  updateDuration() {
    const now = Date.now()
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
      pauseTime: Date.now()
    })
    wx.showToast({
      title: '已暂停',
      icon: 'none'
    })
  },

  resumeTracking() {
    if (this.data.pauseTime) {
      const pauseDuration = this.data.pauseDuration + (Date.now() - this.data.pauseTime)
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

    if (this.data.trackingData.distance > 0) {
      wx.showModal({
        title: '确认结束',
        content: `本次出行 ${this.data.trackingData.distance} 公里，减少碳排放 ${this.data.trackingData.carbonSaved} kg\n是否保存记录？`,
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

  stopLocationUpdates() {
    try {
      wx.stopLocationUpdate()
      wx.offLocationChange()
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
        carbonSaved: 0
      },
      trajectory: [],
      markers: [],
      polyline: [{
        points: [],
        color: '#4CAF50',
        width: 8,
        arrowLine: true
      }]
    })
  },

  saveActivity() {
    app.showLoading('保存中...')

    const data = {
      activity_type: this.data.selectedMode,
      value: this.data.trackingData.distance,
      trajectory: this.data.trajectory.map(p => [p.latitude, p.longitude])
    }

    if (this.data.currentGroup) {
      data.group_id = this.data.currentGroup.id
    }

    if (this.data.trajectory.length > 0) {
      const lastPoint = this.data.trajectory[this.data.trajectory.length - 1]
      data.location_lat = lastPoint.latitude
      data.location_lng = lastPoint.longitude
    }

    app.request({
      url: '/activity/track',
      method: 'POST',
      data,
      success: (res) => {
        app.hideLoading()
        if (res.statusCode === 200) {
          const result = res.data
          let message = `保存成功！减少碳排放 ${result.carbon_saved} kg`

          if (result.achievements_unlocked && result.achievements_unlocked.length > 0) {
            message += `\n🎉 解锁成就: ${result.achievements_unlocked[0].name}`
          }

          if (result.discount_unlocked) {
            message += `\n🎁 获得折扣: ${result.discount_unlocked.merchant_name}`
          }

          wx.showModal({
            title: '记录成功',
            content: message,
            showCancel: false,
            success: () => {
              this.resetTracking()
              this.loadRecentActivities()
            }
          })
        } else {
          app.showToast('保存失败，请重试')
        }
      },
      fail: () => {
        app.hideLoading()
        app.showToast('网络错误')
      }
    })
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
