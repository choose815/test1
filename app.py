from flask import Flask, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
import os
from functools import wraps
import pymysql
import base64
import requests
from datetime import datetime
from werkzeug.utils import secure_filename

pymysql.install_as_MySQLdb()

app = Flask(__name__)
CORS(app, resources=r'/*')
app.secret_key = 'garbage_detection_secret_key_123'

# 数据库配置
app.config['SQLALCHEMY_DATABASE_URI'] = "mysql+pymysql://root:123456@localhost:3306/garbage_db?charset=utf8mb4"
app.config['SQLALCHEMY_BINDS'] = {
    'test_db': "mysql+pymysql://root:123456@localhost:3306/test_db?charset=utf8mb4"
}
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# 文件上传配置
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# 模型接口配置
app.config['MODEL_API_URL'] = "http://127.0.0.1:8000/v1/chat/completions"
app.config['API_KEY'] = "Haa1cvfb*zzp_8Gn1gsBy1ogROHqapzX0Ccdoyjvn$cnMmkF80_5QoD8tlfTr0L*nkMNTAF4R6Ar0"


#HTML模板函数
def render_template(title, content, nav_type='default'):
    """统一页面渲染函数"""
    nav_templates = {
        'default': '''
        <div style="margin: 20px 0; text-align: center;">
            <a href="/" style="padding: 10px 20px; background: #333; color: white; text-decoration: none; border-radius: 5px;">返回首页</a>
            <a href="/garbage-detect" style="margin-left: 15px; padding: 10px 20px; background: #4CAF50; color: white; text-decoration: none; border-radius: 5px;">垃圾识别</a>
            <a href="/news" style="margin-left: 15px; padding: 10px 20px; background: #2196F3; color: white; text-decoration: none; border-radius: 5px;">新闻资讯</a>
            <a href="/test/start" style="margin-left: 15px; padding: 10px 20px; background: #FF9800; color: white; text-decoration: none; border-radius: 5px;">垃圾分类测试</a>
        </div>
        ''',
        'admin': '''
        <div style="margin-bottom: 20px; text-align: right;">
            <a href="/admin" style="padding: 8px 16px; background: #333; color: white; text-decoration: none; border-radius: 5px; font-size: 14px; margin-right:10px;">返回管理员中心</a>
            <a href="/admin/logout" style="padding: 8px 16px; background: #f44336; color: white; text-decoration: none; border-radius: 5px; font-size: 14px;">退出登录</a>
        </div>
        ''',
        'simple': '''
        <div style="margin: 20px 0; text-align: center;">
            <a href="/" style="padding: 10px 20px; background: #333; color: white; text-decoration: none; border-radius: 5px;">返回首页</a>
        </div>
        ''',
        'home': ''
    }

    return f'''
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{ font-family: Arial, sans-serif; padding: 20px; max-width: 800px; margin: 0 auto; }}
            h1 {{ color: #333; text-align: center; margin-bottom: 30px; }}
        </style>
    </head>
    <body>
        <h1>{title}</h1>
        {nav_templates.get(nav_type, nav_templates['default'])}
        {content}
    </body>
    </html>
    '''


def render_error(message, back_url=None, back_text="返回"):
    """统一错误页面"""
    back_link = f'<a href="{back_url}" style="padding: 12px 28px; background: #2196F3; color: white; text-decoration: none; border-radius: 6px; font-size: 16px;">{back_text}</a>' if back_url else ''

    content = f'''
    <div style="margin: 30px 0; text-align: center; padding: 30px; border: 1px dashed #d32f2f; border-radius: 8px; background: #fef2f2;">
        <p style="font-size: 18px; color: #666; margin: 0;">{message}</p>
    </div>
    <div style="text-align: center; margin: 30px 0;">
        {back_link}
    </div>
    '''
    return render_template('操作失败', content, 'simple')


#数据库模型
class News(db.Model):
    __tablename__ = 'news'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, nullable=True)
    cover_img = db.Column(db.String(255), nullable=True)
    web_url = db.Column(db.String(255), nullable=False)
    create_time = db.Column(db.DateTime, default=db.func.current_timestamp())


class TestQuestion(db.Model):
    __bind_key__ = 'test_db'
    __tablename__ = 'test_questions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(255), nullable=False)
    options = db.Column(db.JSON, nullable=False)
    correct_index = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(50), default="垃圾分类")
    difficulty = db.Column(db.String(20), default="easy")
    explanation = db.Column(db.Text, nullable=True)
    create_time = db.Column(db.DateTime, default=db.func.current_timestamp())


# 辅助函数
def allowed_file(filename):

    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def check_image_size(file_path, max_size_mb=2):

    try:
        file_size = os.path.getsize(file_path)
        return file_size <= max_size_mb * 1024 * 1024
    except:
        return False


