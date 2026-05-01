const app = getApp()

Page({
  data: {
    userInfo: null,
    dashboard: {
      profile: {
        total_carbon_saved: 0,
        total_activities: 0,
        streak_days: 0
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
      }
    }
  },

  onLoad() {
    this.checkLoginStatus()
  },

  onShow() {
    if (this.data.userInfo) {
      this.loadDashboard()
    }
  },

  checkLoginStatus() {
    const token = wx.getStorageSync('token')
    const userInfo = wx.getStorageSync('userInfo')

    if (token && userInfo) {
      this.setData({
        userInfo: userInfo
      })
      this.loadDashboard()
    }
  },

  loadDashboard() {
    const token = wx.getStorageSync('token')
    if (!token) return

    app.request({
      url: '/auth/dashboard',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            dashboard: res.data
          })
        }
      }
    })
  },

  handleLogin() {
    app.showLoading('登录中...')

    app.login(
      (data) => {
        app.hideLoading()
        this.setData({
          userInfo: data.user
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

  handleLogout() {
    wx.showModal({
      title: '退出登录',
      content: '确定要退出登录吗？',
      success: (res) => {
        if (res.confirm) {
          app.logout()
          this.setData({
            userInfo: null,
            dashboard: {
              profile: {
                total_carbon_saved: 0,
                total_activities: 0,
                streak_days: 0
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
              }
            }
          })
          app.showToast('已退出登录', 'success')
        }
      }
    })
  },

  goToAchievements() {
    wx.navigateTo({
      url: '/pages/achievements/achievements'
    })
  },

  viewHistory() {
    app.showToast('功能开发中')
  },

  viewGroups() {
    wx.switchTab({
      url: '/pages/group/group'
    })
  },

  shareApp() {
    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    })
  },

  aboutUs() {
    wx.showModal({
      title: '关于低碳生活家',
      content: '低碳生活家是一款专注于可持续生活的创新应用，帮助用户量化日常低碳行为，激发社区行动。\n\n版本: 1.0.0\n\n让我们一起为地球减负！🌱',
      showCancel: false
    })
  },

  formatDate(dateStr) {
    if (!dateStr) return ''
    const date = new Date(dateStr)
    const year = date.getFullYear()
    const month = date.getMonth() + 1
    const day = date.getDate()
    return `${year}.${month}.${day}`
  },

  onShareAppMessage() {
    return {
      title: '来和我一起记录低碳生活，保护地球！',
      path: '/pages/index/index'
    }
  }
})
