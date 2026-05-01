const app = getApp()

Page({
  data: {
    flashMode: 'auto',
    capturedImage: null,
    showResult: false,
    isAnalyzing: false,
    result: null,
    currentGroup: null
  },

  onLoad() {
    this.checkCameraAuth()
  },

  checkCameraAuth() {
    wx.getSetting({
      success: (res) => {
        if (!res.authSetting['scope.camera']) {
          wx.authorize({
            scope: 'scope.camera',
            fail: () => {
              wx.showModal({
                title: '需要相机权限',
                content: '请授权相机权限以进行物品识别',
                confirmText: '去设置',
                success: (modalRes) => {
                  if (modalRes.confirm) {
                    wx.openSetting()
                  }
                }
              })
            }
          })
        }
      }
    })
  },

  onCameraError(e) {
    console.error('Camera error:', e)
    app.showToast('相机启动失败，请检查权限')
  },

  switchFlash() {
    const modes = ['auto', 'on', 'off']
    const currentIndex = modes.indexOf(this.data.flashMode)
    const nextIndex = (currentIndex + 1) % modes.length
    this.setData({
      flashMode: modes[nextIndex]
    })
  },

  takePhoto() {
    if (this.data.isAnalyzing) return

    const ctx = wx.createCameraContext()

    app.showLoading('拍照中...')

    ctx.takePhoto({
      quality: 'high',
      success: (res) => {
        app.hideLoading()
        this.setData({
          capturedImage: res.tempImagePath
        })
      },
      fail: (err) => {
        app.hideLoading()
        console.error('Take photo failed:', err)
        app.showToast('拍照失败，请重试')
      }
    })
  },

  chooseFromAlbum() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['album'],
      success: (res) => {
        if (res.tempFiles && res.tempFiles.length > 0) {
          this.setData({
            capturedImage: res.tempFiles[0].tempFilePath
          })
        }
      },
      fail: (err) => {
        console.error('Choose image failed:', err)
      }
    })
  },

  retakePhoto() {
    this.setData({
      capturedImage: null,
      showResult: false,
      result: null
    })
  },

  analyzePhoto() {
    if (!this.data.capturedImage) {
      app.showToast('请先拍摄或选择图片')
      return
    }

    const token = wx.getStorageSync('token')
    if (!token) {
      app.showToast('请先登录')
      wx.switchTab({
        url: '/pages/index/index'
      })
      return
    }

    this.setData({
      isAnalyzing: true
    })

    wx.uploadFile({
      url: `${app.globalData.apiBaseUrl}/image/analyze`,
      filePath: this.data.capturedImage,
      name: 'image',
      header: {
        'Authorization': `Bearer ${token}`
      },
      success: (res) => {
        this.setData({
          isAnalyzing: false
        })

        if (res.statusCode === 200) {
          try {
            const data = JSON.parse(res.data)
            this.setData({
              result: data,
              showResult: true
            })
          } catch (e) {
            console.error('Parse response failed:', e)
            app.showToast('解析结果失败')
          }
        } else {
          app.showToast('识别失败，请重试')
        }
      },
      fail: (err) => {
        this.setData({
          isAnalyzing: false
        })
        console.error('Upload image failed:', err)
        app.showToast('网络错误，请重试')
      }
    })
  },

  closeResult() {
    this.setData({
      showResult: false
    })
  },

  saveAndShare() {
    const result = this.data.result
    if (!result) return

    let shareText = '我在低碳生活家完成了一次环保识别！\n'

    if (result.primary) {
      shareText += `识别到: ${result.primary.name}\n`
      shareText += `环保指数: ${result.eco_score}分\n`
    }

    if (result.carbon_saved) {
      shareText += `减少碳排放: ${result.carbon_saved} kg\n`
    }

    if (result.suggestion) {
      shareText += `\n💡 ${result.suggestion.suggestion}`
    }

    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    })

    app.showToast('已准备好分享', 'success')
  },

  getItemIcon(category) {
    const icons = {
      plastic: '🛍️',
      food: '🥗',
      transport: '🚴',
      energy: '💡',
      eco: '♻️',
      paper: '📄'
    }
    return icons[category] || '🌱'
  },

  onShareAppMessage() {
    const result = this.data.result
    let title = '来看看我识别的环保物品'

    if (result && result.primary) {
      title = `我识别了${result.primary.name}，环保指数${result.eco_score}分！`
    }

    return {
      title: title,
      path: '/pages/index/index',
      imageUrl: this.data.capturedImage
    }
  }
})
