const app = getApp()

Page({
  data: {
    userInfo: null,
    isLoggedIn: false,
    dashboard: {
      profile: {
        total_carbon_saved: 0,
        total_activities: 0,
        streak_days: 0
      },
      progress: {
        today: 0,
        week: 0,
        month: 0
      },
      achievements: {
        unlocked: [],
        total_count: 0,
        next: null
      },
      discounts: [],
      eco_level: {
        level: 1,
        name: '环保新手',
        icon: '🌱',
        progress: 0,
        next_level: '绿色探索者'
      },
      heatmap: []
    }
  },

  onLoad() {
    this.checkLoginStatus()
  },

  onShow() {
    if (this.data.isLoggedIn) {
      this.loadDashboard()
    }
  },

  checkLoginStatus() {
    const token = wx.getStorageSync('token')
    const userInfo = wx.getStorageSync('userInfo')

    if (token && userInfo) {
      this.setData({
        token: token,
        userInfo: userInfo,
        isLoggedIn: true
      })
      this.loadDashboard()
    }
  },

  loadDashboard() {
    app.showLoading()
    app.request({
      url: '/auth/dashboard',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            dashboard: res.data
          })
        }
      },
      fail: (err) => {
        console.error('Load dashboard failed:', err)
      },
      complete: () => {
        app.hideLoading()
      }
    })
  },

  handleLogin() {
    app.showLoading('登录中...')

    app.login(
      (data) => {
        app.hideLoading()
        this.setData({
          userInfo: data.user,
          isLoggedIn: true
        })
        this.loadDashboard()
        app.showToast('登录成功', 'success')
      },
      (err) => {
        app.hideLoading()
        console.error('Login failed:', err)
        app.showToast('登录失败，请重试')
      }
    )
  },

  quickAction(e) {
    if (!this.data.isLoggedIn) {
      app.showToast('请先登录')
      return
    }

    const activityType = e.currentTarget.dataset.type
    this.recordActivity(activityType)
  },

  recordActivity(activityType) {
    const activities = {
      walking: { name: '步行', value: 1.0, unit: '公里' },
      biking: { name: '骑行', value: 2.0, unit: '公里' },
      vegetarian: { name: '素食', value: 1.0, unit: '餐' },
      no_plastic: { name: '无塑料', value: 1.0, unit: '天' },
      public_transport: { name: '公共交通', value: 1.0, unit: '次' }
    }

    const activity = activities[activityType]

    wx.showModal({
      title: '记录活动',
      content: `确认记录"${activity.name}"活动吗？`,
      success: (res) => {
        if (res.confirm) {
          this.submitActivity(activityType, activity.value)
        }
      }
    })
  },

  submitActivity(activityType, value) {
    app.showLoading('记录中...')

    wx.getLocation({
      type: 'gcj02',
      success: (locationRes) => {
        this.sendActivityRequest(activityType, value, locationRes.latitude, locationRes.longitude)
      },
      fail: () => {
        this.sendActivityRequest(activityType, value, null, null)
      }
    })
  },

  sendActivityRequest(activityType, value, lat, lng) {
    const data = {
      activity_type: activityType,
      value: value
    }

    if (lat && lng) {
      data.location_lat = lat
      data.location_lng = lng
    }

    app.request({
      url: '/activity/track',
      method: 'POST',
      data: data,
      success: (res) => {
        app.hideLoading()
        if (res.statusCode === 200) {
          const result = res.data
          let message = `记录成功！减少碳排放 ${result.carbon_saved} kg`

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
              this.loadDashboard()
            }
          })
        } else {
          app.showToast('记录失败，请重试')
        }
      },
      fail: () => {
        app.hideLoading()
        app.showToast('网络错误，请重试')
      }
    })
  },

  openCamera() {
    if (!this.data.isLoggedIn) {
      app.showToast('请先登录')
      return
    }

    wx.switchTab({
      url: '/pages/camera/camera'
    })
  },

  goToAchievements() {
    if (!this.data.isLoggedIn) {
      app.showToast('请先登录')
      return
    }

    wx.navigateTo({
      url: '/pages/achievements/achievements'
    })
  },

  getHeatmapColor(intensity) {
    const colors = [
      '#E8F5E9',
      '#C8E6C9',
      '#A5D6A7',
      '#81C784',
      '#66BB6A',
      '#4CAF50',
      '#43A047',
      '#388E3C',
      '#2E7D32',
      '#1B5E20'
    ]
    const index = Math.min(Math.floor(intensity * colors.length), colors.length - 1)
    return colors[index]
  },

  formatDate(dateStr) {
    const date = new Date(dateStr)
    const month = date.getMonth() + 1
    const day = date.getDate()
    return `${month}/${day}`
  },

  formatProgress(achievement) {
    if (!achievement) return ''
    return `${achievement.current}/${achievement.required}`
  }
})
