Page({
    data: {
      newsList: [],    // 存储新闻数据
      loading: false   // 加载状态
    },
  
    // 页面一加载就请求新闻
    onLoad() {
      this.getNews();
    },
  
    // 获取新闻接口
    getNews() {
      this.setData({ loading: true });
  
      wx.request({
        url: 'http://10.34.95.50:5001/api/news/list',  // 后端接口
        method: 'GET',
        success: (res) => {
          this.setData({ loading: false });
  
          // 解析后端数据
          if (Array.isArray(res.data?.data)) {
            this.setData({ newsList: res.data.data });
          } else {
            wx.showToast({ title: '暂无新闻数据', icon: 'none' });
          }
        },
        fail: () => {
          this.setData({ loading: false });
          wx.showToast({ title: '加载失败，请检查地址', icon: 'none' });
        }
      });
    },
  
    // 点击新闻项，跳转到原文
    onNewsClick(e) {
      // 获取当前新闻的原文链接（从后端返回的web_url字段）
      const webUrl = e.currentTarget.dataset.weburl;
      
      if (webUrl) {
        // 跳转到webview页面，传递新闻原文地址
        wx.navigateTo({
          url: `/pages/webview/webview?url=${encodeURIComponent(webUrl)}`
        });
      } else {
        // 如果没有原文链接，提示用户
        wx.showToast({ title: '暂无原文链接', icon: 'none' });
      }
    }
  });