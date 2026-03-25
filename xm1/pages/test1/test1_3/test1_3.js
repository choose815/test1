const TEST_API = "http://10.34.95.50:5001/api/test/questions";

Page({
  data: {
    testStatus: "init",
    loading: false,
    questions: [],
    totalCount: 0,
    currentIndex: 0,
    currentQuestion: null,
    selectedIndex: -1,
    isCorrect: false,
    correctCount: 0,
    score: 0,
    tipsText: "",
    tipsBgColor: "",
    tipsColor: ""
  },

  startTest() {
    this.setData({ loading: true });

    wx.request({
      url: TEST_API,
      method: "GET",
      success: (res) => {
        console.log("后端返回的完整数据：", res.data.data.questions);
        if (res.data.status === "success" && res.data.data.questions.length > 0) {
          let allQuestions = res.data.data.questions;

          // 题目正确索引
          const validQuestions = allQuestions.map(q => {
            
            if (q.correct_index === undefined || q.correct_index === null) {
              console.error(`题目ID:${q.id} 缺失 correct_index 字段！已默认设为0`);
              return { ...q, correct_index: 0 };
            }

            // 2. 转换为数字
            let correctIndex = Number(q.correct_index);
            const optionLength = q.options.length;

            if (isNaN(correctIndex) || correctIndex < 0 || correctIndex >= optionLength) {
              console.warn(`题目ID:${q.id} 正确索引无效（原索引:${q.correct_index}），已默认设为0`);
              correctIndex = 0;
            }

            return { ...q, correct_index: correctIndex };
          });

          this.setData({
            questions: validQuestions,
            totalCount: validQuestions.length,
            currentIndex: 0,
            currentQuestion: validQuestions[0],
            selectedIndex: -1,
            correctCount: 0,
            testStatus: "doing",
            loading: false
          });

          wx.showToast({ title: `已加载${validQuestions.length}道测试题`, icon: "none" });
        } else {
          wx.showToast({ title: "获取题目失败", icon: "none" });
          this.setData({ loading: false });
        }
      },
      fail: () => {
        wx.showToast({ title: "网络请求失败", icon: "none" });
        this.setData({ loading: false });
      }
    });
  },

  selectOption(e) {
    const selectedIndex = Number(e.currentTarget.dataset.index);
    this.setData({ selectedIndex });
  },

  submitAnswer() {
    const { currentQuestion, selectedIndex, correctCount } = this.data;

    if (selectedIndex === -1 || selectedIndex >= currentQuestion.options.length) {
      wx.showToast({ title: "请选择有效选项", icon: "none" });
      return;
    }

    const isCorrect = selectedIndex === currentQuestion.correct_index;
    this.setData({
      isCorrect,
      correctCount: isCorrect ? correctCount + 1 : correctCount,
      testStatus: "feedback"
    });
  },

  nextStep() {
    const { currentIndex, totalCount, questions } = this.data;

    if (currentIndex + 1 < totalCount) {
      this.setData({
        currentIndex: currentIndex + 1,
        currentQuestion: questions[currentIndex + 1],
        selectedIndex: -1,
        testStatus: "doing"
      });
    } else {
      const score = Math.round((this.data.correctCount / totalCount) * 100);
      let tipsText, tipsBgColor, tipsColor;

      if (score === 100) {
        tipsText = "恭喜！全部答对了，太厉害了！";
        tipsBgColor = "#e8f5e9";
        tipsColor = "#2e7d32";
      } else if (score >= 80) {
        tipsText = "很不错！继续加油哦~";
        tipsBgColor = "#e3f2fd";
        tipsColor = "#1565c0";
      } else if (score >= 60) {
        tipsText = "刚好及格，再努力一下就能更棒！";
        tipsBgColor = "#fff8e1";
        tipsColor = "#ff8f00";
      } else {
        tipsText = "继续努力，多练习一定能进步！";
        tipsBgColor = "#ffebee";
        tipsColor = "#c62828";
      }

      this.setData({
        testStatus: "result",
        score,
        tipsText,
        tipsBgColor,
        tipsColor
      });
    }
  },

  restartTest() {
    this.setData({
      testStatus: "init",
      questions: [],
      totalCount: 0,
      currentIndex: 0,
      currentQuestion: null,
      selectedIndex: -1,
      isCorrect: false,
      correctCount: 0,
      score: 0
    });
    this.startTest();
  }
});