def analyze_image(image_data, is_base64=False):

    try:
        # 处理图片数据
        if is_base64:
            base64_image = image_data
        else:
            with open(image_data, "rb") as f:
                base64_image = base64.b64encode(f.read()).decode('utf-8')

        # 构造模型请求
        payload = {
            "model": "qwen",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "这张图的前景物体是什么？属于哪种垃圾？分点回答：物体名称、垃圾类别、详细说明。"
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                        }
                    ]
                }
            ],
            "max_tokens": 300
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {app.config['API_KEY']}"
        }

        response = requests.post(
            app.config['MODEL_API_URL'],
            headers=headers,
            json=payload,
            timeout=60
        )
        response.raise_for_status()
        model_result = response.json()

        # 解析结果
        content = model_result["choices"][0]["message"]["content"]
        lines = [line.strip() for line in content.split('\n') if line.strip()]

        garbage_type = lines[1].split('：')[1] if len(lines) >= 2 and '：' in lines[1] else (
            lines[1] if len(lines) >= 2 else "未知")

        structured_result = {
            "object": lines[0].split('：')[1] if len(lines) >= 1 and '：' in lines[0] else lines[0],
            "garbage_type": garbage_type,
            "description": '\n'.join(lines[2:]) if len(lines) >= 3 else "无详细说明",
            "typeClass": {
                "可回收物": "recyclable",
                "厨余垃圾": "kitchen",
                "有害垃圾": "harmful",
                "其他垃圾": "other"
            }.get(garbage_type, "other")
        }

        return structured_result, None

    except Exception as e:
        error_msg = f"分析失败：{str(e)}"
        print(f"图片分析错误：{error_msg}")
        return None, error_msg


#管理员装饰器
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login', next=request.url))
        return f(*args, **kwargs)

    return decorated_function


#路由定义
#路由定义

# 1. 首页
@app.route('/')
def index():
    content = '''
    <div style="display: flex; gap: 30px; flex-wrap: wrap;">
        <a href="/garbage-detect" style="flex: 1; min-width: 200px; padding: 25px 0; background: #4CAF50; color: white; text-decoration: none; border-radius: 8px; font-size: 20px; text-align: center; transition: background 0.3s;">
            垃圾识别
        </a>
        <a href="/news" style="flex: 1; min-width: 200px; padding: 25px 0; background: #2196F3; color: white; text-decoration: none; border-radius: 8px; font-size: 20px; text-align: center; transition: background 0.3s;">
            新闻资讯
        </a>
        <a href="/test/start" style="flex: 1; min-width: 200px; padding: 25px 0; background: #FF9800; color: white; text-decoration: none; border-radius: 8px; font-size: 20px; text-align: center; transition: background 0.3s;">
            垃圾分类测试
        </a>
    </div>
    <div style="text-align: center; margin-top: 20px; font-size: 14px; color: #999;">
        <a href="/admin" style="color: #666; text-decoration: none;">管理员入口 →</a>
    </div>
    '''
    return render_template('垃圾分类与新闻系统', content, 'home')


# 2. 垃圾识别功能
@app.route('/garbage-detect')
def garbage_detect_page():
    content = '''
    <div style="border: 1px solid #eee; border-radius: 8px; padding: 40px; background: #f9f9f9; margin-top: 30px; text-align: center;">
        <p style="color: #666; font-size: 16px; margin-bottom: 30px;">请上传PNG/JPG/JPEG/GIF格式的图片，AI将自动识别垃圾分类</p>
        <form action="/detect" method="post" enctype="multipart/form-data" style="margin: 30px 0;">
            <input type="file" name="file" accept="image/*" required style="padding: 10px; font-size: 16px; margin-bottom: 20px; display: block; margin-left: auto; margin-right: auto; width: 80%;">
            <input type="submit" value="上传并识别" style="padding: 14px 30px; background: #4CAF50; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 16px;">
        </form>
    </div>
    '''
    return render_template('垃圾识别功能', content)


@app.route('/detect', methods=['POST'])
def detect():
    if 'file' not in request.files:
        return render_error("未选择任何图片，请重新上传", "/garbage-detect", "重新上传")

    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return render_error("图片格式不支持！仅支持PNG/JPG/JPEG/GIF格式", "/garbage-detect", "重新上传")

    try:
        # 保存临时文件
        filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{secure_filename(file.filename)}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)

        # 检查图片大小
        if not check_image_size(file_path):
            os.remove(file_path)
            return render_error("图片过大，请选择小于2MB的图片", "/garbage-detect", "重新上传")

        # 调用AI模型分析
        result, error = analyze_image(file_path, is_base64=False)
        os.remove(file_path)  # 删除临时文件

        if error:
            return render_error(error, "/garbage-detect", "重新上传")

        # 将结果存入session
        session['detection_results'] = [{
            "item": result["object"],
            "type": result["garbage_type"],
            "description": result["description"],
            "typeClass": result["typeClass"]
        }]
        return redirect(url_for('detect_result'))

    except Exception as e:
        return render_error(f"识别失败：{str(e)}", "/garbage-detect", "重新上传")


