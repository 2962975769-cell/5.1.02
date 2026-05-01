const app = getApp()

Page({
  data: {
    themes: [
      { id: 'no_plastic', name: '无塑料', icon: '🛍️', group_count: 0 },
      { id: 'vegetarian', name: '素食挑战', icon: '🥗', group_count: 0 },
      { id: 'green_transport', name: '绿色出行', icon: '🚴', group_count: 0 },
      { id: 'energy_saving', name: '节能先锋', icon: '💡', group_count: 0 },
      { id: 'recycling', name: '回收达人', icon: '♻️', group_count: 0 },
      { id: 'local_food', name: '本地食材', icon: '🍅', group_count: 0 }
    ],
    selectedTheme: null,
    activeTab: 'all',
    groups: [],
    loading: false,
    showCreateModal: false,
    createForm: {
      name: '',
      theme: 'no_plastic',
      goal_days: 7,
      description: ''
    }
  },

  onLoad() {
    this.loadThemes()
    this.loadGroups()
  },

  onShow() {
    this.loadGroups()
  },

  loadThemes() {
    const token = wx.getStorageSync('token')
    if (!token) return

    app.request({
      url: '/group/themes',
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          const themes = this.data.themes.map(t => {
            const serverTheme = res.data.themes.find(st => st.id === t.id)
            return {
              ...t,
              group_count: serverTheme ? serverTheme.group_count : 0
            }
          })
          this.setData({ themes })
        }
      }
    })
  },

  loadGroups() {
    const token = wx.getStorageSync('token')
    if (!token) return

    this.setData({ loading: true })

    let url = '/group/list'
    if (this.data.activeTab === 'my') {
      url += '?my=true'
    }
    if (this.data.selectedTheme) {
      url += this.data.activeTab === 'my' ? '&' : '?'
      url += `theme=${this.data.selectedTheme}`
    }

    app.request({
      url: url,
      method: 'GET',
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            groups: res.data.groups || [],
            loading: false
          })
        } else {
          this.setData({ loading: false })
        }
      },
      fail: () => {
        this.setData({ loading: false })
      }
    })
  },

  selectTheme(e) {
    const theme = e.currentTarget.dataset.theme
    const newTheme = this.data.selectedTheme === theme ? null : theme
    this.setData({
      selectedTheme: newTheme
    })
    this.loadGroups()
  },

  switchTab(e) {
    const tab = e.currentTarget.dataset.tab
    this.setData({
      activeTab: tab
    })
    this.loadGroups()
  },

  goToGroupDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({
      url: `/pages/group-detail/group-detail?id=${id}`
    })
  },

  goToCreateGroup() {
    this.setData({
      showCreateModal: true,
      createForm: {
        name: '',
        theme: 'no_plastic',
        goal_days: 7,
        description: ''
      }
    })
  },

  closeCreateModal() {
    this.setData({
      showCreateModal: false
    })
  },

  onFormInput(e) {
    const field = e.currentTarget.dataset.field
    const value = e.detail.value
    this.setData({
      [`createForm.${field}`]: value
    })
  },

  selectCreateTheme(e) {
    const theme = e.currentTarget.dataset.theme
    this.setData({
      'createForm.theme': theme
    })
  },

  selectGoalDays(e) {
    const days = parseInt(e.currentTarget.dataset.days)
    this.setData({
      'createForm.goal_days': days
    })
  },

  submitCreateGroup() {
    const form = this.data.createForm

    if (!form.name || form.name.trim() === '') {
      app.showToast('请输入小组名称')
      return
    }

    const token = wx.getStorageSync('token')
    if (!token) {
      app.showToast('请先登录')
      return
    }

    app.showLoading('创建中...')

    app.request({
      url: '/group/create',
      method: 'POST',
      data: {
        name: form.name,
        theme: form.theme,
        goal_days: form.goal_days,
        description: form.description
      },
      success: (res) => {
        app.hideLoading()
        if (res.statusCode === 201 || res.statusCode === 200) {
          app.showToast('创建成功', 'success')
          this.closeCreateModal()
          this.loadGroups()
          this.loadThemes()
        } else {
          app.showToast('创建失败，请重试')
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

  onPullDownRefresh() {
    this.loadThemes()
    this.loadGroups()
    wx.stopPullDownRefresh()
  }
})
