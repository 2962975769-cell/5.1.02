App({
  globalData: {
    userInfo: null,
    token: null,
    apiBaseUrl: 'http://localhost:5000/api'
  },

  onLaunch() {
    const token = wx.getStorageSync('token')
    if (token) {
      this.globalData.token = token
      this.checkTokenValidity()
    }
  },

  checkTokenValidity() {
    wx.request({
      url: `${this.globalData.apiBaseUrl}/auth/profile`,
      method: 'GET',
      header: {
        'Authorization': `Bearer ${this.globalData.token}`
      },
      success: (res) => {
        if (res.statusCode === 200) {
          this.globalData.userInfo = res.data
        } else {
          this.logout()
        }
      },
      fail: () => {
        console.log('Network error, token validation skipped')
      }
    })
  },

  login(successCallback, failCallback) {
    wx.login({
      success: (loginRes) => {
        wx.getUserProfile({
          desc: '用于完善用户资料',
          success: (profileRes) => {
            this.requestLogin(loginRes.code, profileRes.userInfo, successCallback, failCallback)
          },
          fail: () => {
            this.requestLogin(loginRes.code, null, successCallback, failCallback)
          }
        })
      },
      fail: (err) => {
        console.error('Login failed:', err)
        failCallback && failCallback(err)
      }
    })
  },

  requestLogin(code, userInfo, successCallback, failCallback) {
    const requestData = {
      code: code
    }
    if (userInfo) {
      requestData.nickname = userInfo.nickName
      requestData.avatar_url = userInfo.avatarUrl
    }

    wx.request({
      url: `${this.globalData.apiBaseUrl}/auth/login`,
      method: 'POST',
      header: {
        'Content-Type': 'application/json'
      },
      data: requestData,
      success: (res) => {
        if (res.statusCode === 200) {
          this.globalData.token = res.data.token
          this.globalData.userInfo = res.data.user
          wx.setStorageSync('token', res.data.token)
          wx.setStorageSync('userInfo', res.data.user)
          successCallback && successCallback(res.data)
        } else {
          failCallback && failCallback(res.data)
        }
      },
      fail: (err) => {
        console.error('API login failed:', err)
        failCallback && failCallback(err)
      }
    })
  },

  logout() {
    this.globalData.token = null
    this.globalData.userInfo = null
    wx.removeStorageSync('token')
    wx.removeStorageSync('userInfo')
  },

  request(options) {
    const { url, method, data, success, fail, complete } = options
    const headers = {
      'Content-Type': 'application/json'
    }

    if (this.globalData.token) {
      headers['Authorization'] = `Bearer ${this.globalData.token}`
    }

    wx.request({
      url: `${this.globalData.apiBaseUrl}${url}`,
      method: method || 'GET',
      header: headers,
      data: data,
      success: (res) => {
        if (res.statusCode === 401) {
          this.logout()
          wx.reLaunch({
            url: '/pages/index/index'
          })
          return
        }
        success && success(res)
      },
      fail: fail,
      complete: complete
    })
  },

  showToast(title, icon = 'none') {
    wx.showToast({
      title: title,
      icon: icon,
      duration: 2000
    })
  },

  showLoading(title = '加载中...') {
    wx.showLoading({
      title: title,
      mask: true
    })
  },

  hideLoading() {
    wx.hideLoading()
  }
})
