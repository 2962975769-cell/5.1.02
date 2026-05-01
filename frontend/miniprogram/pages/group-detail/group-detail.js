const app = getApp()

Page({
  data: {
    groupId: null,
    group: null,
    loading: true,
    myProgressPercent: 0
  },

  onLoad(options) {
    if (options.id) {
      this.setData({ groupId: parseInt(options.id) })
      this.loadGroupDetail()
    } else {
      app.showToast('小组不存在')
      wx.navigateBack()
    }
  },

  loadGroupDetail() {
    const token = wx.getStorageSync('token')
    if (!token) {
      this.setData({ loading: false })
      return
    }

    this.setData({ loading: true })

    app.request({
      url: `/group/${this.data.groupId}`,
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          const group = res.data
          let myProgressPercent = 0

          if (group.my_progress && group.goal_days > 0) {
            myProgressPercent = (group.my_progress.completed_days / group.goal_days) * 360
            myProgressPercent = Math.min(myProgressPercent, 360)
          }

          this.setData({
            group,
            myProgressPercent,
            loading: false
          })
        } else {
          this.setData({ loading: false })
          app.showToast('加载失败')
        }
      },
      fail: () => {
        this.setData({ loading: false })
        app.showToast('网络错误')
      }
    })
  },

  toggleMembership() {
    const token = wx.getStorageSync('token')
    if (!token) {
      app.showToast('请先登录')
      return
    }

    const group = this.data.group
    const isMember = group.is_member

    const action = isMember ? 'leave' : 'join'
    const url = `/group/${this.data.groupId}/${action}`

    const confirmText = isMember ? '确定要退出小组吗？' : '确定要加入这个小组吗？'

    wx.showModal({
      title: isMember ? '退出小组' : '加入小组',
      content: confirmText,
      success: (res) => {
        if (res.confirm) {
          this.doToggleMembership(url, action)
        }
      }
    })
  },

  doToggleMembership(url, action) {
    app.showLoading(action === 'join' ? '加入中...' : '退出中...')

    app.request({
      url: url,
      method: 'POST',
      success: (res) => {
        app.hideLoading()
        if (res.statusCode === 200 || res.statusCode === 201) {
          app.showToast(
            action === 'join' ? '加入成功' : '已退出',
            'success'
          )
          this.loadGroupDetail()
        } else {
          app.showToast('操作失败')
        }
      },
      fail: () => {
        app.hideLoading()
        app.showToast('网络错误')
      }
    })
  },

  getThemeIcon(theme) {
    const icons = {
      no_plastic: '🛍️',
      vegetarian: '🥗',
      green_transport: '🚴',
      energy_saving: '💡',
      recycling: '♻️',
      local_food: '🍅'
    }
    return icons[theme] || '🌱'
  },

  getTopRankIcon(index) {
    const icons = ['🥇', '🥈', '🥉']
    return icons[index] || (index + 1)
  },

  formatDate(dateStr) {
    const date = new Date(dateStr)
    const month = date.getMonth() + 1
    const day = date.getDate()
    return `${month}/${day}`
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

  onPullDownRefresh() {
    this.loadGroupDetail()
    wx.stopPullDownRefresh()
  }
})