@app.route('/detect/result')
def detect_result():
    detection_results = session.get('detection_results', [])
    if not detection_results:
        return render_error("未获取到识别结果，请重新上传图片", "/garbage-detect", "重新上传")

    result = detection_results[0]
    type_color = {
        "可回收物": "#4CAF50",
        "厨余垃圾": "#FFC107",
        "有害垃圾": "#d32f2f",
        "其他垃圾": "#9E9E9E"
    }.get(result['type'], "#9E9E9E")

    content = f'''
    <div style="margin: 30px 0;">
        <h2 style="color: #444; border-left: 4px solid #4CAF50; padding-left: 10px;">识别结果：</h2>
        <div style="border: 1px solid #eee; padding: 20px; margin: 15px 0; border-radius: 8px; background: white; box-shadow: 0 2px 4px rgba(0,0,0,0.05);">
            <p style="margin: 0 0 8px 0; font-size: 15px;"><strong>识别物品：</strong>{result['item']}</p>
            <p style="margin: 0 0 8px 0; font-size: 15px;">
                <strong>垃圾类型：</strong>
                <span style="color: white; background: {type_color}; padding: 2px 8px; border-radius: 3px;">{result['type']}</span>
            </p>
            <p style="margin: 0; font-size: 15px;"><strong>投放说明：</strong>{result['description']}</p>
        </div>
    </div>
    '''
    return render_template('垃圾分类识别结果', content)


# 3. 新闻资讯功能
@app.route('/news')
def news_list_page():
    try:
        news_list = News.query.order_by(News.create_time.desc()).all()

        if not news_list:
            content = '''
            <div style="text-align: center; padding: 40px; border: 1px dashed #ccc; border-radius: 8px; background: #f9f9f9;">
                <p style="font-size: 16px; color: #666;">暂无新闻数据，敬请期待～</p>
            </div>
            '''
            return render_template('新闻资讯', content)

        news_html = ''
        for news in news_list:
            cover_img = news.cover_img if news.cover_img else "https://via.placeholder.com/800x300?text=新闻封面"
            news_html += f'''
            <a href="{news.web_url}" target="_blank" style="text-decoration: none; color: inherit;">
                <div style="border: 1px solid #eee; border-radius: 8px; overflow: hidden; margin: 20px 0; cursor: pointer; transition: box-shadow 0.3s; background: white;">
                    <img src="{cover_img}" style="width: 100%; height: 200px; object-fit: cover;">
                    <div style="padding: 20px;">
                        <h3 style="color: #333; margin: 0 0 10px 0; font-size: 18px;">{news.title}</h3>
                        <p style="color: #666; margin: 0 0 15px 0; line-height: 1.6; font-size: 15px;">{news.summary if news.summary else '点击查看完整新闻内容'}</p>
                        <p style="color: #999; font-size: 14px; margin: 0;">发布时间：{news.create_time.strftime("%Y-%m-%d %H:%M:%S")}</p>
                    </div>
                </div>
            </a>
            '''

        return render_template('新闻资讯', news_html)

    except Exception as e:
        return render_error(f"加载新闻失败：{str(e)}", "/news", "重新加载")


# 4. 垃圾分类测试功能
@app.route('/test/start')
def test_start():
    """初始化测试"""
    try:
        questions = TestQuestion.query.order_by(TestQuestion.id.asc()).all()
        if not questions:
            return render_template('垃圾分类测试题', '暂无测试题数据，敬请期待～')

        # 初始化答题状态
        question_ids = [q.id for q in questions]
        session['test_state'] = {
            'question_ids': question_ids,
            'current_index': 0,
            'correct_count': 0,
            'total_count': len(question_ids)
        }

        return redirect(url_for('test_question'))

    except Exception as e:
        return render_error(f"测试初始化失败：{str(e)}", "/test/start", "重新开始")


@app.route('/test/question')
def test_question():
    try:
        test_state = session.get('test_state')
        if not test_state:
            return redirect(url_for('test_start'))

        current_index = test_state['current_index']
        question_ids = test_state['question_ids']

        if current_index >= len(question_ids):
            return redirect(url_for('test_result'))

        question_id = question_ids[current_index]
        question = TestQuestion.query.get(question_id)
        if not question:
            return redirect(url_for('test_next'))

        # 生成题目页面
        options_html = ''
        for opt_idx, option in enumerate(question.options):
            options_html += f'''
            <label style="display: block; margin: 10px 0;">
                <input type="radio" name="selected_option" value="{opt_idx}" required style="margin-right: 10px;">
                {chr(65 + opt_idx)}. {option}
            </label>
            '''

        content = f'''
        <div style="margin: 10px 0; text-align: right; color: #666;">
            第 {current_index + 1}/{test_state['total_count']} 题
        </div>
        <form id="testForm" action="/test/submit" method="post" style="margin: 30px 0;">
            <input type="hidden" name="question_id" value="{question_id}">
            <div style="border: 1px solid #eee; border-radius: 8px; padding: 20px; margin-bottom: 20px; background: white;">
                <p style="font-weight: bold; margin-top: 0; color: #333;">{question.title}</p>
                <div style="margin-left: 20px;">{options_html}</div>
            </div>
            <div style="text-align: center; margin-top: 30px;">
                <button type="submit" style="padding: 14px 30px; background: #FF9800; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 16px;">
                    提交答案
                </button>
            </div>
        </form>
        '''
        return render_template('垃圾分类测试题', content)

    except Exception as e:
        return render_error(f"加载题目失败：{str(e)}", "/test/question", "重新加载")


