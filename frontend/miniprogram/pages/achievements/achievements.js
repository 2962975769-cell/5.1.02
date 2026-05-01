const app = getApp()

Page({
  data: {
    activeTab: 'unlocked',
    unlockedCount: 0,
    totalCount: 8,
    completionRate: 0,
    unlockedAchievements: [],
    lockedAchievements: [],
    discounts: [],
    loading: true,
    allAchievements: [
      { key: 'first_activity', name: '环保新手', description: '完成第一个环保活动', icon: '🌱', condition_type: 'total_activities', condition_value: 1, reward_points: 10 },
      { key: 'ten_activities', name: '环保达人', description: '完成10个环保活动', icon: '🌟', condition_type: 'total_activities', condition_value: 10, reward_points: 50 },
      { key: 'fifty_activities', name: '环保先锋', description: '完成50个环保活动', icon: '🏆', condition_type: 'total_activities', condition_value: 50, reward_points: 200 },
      { key: 'hundred_activities', name: '环保大师', description: '完成100个环保活动', icon: '👑', condition_type: 'total_activities', condition_value: 100, reward_points: 500 },
      { key: 'five_kg_carbon', name: '低碳生活家', description: '累计减少5公斤碳排放', icon: '🌍', condition_type: 'total_carbon', condition_value: 5.0, reward_points: 100 },
      { key: 'fifty_kg_carbon', name: '地球卫士', description: '累计减少50公斤碳排放', icon: '🛡️', condition_type: 'total_carbon', condition_value: 50.0, reward_points: 300 },
      { key: 'seven_day_streak', name: '坚持一周', description: '连续7天完成环保活动', icon: '🔥', condition_type: 'streak_days', condition_value: 7, reward_points: 150 },
      { key: 'thirty_day_streak', name: '月度之星', description: '连续30天完成环保活动', icon: '⭐', condition_type: 'streak_days', condition_value: 30, reward_points: 500 }
    ]
  },

  onLoad() {
    this.loadData()
  },

  onShow() {
    this.loadData()
  },

  loadData() {
    const token = wx.getStorageSync('token')
    if (!token) {
      this.setData({ loading: false })
      return
    }

    this.setData({ loading: true })

    app.request({
      url: '/auth/dashboard',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.processDashboardData(res.data)
        }
        this.setData({ loading: false })
      },
      fail: () => {
        this.setData({ loading: false })
      }
    })
  },

  processDashboardData(dashboard) {
    const unlocked = dashboard.achievements.unlocked || []
    const next = dashboard.achievements.next
    const total = dashboard.achievements.total_count || 8
    const profile = dashboard.profile || {}

    const unlockedCount = unlocked.length
    const completionRate = total > 0 ? Math.round((unlockedCount / total) * 100) : 0

    const unlockedAchievements = unlocked.map(item => ({
      ...item,
      unlocked_at: item.unlocked_at
    }))

    const unlockedKeys = unlocked.map(item => item.key)
    const lockedAchievements = []

    for (const achievement of this.data.allAchievements) {
      if (!unlockedKeys.includes(achievement.key)) {
        let progress = 0
        let current = 0

        if (achievement.condition_type === 'total_activities') {
          current = profile.total_activities || 0
          progress = current / achievement.condition_value
        } else if (achievement.condition_type === 'total_carbon') {
          current = profile.total_carbon_saved || 0
          progress = current / achievement.condition_value
        } else if (achievement.condition_type === 'streak_days') {
          current = profile.streak_days || 0
          progress = current / achievement.condition_value
        }

        progress = Math.min(progress, 0.99)

        lockedAchievements.push({
          ...achievement,
          progress: progress,
          current: current
        })
      }
    }

    this.setData({
      unlockedCount,
      totalCount: total,
      completionRate,
      unlockedAchievements,
      lockedAchievements,
      discounts: dashboard.discounts || []
    })
  },

  switchTab(e) {
    const tab = e.currentTarget.dataset.tab
    this.setData({
      activeTab: tab
    })
  },

  copyCode(e) {
    const code = e.currentTarget.dataset.code
    wx.setClipboardData({
      data: code,
      success: () => {
        app.showToast('已复制', 'success')
      }
    })
  },

  formatTime(timeStr) {
    if (!timeStr) return ''
    const date = new Date(timeStr)
    const year = date.getFullYear()
    const month = date.getMonth() + 1
    const day = date.getDate()
    return `${year}.${month}.${day}`
  }
})
