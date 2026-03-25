Page({
    data: {
        activeName: 'a',
      swiperHeight: 400,
      adsWitchText: [
        {
          id: 1,
          imgUrl: 'https://v2.cri.cn/5ff2575e-563a-45ca-835a-7c597deb3c5f/image/6aadd5fac42c4f00b3d75ef665b02965.1269x718.750x2147483647.png',
          text: '火炬在广州传递 垃圾分类及环卫保洁助力全运筹办',
          linkUrl: 'https://gd.cri.cn/n/20251103/f8ff4e25-5bce-98f3-d75e-d7037443525c.html'
        },
        {
          id: 2,
          imgUrl: 'https://ts1.tc.mm.bing.net/th/id/OIP-C.xm3p20DcCn-_D6d_-YbVDgHaE8?rs=1&pid=ImgDetMain&o=7&rm=3',
          text: 'APEC现场快评丨一座垃圾发电站，在越南交出的“绿色答卷”',
          linkUrl: 'https://news.cri.cn/20251030/c5183520-c675-b4a7-1669-852f424c8ced.html'
        },
        {
          id: 3,
          imgUrl: 'https://media.nfnews.com/nfplus/ossfs/pic/xy/202511/02/91248b30f3604684bc80f543d6521f85_batchwm.jpeg?x-oss-process=style/w640',
          text: '广州白云区城管打造智慧一体化垃圾转运站',
          linkUrl: 'https://gd.cri.cn/n/20251101/ffda96e2-6bfb-7168-a9a7-5f188561ae07.html'
        }
      ],
      buttons: [
        { 
          icon: '/pages/images/垃圾分类.png', 
          text: '相关新闻',
          url: '/pages/test1/test1_1/test1_1'
        },
        { 
          icon: '/pages/images/大件垃圾运输车.png', 
          text: '大件垃圾',
          url: '/pages/test1/test1_2/test1_2'
        },
        { 
          icon: '/pages/images/test.png', 
          text: '小测试',
          url: '/pages/test1/test1_3/test1_3'
        }
      ]
    },
  
    /**
     * 解决报错的关键：定义onBannerTap函数
     */
    onBannerTap: function(event) {
      console.log('轮播图被点击', event);
      // 获取通过data-*属性传递的数据
      const url = event.currentTarget.dataset.url;
      const index = event.currentTarget.dataset.index;
      
      if (url) {
        // 跳转到webview页面
        wx.navigateTo({
          url: '/pages/webview/webview?url=' + encodeURIComponent(url)
        });
      } else {
        wx.showToast({
          title: '该图片暂无跳转链接',
          icon: 'none'
        });
      }
    },
  // 新闻图片点击事件
  onNewsImageTap: function(event) {
    console.log('新闻图片被点击', event);
    // 获取通过data-*属性传递的数据
    const url = event.currentTarget.dataset.url;
    
    if (url) {
      // 跳转到webview页面
      wx.navigateTo({
        url: '/pages/webview/webview?url=' + encodeURIComponent(url)
      });
    } else {
      wx.showToast({
        title: '该新闻暂无跳转链接',
        icon: 'none'
      });
    }
  },
    // 其他生命周期函数或自定义方法...
    onLoad: function(options) {
      // 页面初始化逻辑
    },
    onButtonTap: function(e) {
        const index = e.currentTarget.dataset.index;
        const button = this.data.buttons[index];
        
        console.log(`点击了第${index + 1}个按钮: ${button.text}`);
        
        wx.navigateTo({
          url: button.url
        });
      }
  })