Page({
    data: {
      searchValue: '',
      showPopup: false,
      imagePath: '',
      canvasWidth: 0,
      canvasHeight: 0,
      analysisResult: null,
      isAnalyzing: false,
      // 简化：只保留主接口
      apiConfig: {
        analyzeUrl: 'http://10.34.95.50:5001/api/analyze' // 主AI模型接口
      }
    },
  
    // 弹窗控制
    showPopup() { this.setData({ showPopup: true }); },
    hidePopup() { this.setData({ showPopup: false }); },
  
    // 选择图片
    chooseFromAlbum() { this.hidePopup(); this.selectImage('album'); },
    takePhoto() { this.hidePopup(); this.selectImage('camera'); },
  
    selectImage(sourceType) {
      if (this.data.isAnalyzing) return;
      wx.chooseImage({
        count: 1,
        sizeType: ['compressed'], // 使用压缩图片
        sourceType: [sourceType],
        success: (res) => {
          const tempFilePath = res.tempFilePaths[0];
          
          // 先检查图片大小
          this.checkImageSize(tempFilePath, (success) => {
            if (success) {
              this.setData({
                imagePath: tempFilePath,
                analysisResult: null,
                isAnalyzing: true
              });
              this.processImage(tempFilePath);
            } else {
              wx.showToast({ 
                title: '图片过大，请选择小于2MB的图片', 
                icon: 'none',
                duration: 3000
              });
            }
          });
        },
        fail: () => {
          wx.showToast({ title: '选择图片失败', icon: 'none' });
        }
      });
    },
  
    // 检查图片大小
    checkImageSize(filePath, callback) {
      wx.getFileInfo({
        filePath: filePath,
        success: (res) => {
          const maxSize = 2 * 1024 * 1024; // 2MB
          callback(res.size <= maxSize);
        },
        fail: () => {
          callback(false);
        }
      });
    },
  
    // 处理图片尺寸
    processImage(imagePath) {
      wx.getImageInfo({
        src: imagePath,
        success: (res) => {
          const maxWidth = 640;
          let width = res.width;
          let height = res.height;
          if (width > maxWidth) {
            const ratio = maxWidth / width;
            width = maxWidth;
            height = height * ratio;
          }
          this.setData({ canvasWidth: width, canvasHeight: height }, () => {
            this.callAnalyzeApi(imagePath); // 调用AI分析接口
          });
        },
        fail: () => {
          this.setData({ isAnalyzing: false });
          wx.hideLoading();
          wx.showToast({ title: '图片处理失败', icon: 'none' });
        }
      });
    },
  
    // 调用AI分析接口
    callAnalyzeApi(imagePath) {
      wx.showLoading({ title: 'AI分析中...', mask: true });
      
      // 上传图片到AI分析接口
      wx.uploadFile({
        url: this.data.apiConfig.analyzeUrl,
        filePath: imagePath,
        name: 'file',
        header: {
          'content-type': 'multipart/form-data'
        },
        success: (res) => {
          wx.hideLoading();
          try {
            const result = JSON.parse(res.data);
            console.log('API响应:', result);
            
            if (result.code === 200 && result.best_result) {
              // 使用AI模型返回的垃圾分类信息
              this.setData({
                analysisResult: {
                  item: result.best_result.item,
                  type: result.best_result.type,
                  typeClass: result.best_result.typeClass,
                  description: result.best_result.description
                },
                isAnalyzing: false
              });
            } else {
              this.setData({ isAnalyzing: false });
              wx.showToast({ 
                title: result.message || '分析失败，请重试', 
                icon: 'none',
                duration: 3000
              });
            }
          } catch (e) {
            console.error('解析结果失败:', e);
            this.setData({ isAnalyzing: false });
            wx.showToast({ title: '解析结果失败', icon: 'none' });
          }
        },
        fail: (err) => {
          wx.hideLoading();
          this.setData({ isAnalyzing: false });
          console.error('AI分析接口调用失败：', err);
          wx.showToast({ title: '识别失败，请检查网络', icon: 'none' });
        }
      });
    },
  
    // 重新识别和预览
    resetAnalysis() {
      this.setData({ 
        imagePath: '', 
        analysisResult: null, 
        isAnalyzing: false 
      });
    },
  
    previewImage() {
      if (this.data.imagePath) {
        wx.previewImage({ 
          urls: [this.data.imagePath] 
        });
      }
    },
  
    // 分享功能
    onShareAppMessage() {
      return {
        title: 'AI智能垃圾分类',
        path: '/pages/index/index',
        imageUrl: this.data.imagePath || '/images/share-default.jpg'
      };
    },
  
    // 处理图片压缩（如果仍然遇到大小问题）
    compressImage(filePath, callback) {
      wx.compressImage({
        src: filePath,
        quality: 80, // 压缩质量
        success: (res) => {
          callback(res.tempFilePath);
        },
        fail: () => {
          callback(filePath); // 压缩失败则使用原图
        }
      });
    }
  });