@app.route('/test/submit', methods=['POST'])
def test_submit():
    try:
        test_state = session.get('test_state')
        if not test_state:
            return redirect(url_for('test_start'))

        question_id = request.form.get('question_id')
        selected_option = request.form.get('selected_option')

        if not question_id or selected_option is None:
            return render_error("请选择一个答案后再提交", "/test/question", "返回答题")

        question = TestQuestion.query.get(question_id)
        if not question:
            return redirect(url_for('test_next'))

        is_correct = int(selected_option) == question.correct_index

        # 更新答题状态
        if is_correct:
            test_state['correct_count'] += 1
        session['test_state'] = test_state

        # 准备反馈数据
        current_index = test_state['current_index']
        total_num = test_state['total_count']
        has_next = current_index + 1 < total_num

        # 结果样式
        if is_correct:
            result_text = "回答正确！"
            result_style = "background: #e8f5e9; color: #2e7d32;"
        else:
            result_text = "回答错误"
            result_style = "background: #ffebee; color: #c62828;"

        # 下一题按钮
        next_button = f'''
        <a href="/test/next" style="padding: 14px 30px; background: #2196F3; color: white; text-decoration: none; border-radius: 6px; font-size: 16px;">
            下一题
        </a>
        ''' if has_next else f'''
        <a href="/test/result" style="padding: 14px 30px; background: #4CAF50; color: white; text-decoration: none; border-radius: 6px; font-size: 16px;">
            查看测试结果
        </a>
        '''

        content = f'''
        <div style="margin: 10px 0; text-align: right; color: #666;">
            第 {current_index + 1}/{total_num} 题
        </div>
        <div style="border: 1px solid #eee; border-radius: 8px; padding: 20px; margin: 30px 0; background: white;">
            <p style="font-weight: bold; margin-top: 0; color: #333;">{question.title}</p>

            <div style="margin: 20px 0; padding: 15px; border-radius: 6px; {result_style} font-size: 16px;">
                <strong>{result_text}</strong>
            </div>

            <div style="margin: 20px 0;">
                <p style="margin: 0 0 10px 0; font-weight: bold;">你的答案：</p>
                <p style="margin: 0; padding: 8px; border: 1px solid #ddd; border-radius: 4px;">
                    {question.options[int(selected_option)]}
                </p>
            </div>

            <div style="margin: 20px 0;">
                <p style="margin: 0 0 10px 0; font-weight: bold;">正确答案：</p>
                <p style="margin: 0; padding: 8px; border: 1px solid #4CAF50; border-radius: 4px; background: #f1f8e9;">
                    {question.options[question.correct_index]}
                </p>
            </div>

            <div style="margin: 20px 0; padding: 15px; background: #f5f5f5; border-radius: 6px;">
                <p style="margin: 0 0 10px 0; font-weight: bold;">答案说明：</p>
                <p style="margin: 0; color: #555;">{question.explanation or "暂无详细说明"}</p>
            </div>
        </div>

        <div style="text-align: center; margin: 30px 0;">
            {next_button}
        </div>
        '''
        return render_template('答案反馈', content)

    except Exception as e:
        return render_error(f"提交失败：{str(e)}", "/test/question", "返回重新答题")


@app.route('/test/next')
def test_next():
    test_state = session.get('test_state')
    if not test_state:
        return redirect(url_for('test_start'))

    test_state['current_index'] += 1
    session['test_state'] = test_state
    return redirect(url_for('test_question'))


@app.route('/test/result')
def test_result():
    try:
        test_state = session.get('test_state')
        if not test_state:
            return redirect(url_for('test_start'))

        total = test_state['total_count']
        correct = test_state['correct_count']
        score_percent = int(correct / total * 100) if total > 0 else 0

        # 清除答题状态
        session.pop('test_state', None)

        # 鼓励信息
        if score_percent == 100:
            encouragement = '<div style="text-align: center; padding: 30px; margin: 30px 0; border-radius: 8px; background: #e8f5e9; color: #2e7d32;"><p style="font-size: 18px; margin: 0;">恭喜！全部答对了，太棒了！</p></div>'
        elif score_percent >= 80:
            encouragement = '<div style="text-align: center; padding: 30px; margin: 30px 0; border-radius: 8px; background: #e3f2fd; color: #1565c0;"><p style="font-size: 18px; margin: 0;">很不错！继续加油哦~</p></div>'
        elif score_percent >= 60:
            encouragement = '<div style="text-align: center; padding: 30px; margin: 30px 0; border-radius: 8px; background: #fff8e1; color: #ff8f00;"><p style="font-size: 18px; margin: 0;">刚好及格，再努力一下就能更棒！</p></div>'
        else:
            encouragement = '<div style="text-align: center; padding: 30px; margin: 30px 0; border-radius: 8px; background: #ffebee; color: #c62828;"><p style="font-size: 18px; margin: 0;">继续努力，多练习一定能进步！</p></div>'

        content = f'''
        <div style="text-align: center; padding: 30px; border-radius: 8px; background: #f5f5f5; margin: 30px 0;">
            <p style="font-size: 20px; margin: 10px 0;">总题数：{total} 题</p>
            <p style="font-size: 20px; margin: 10px 0;">答对：{correct} 题</p>
            <p style="font-size: 20px; margin: 10px 0;">得分：{score_percent} 分</p>
        </div>
        {encouragement}
        '''
        return render_template('测试结果', content)

    except Exception as e:
        return render_error(f"加载结果失败：{str(e)}", "/test/start", "重新测试")


