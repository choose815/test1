Page({
    data: {
      targetUrl: ''
    },
    
    onLoad: function (options) {
      // 接收从首页传递过来的URL参数
      if (options.url) {
        const decodedUrl = decodeURIComponent(options.url);
        this.setData({
          targetUrl: decodedUrl
        });
        
        // 可以设置页面标题
        wx.setNavigationBarTitle({
          title: '加载中...'
        });
      } else {
        wx.showToast({
          title: '无效的网页地址',
          icon: 'none'
        });
        
        // 返回上一页
        setTimeout(() => {
          wx.navigateBack();
        }, 1500);
      }
    },
    
    onReady: function () {
      // 页面加载完成
    }
  })