# 5. 管理员功能
@app.route('/admin')
def admin_home():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login', next='/admin'))

    content = '''
    <div style="display: flex; gap: 30px; justify-content: center; flex-wrap: wrap;">
        <a href="/admin/news" style="min-width: 250px; padding: 30px 0; background: #2196F3; color: white; text-decoration: none; border-radius: 8px; font-size: 22px; text-align: center; transition: transform 0.3s;">
            新闻管理
        </a>
        <a href="/admin/test/questions" style="min-width: 250px; padding: 30px 0; background: #FF9800; color: white; text-decoration: none; border-radius: 8px; font-size: 22px; text-align: center; transition: transform 0.3s;">
            测试题目管理
        </a>
    </div>
    <div style="text-align: center; margin-top: 50px;">
        <a href="/admin/logout" style="padding: 10px 20px; background: #f44336; color: white; text-decoration: none; border-radius: 5px;">退出登录</a>
        <a href="/" style="margin-left: 15px; padding: 10px 20px; background: #333; color: white; text-decoration: none; border-radius: 5px;">返回首页</a>
    </div>
    '''
    return render_template('管理员中心', content, 'simple')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == 'root' and password == '123456':
            session['admin_logged_in'] = True
            next_page = request.args.get('next', '/admin')
            return redirect(next_page)
        else:
            error_content = '''
            <div style="padding: 30px; border: 1px solid #f44336; border-radius: 8px; background: #fef2f2; margin-bottom: 20px;">
                <p style="color: #d32f2f; text-align: center; margin: 0;">账号或密码错误！请重新输入</p>
            </div>
            '''

    login_form = '''
    <form method="post" style="background: #f9f9f9; padding: 30px; border-radius: 8px;">
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">账号：</label>
            <input type="text" name="username" placeholder="请输入管理员账号" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-bottom: 30px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">密码：</label>
            <input type="password" name="password" placeholder="请输入管理员密码" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <button type="submit" style="width: 100%; padding: 12px; background: #2196F3; color: white; border: none; border-radius: 5px; font-size: 16px; cursor: pointer;">登录</button>
    </form>
    <div style="text-align: center; margin-top: 10px;">
        <a href="/news" style="color: #666; text-decoration: none;">返回新闻列表</a> | 
        <a href="/" style="color: #666; text-decoration: none;">返回首页</a>
    </div>
    '''

    content = (error_content if request.method == 'POST' and 'error_content' in locals() else '') + login_form
    return render_template('管理员登录', content, 'simple')


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return render_template('登出成功', '已成功登出', 'simple')


# 5.1 新闻管理
@app.route('/admin/news')
@admin_required
def admin_news_list():
    try:
        news_list = News.query.order_by(News.create_time.desc()).all()

        table_rows = ''
        if not news_list:
            table_rows = '<tr><td colspan="4" style="text-align: center; padding: 50px; color: #999;">暂无新闻数据，点击"新增新闻"添加</td></tr>'
        else:
            for idx, news in enumerate(news_list):
                table_rows += f'''
                <tr>
                    <td>{idx + 1}</td>
                    <td>{news.title}</td>
                    <td>{news.create_time.strftime("%Y-%m-%d %H:%M:%S")}</td>
                    <td>
                        <a href="/admin/news/edit/{news.id}" style="color: #2196F3; text-decoration: none; margin-right: 10px;">编辑</a>
                        <a href="/admin/news/delete/{news.id}" style="color: #d32f2f; text-decoration: none;" onclick="return confirm('确定要删除这条新闻吗？删除后不可恢复！')">删除</a>
                    </td>
                </tr>
                '''

        content = f'''
        <div style="margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center;">
            <a href="/admin/news/add" style="padding: 10px 20px; background: #4CAF50; color: white; text-decoration: none; border-radius: 5px;">+ 新增新闻</a>
        </div>
        <table style="width: 100%; border-collapse: collapse;">
            <tr>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">序号</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">标题</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">发布时间</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">操作</th>
            </tr>
            {table_rows}
        </table>
        <div style="text-align: center; margin-top: 30px;">
            <a href="/news" style="padding: 10px 20px; background: #999; color: white; text-decoration: none; border-radius: 5px;">查看用户端新闻</a>
        </div>
        '''
        return render_template('管理员 - 新闻管理', content, 'admin')

    except Exception as e:
        return render_error(f"加载失败：{str(e)}", "/admin/news")


# 新闻管理的增删改查路由
@app.route('/admin/news/add', methods=['GET', 'POST'])
@admin_required
def admin_add_news():
    if request.method == 'POST':
        title = request.form.get('title')
        summary = request.form.get('summary')
        cover_img = request.form.get('cover_img')
        web_url = request.form.get('web_url')

        if not title or not web_url:
            return render_error("标题和网页URL不能为空！", "/admin/news/add", "返回重新填写")

        new_news = News(title=title, summary=summary, cover_img=cover_img, web_url=web_url)
        db.session.add(new_news)
        db.session.commit()
        return redirect('/admin/news')

    form_html = '''
    <form method="post">
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">新闻标题（必填）：</label>
            <input type="text" name="title" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">新闻摘要（可选）：</label>
            <textarea name="summary" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; height: 100px; resize: vertical;"></textarea>
        </div>
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">封面图URL（可选）：</label>
            <input type="text" name="cover_img" placeholder="例如：https://xxx.com/img.jpg" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">新闻网页URL（必填）：</label>
            <input type="url" name="web_url" required placeholder="例如：https://xxx.com/news.html" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-top: 30px;">
            <button type="submit" style="padding: 12px 24px; background: #4CAF50; color: white; border: none; border-radius: 5px; font-size: 16px; cursor: pointer;">提交新增</button>
        </div>
    </form>
    '''
    return render_template('新增新闻', form_html, 'admin')


@app.route('/admin/news/edit/<int:news_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_news(news_id):
    news = News.query.get(news_id)
    if not news:
        return render_error("该新闻不存在或已删除！", "/admin/news", "返回管理列表")

    if request.method == 'POST':
        title = request.form.get('title')
        summary = request.form.get('summary')
        cover_img = request.form.get('cover_img')
        web_url = request.form.get('web_url')

        if not title or not web_url:
            return render_error("标题和网页URL不能为空！", f"/admin/news/edit/{news_id}", "返回重新填写")

        news.title = title
        news.summary = summary
        news.cover_img = cover_img
        news.web_url = web_url
        db.session.commit()
        return redirect('/admin/news')

    form_html = f'''
    <form method="post">
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">新闻标题（必填）：</label>
            <input type="text" name="title" value="{news.title}" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">新闻摘要（可选）：</label>
            <textarea name="summary" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; height: 100px; resize: vertical;">{news.summary or ''}</textarea>
        </div>
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">封面图URL（可选）：</label>
            <input type="text" name="cover_img" value="{news.cover_img or ''}" placeholder="例如：https://xxx.com/img.jpg" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-bottom: 20px;">
            <label style="display: block; margin-bottom: 8px; font-weight: 600;">新闻网页URL（必填）：</label>
            <input type="url" name="web_url" value="{news.web_url}" required placeholder="例如：https://xxx.com/news.html" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin-top: 30px;">
            <button type="submit" style="padding: 12px 24px; background: #2196F3; color: white; border: none; border-radius: 5px; font-size: 16px; cursor: pointer;">保存修改</button>
        </div>
    </form>
    '''
    return render_template('编辑新闻', form_html, 'admin')


@app.route('/admin/news/delete/<int:news_id>')
@admin_required
def admin_delete_news(news_id):
    news = News.query.get(news_id)
    if not news:
        return render_error("该新闻不存在或已删除！", "/admin/news", "返回管理列表")

    db.session.delete(news)
    db.session.commit()
    return redirect('/admin/news')


# 5.2 测试题目管理
@app.route('/admin/test/questions')
@admin_required
def admin_test_questions():
    try:
        questions = TestQuestion.query.order_by(TestQuestion.id.asc()).all()

        table_rows = ''
        if not questions:
            table_rows = '<tr><td colspan="5" style="text-align: center; padding: 50px; color: #999;">暂无题目数据，点击"新增题目"添加</td></tr>'
        else:
            for idx, q in enumerate(questions, 1):
                options_preview = q.options[:2] + (["..."] if len(q.options) > 2 else [])
                table_rows += f'''
                <tr>
                    <td>{idx}</td>
                    <td>
                        <div style="max-width: 400px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{q.title}</div>
                        <div style="color:#666; font-size:14px;">选项：{', '.join(options_preview)}</div>
                    </td>
                    <td>{q.category}</td>
                    <td>{q.difficulty}</td>
                    <td>
                        <a href="/admin/test/questions/edit/{q.id}" style="color: #2196F3; text-decoration: none; margin-right: 10px;">编辑</a>
                        <a href="/admin/test/questions/delete/{q.id}" style="color: #d32f2f; text-decoration: none;" onclick="return confirm('确定删除该题目吗？')">删除</a>
                    </td>
                </tr>
                '''

        content = f'''
        <div style="margin: 20px 0; display: flex; justify-content: space-between;">
            <a href="/admin/test/questions/add" style="padding: 10px 20px; background: #4CAF50; color: white; text-decoration: none; border-radius: 5px;">+ 新增题目</a>
        </div>
        <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
            <tr>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">序号</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">题目</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">分类</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">难度</th>
                <th style="padding: 12px; text-align: left; border-bottom: 1px solid #eee; background: #f5f5f5;">操作</th>
            </tr>
            {table_rows}
        </table>
        <div style="text-align:center; margin-top:30px;">
            <a href="/test/start" style="padding: 10px 20px; background: #999; color: white; text-decoration: none; border-radius: 5px;">查看用户端测试</a>
        </div>
        '''
        return render_template('管理员 - 测试题目管理', content, 'admin')

    except Exception as e:
        return render_error(f"加载失败：{str(e)}", "/admin/test/questions")


# 测试题目管理的增删改查路由
@app.route('/admin/test/questions/add', methods=['GET', 'POST'])
@admin_required
def admin_add_test_question():
    if request.method == 'POST':
        title = request.form.get('title')
        options_str = request.form.get('options')
        correct_index = request.form.get('correct_index')
        category = request.form.get('category')
        difficulty = request.form.get('difficulty', 'easy')
        explanation = request.form.get('explanation')

        if not all([title, options_str, correct_index]):
            return render_error("题目、选项、正确答案索引为必填项！", "/admin/test/questions/add", "返回重新填写")

        try:
            options = [opt.strip() for opt in options_str.split(',') if opt.strip()]
            if len(options) < 2:
                raise Exception("选项至少需要2个（用逗号分隔）")

            correct_index = int(correct_index)
            if correct_index < 0 or correct_index >= len(options):
                raise Exception(f"正确答案索引必须在0~{len(options) - 1}之间")

            new_question = TestQuestion(
                title=title, options=options, correct_index=correct_index,
                category=category or "默认分类", difficulty=difficulty, explanation=explanation
            )
            db.session.add(new_question)
            db.session.commit()
            return redirect('/admin/test/questions')

        except Exception as e:
            return render_error(f"新增失败：{str(e)}", "/admin/test/questions/add", "返回重新填写")

    form_html = '''
    <form method="post">
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">题目内容（必填）：</label>
            <textarea name="title" rows="2" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;"></textarea>
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">选项（必填，用逗号分隔）：</label>
            <input type="text" name="options" placeholder="例如：可回收物,厨余垃圾,有害垃圾,其他垃圾" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">正确选项索引（必填，0开始）：</label>
            <input type="number" name="correct_index" min="0" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">答案备注/解释（可选）：</label>
            <textarea name="explanation" rows="3" placeholder="填写答案的相关说明、分类依据等" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;"></textarea>
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">分类：</label>
            <input type="text" name="category" placeholder="例如：垃圾分类、数学、编程" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">难度：</label>
            <select name="difficulty" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
                <option value="easy">简单</option>
                <option value="medium">中等</option>
                <option value="hard">困难</option>
            </select>
        </div>
        <div style="margin-top: 30px;">
            <button type="submit" style="padding: 10px 20px; background: #4CAF50; color: white; border: none; border-radius: 5px; cursor: pointer; margin-right:10px;">保存题目</button>
        </div>
    </form>
    '''
    return render_template('新增测试题目', form_html, 'admin')


@app.route('/admin/test/questions/edit/<int:q_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_test_question(q_id):
    question = TestQuestion.query.get(q_id)
    if not question:
        return render_error("题目不存在或已删除！", "/admin/test/questions", "返回列表")

    if request.method == 'POST':
        title = request.form.get('title')
        options_str = request.form.get('options')
        correct_index = request.form.get('correct_index')
        category = request.form.get('category')
        difficulty = request.form.get('difficulty', 'easy')
        explanation = request.form.get('explanation')

        if not all([title, options_str, correct_index]):
            return render_error("题目、选项、正确答案索引为必填项！", f"/admin/test/questions/edit/{q_id}", "返回重新填写")

        try:
            options = [opt.strip() for opt in options_str.split(',') if opt.strip()]
            if len(options) < 2:
                raise Exception("选项至少需要2个（用逗号分隔）")

            correct_index = int(correct_index)
            if correct_index < 0 or correct_index >= len(options):
                raise Exception(f"正确答案索引必须在0~{len(options) - 1}之间")

            question.title = title
            question.options = options
            question.correct_index = correct_index
            question.category = category or "默认分类"
            question.difficulty = difficulty
            question.explanation = explanation
            db.session.commit()
            return redirect('/admin/test/questions')

        except Exception as e:
            return render_error(f"修改失败：{str(e)}", f"/admin/test/questions/edit/{q_id}", "返回重新填写")

    form_html = f'''
    <form method="post">
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">题目内容（必填）：</label>
            <textarea name="title" rows="2" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">{question.title}</textarea>
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">选项（必填，用逗号分隔）：</label>
            <input type="text" name="options" value="{','.join(question.options)}" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">正确选项索引（必填，0开始）：</label>
            <input type="number" name="correct_index" min="0" value="{question.correct_index}" required style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">答案备注/解释（可选）：</label>
            <textarea name="explanation" rows="3" placeholder="填写答案的相关说明、分类依据等" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">{question.explanation or ''}</textarea>
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">分类：</label>
            <input type="text" name="category" value="{question.category}" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
        </div>
        <div style="margin: 20px 0;">
            <label style="display: block; margin-bottom: 8px; font-weight: bold;">难度：</label>
            <select name="difficulty" style="width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
                <option value="easy" {"selected" if question.difficulty == 'easy' else ""}>简单</option>
                <option value="medium" {"selected" if question.difficulty == 'medium' else ""}>中等</option>
                <option value="hard" {"selected" if question.difficulty == 'hard' else ""}>困难</option>
            </select>
        </div>
        <div style="margin-top: 30px;">
            <button type="submit" style="padding: 10px 20px; background: #2196F3; color: white; border: none; border-radius: 5px; cursor: pointer; margin-right:10px;">保存修改</button>
        </div>
    </form>
    '''
    return render_template('编辑测试题目', form_html, 'admin')


@app.route('/admin/test/questions/delete/<int:q_id>')
@admin_required
def admin_delete_test_question(q_id):
    question = TestQuestion.query.get(q_id)
    if not question:
        return render_error("题目不存在或已删除！", "/admin/test/questions", "返回列表")

    try:
        db.session.delete(question)
        db.session.commit()
        return redirect('/admin/test/questions')
    except Exception as e:
        return render_error(f"删除失败：{str(e)}", "/admin/test/questions", "返回列表")


# 6. API接口
@app.route('/api/news/list', methods=['GET'])
def get_news_list():
    try:
        news_list = News.query.order_by(News.create_time.desc()).all()
        result = []
        for news in news_list:
            result.append({
                "id": news.id,
                "title": news.title,
                "summary": news.summary,
                "cover_img": news.cover_img,
                "web_url": news.web_url,
                "create_time": news.create_time.strftime("%Y-%m-%d %H:%M:%S")
            })
        return jsonify({"status": "success", "data": result})
    except Exception as e:
        return jsonify({"status": "error", "msg": f"获取新闻列表失败：{str(e)}"}), 500


@app.route('/api/test/questions', methods=['GET'])
def get_test_questions():
    try:
        page = int(request.args.get('page', 1))
        page_size = int(request.args.get('pageSize', 10))
        category = request.args.get('category', None)
        difficulty = request.args.get('difficulty', None)

        offset = (page - 1) * page_size
        query = TestQuestion.query.order_by(TestQuestion.id.asc())

        if category:
            query = query.filter(TestQuestion.category == category)
        if difficulty:
            query = query.filter(TestQuestion.difficulty == difficulty)

        total = query.count()
        questions = query.offset(offset).limit(page_size).all()

        result = []
        for q in questions:
            result.append({
                "id": q.id,
                "title": q.title,
                "options": q.options,
                "correct_index": q.correct_index,
                "category": q.category,
                "difficulty": q.difficulty,
                "explanation": q.explanation
            })

        return jsonify({
            "status": "success",
            "data": {
                "questions": result,
                "total": total,
                "page": page,
                "pageSize": page_size,
                "hasMore": offset + page_size < total
            }
        })
    except Exception as e:
        return jsonify({"status": "error", "msg": f"获取题目失败：{str(e)}"}), 500


@app.route('/api/test/submit', methods=['POST'])
def submit_test_answers():
    try:
        data = request.get_json()
        answers = data.get('answers', [])

        if not answers or not isinstance(answers, list):
            return jsonify({"status": "error", "msg": "答案格式错误"}), 400

        score = 0
        correct_count = 0
        wrong_questions = []

        for ans in answers:
            q_id = ans.get('id')
            selected_index = ans.get('selectedIndex')

            if not q_id or selected_index is None:
                return jsonify({"status": "error", "msg": f"题目ID或选项索引缺失"}), 400

            question = TestQuestion.query.get(q_id)
            if not question:
                return jsonify({"status": "error", "msg": f"题目不存在（ID：{q_id}）"}), 404

            if selected_index == question.correct_index:
                score += 1
                correct_count += 1
            else:
                wrong_questions.append({
                    "questionId": q_id,
                    "title": question.title,
                    "yourAnswer": question.options[selected_index],
                    "correctAnswer": question.options[question.correct_index],
                    "explanation": question.explanation
                })

        return jsonify({
            "status": "success",
            "data": {
                "score": score,
                "correctCount": correct_count,
                "totalCount": len(answers),
                "wrongQuestions": wrong_questions
            }
        })
    except Exception as e:
        return jsonify({"status": "error", "msg": f"提交失败：{str(e)}"}), 500


@app.route('/api/analyze', methods=['POST'])
def analyze_via_api():
    try:
        # 支持两种传输方式
        if 'file' in request.files:
            # 方式1：文件上传
            file = request.files['file']
            if not (file and allowed_file(file.filename)):
                return jsonify({"code": 400, "message": "不支持的文件格式"})

            # 保存临时文件
            temp_path = os.path.join(
                app.config['UPLOAD_FOLDER'],
                f"temp_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
            )
            file.save(temp_path)

            # 检查文件大小
            if not check_image_size(temp_path):
                os.remove(temp_path)
                return jsonify({"code": 400, "message": "图片过大，请选择小于2MB的图片"})

            # 分析图片
            result, error = analyze_image(temp_path, is_base64=False)
            os.remove(temp_path)

        elif 'image_base64' in request.json:
            # 方式2：Base64字符串
            base64_str = request.json['image_base64']
            if not base64_str:
                return jsonify({"code": 400, "message": "缺少base64数据"})

            result, error = analyze_image(base64_str, is_base64=True)

        else:
            return jsonify({"code": 400, "message": "请上传文件或提供base64数据"})

        if error:
            return jsonify({"code": 500, "message": error})

        return jsonify({
            "code": 200,
            "status": "success",
            "best_result": {
                "item": result["object"],
                "type": result["garbage_type"],
                "typeClass": result["typeClass"],
                "description": result["description"]
            },
            "data": result
        })

    except Exception as e:
        return jsonify({"code": 500, "message": f"服务器错误：{str(e)}"})


# 启动入口
if __name__ == '__main__':
    try:
        with app.app_context():
            db.create_all()
        print("启动Flask服务...")
        app.run(host='0.0.0.0', port=5001, debug=True)
    except Exception as e:
        print(f"启动失败！错误信息：{str(e)}")
        import traceback

        traceback.print_exc()