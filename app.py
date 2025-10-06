# app.py
from flask import Flask, render_template, request, send_file, jsonify
import os
import uuid
from datetime import datetime
import logging

# 视频处理库
import cv2
from moviepy import VideoFileClip, concatenate_videoclips, TextClip, CompositeVideoClip
import tempfile

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 配置
UPLOAD_FOLDER = 'uploads'
PROCESSED_FOLDER = 'processed'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'flv', 'wmv'}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# 确保文件夹存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_font():
    """获取可用字体"""
    # 在不同系统上尝试不同的字体
    font_candidates = [
        'Arial', 'Arial-Unicode-MS', 'DejaVu-Sans', 'Liberation-Sans',
        'Helvetica', 'Times-New-Roman', 'SimHei', 'Microsoft-YaHei'
    ]
    return font_candidates[0]  # 简化处理，实际应该检测系统字体

def cleanup_old_files(folder, max_age_hours=24):
    """清理旧文件"""
    try:
        now = datetime.now()
        for filename in os.listdir(folder):
            filepath = os.path.join(folder, filename)
            if os.path.isfile(filepath):
                file_time = datetime.fromtimestamp(os.path.getctime(filepath))
                if (now - file_time).total_seconds() > max_age_hours * 3600:
                    os.remove(filepath)
                    logger.info(f"清理旧文件: {filename}")
    except Exception as e:
        logger.error(f"清理文件时出错: {e}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files:
        return jsonify({'error': '未选择文件'}), 400
    
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': '未选择文件'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': '不支持的文件格式'}), 400

    try:
        # 生成唯一文件名
        file_ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{file_ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(filepath)
        
        # 验证视频文件
        try:
            clip = VideoFileClip(filepath)
            duration = clip.duration
            clip.close()
        except Exception as e:
            os.remove(filepath)  # 删除无效文件
            return jsonify({'error': '无效的视频文件'}), 400
        
        logger.info(f"视频上传成功: {filename}, 时长: {duration:.2f}秒")
        return jsonify({
            'filename': filename, 
            'filepath': filepath,
            'duration': duration
        })
        
    except Exception as e:
        logger.error(f"上传失败: {e}")
        return jsonify({'error': '文件上传失败'}), 500

@app.route('/get_frame', methods=['POST'])
def get_frame():
    data = request.json
    video_filename = data.get('filename')
    time_sec = float(data.get('time', 0))

    if not video_filename:
        return jsonify({'error': '缺少文件名参数'}), 400

    video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
    if not os.path.exists(video_path):
        return jsonify({'error': '视频文件不存在'}), 404

    cap = None
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return jsonify({'error': '无法打开视频文件'}), 500

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 确保时间在有效范围内
        duration = total_frames / fps if fps > 0 else 0
        time_sec = max(0, min(time_sec, duration - 0.1))
        
        frame_number = int(time_sec * fps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = cap.read()

        if ret:
            # 创建临时文件
            temp_img_filename = f"frame_{uuid.uuid4().hex}.jpg"
            temp_img_path = os.path.join(app.config['PROCESSED_FOLDER'], temp_img_filename)
            cv2.imwrite(temp_img_path, frame)
            
            return jsonify({
                'image_url': f"/processed/{temp_img_filename}",
                'timestamp': time_sec
            })
        else:
            return jsonify({'error': '无法读取指定时间的帧'}), 500
            
    except Exception as e:
        logger.error(f"提取帧失败: {e}")
        return jsonify({'error': '提取帧失败'}), 500
    finally:
        if cap:
            cap.release()

@app.route('/add_subtitle', methods=['POST'])
def add_subtitle():
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求体为空或格式错误'}), 400

    video_filename = data.get('filename')
    subtitle_text = data.get('subtitle', '').strip()
    start_time = float(data.get('start_time', 0))
    end_time = float(data.get('end_time', 5))
    position = data.get('position', 'bottom')
    font_size = int(data.get('font_size', 24))

    if not video_filename:
        return jsonify({'error': '缺少文件名参数'}), 400

    if not subtitle_text:
        return jsonify({'error': '字幕内容不能为空'}), 400

    if start_time >= end_time:
        return jsonify({'error': '开始时间必须小于结束时间'}), 400

    video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
    if not os.path.exists(video_path):
        return jsonify({'error': '视频文件不存在'}), 404

    try:
        import cv2
        import numpy as np
        
        # 打开视频
        cap = cv2.VideoCapture(video_path)
        
        # 获取视频属性
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        # 验证时间范围
        if end_time > duration:
            end_time = duration
        if start_time > duration:
            return jsonify({'error': '开始时间超过视频时长'}), 400

        # 计算开始和结束帧
        start_frame = int(start_time * fps)
        end_frame = min(int(end_time * fps), total_frames - 1)
        
        # 创建输出视频
        output_filename = f"subtitled_{uuid.uuid4().hex}.mp4"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        frame_count = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            # 在指定时间范围内添加字幕
            if start_frame <= frame_count <= end_frame:
                # 设置字体属性
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = font_size / 24.0  # 基于24px的缩放
                thickness = 2
                color = (255, 255, 255)  # 白色
                outline_color = (0, 0, 0)  # 黑色描边
                
                # 获取文本大小
                text_size = cv2.getTextSize(subtitle_text, font, font_scale, thickness)[0]
                text_width, text_height = text_size
                
                # 计算文字位置
                if position == 'top':
                    text_y = text_height + 30
                elif position == 'center':
                    text_y = height // 2
                else:  # bottom
                    text_y = height - 30
                
                text_x = (width - text_width) // 2
                
                # 添加文字描边（模拟背景）
                for dx in [-2, -1, 0, 1, 2]:
                    for dy in [-2, -1, 0, 1, 2]:
                        if dx == 0 and dy == 0:
                            continue
                        cv2.putText(frame, subtitle_text, 
                                  (text_x + dx, text_y + dy), 
                                  font, font_scale, outline_color, 
                                  thickness + 1, cv2.LINE_AA)
                
                # 添加主文字
                cv2.putText(frame, subtitle_text, 
                          (text_x, text_y), 
                          font, font_scale, color, 
                          thickness, cv2.LINE_AA)
            
            # 写入帧
            out.write(frame)
            frame_count += 1
            
            if frame_count > end_frame:
                break
        
        # 释放资源
        cap.release()
        out.release()
        
        return jsonify({
            'success': True,
            'video_url': f"/processed/{output_filename}",
            'message': '字幕添加成功'
        })
        
    except Exception as e:
        logger.error(f"添加字幕失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'添加字幕失败: {str(e)}'}), 500

# app.py - 使用 OpenCV 重写 crop_video 函数
@app.route('/crop_video', methods=['POST'])
def crop_video():
    data = request.json
    video_filename = data.get('filename')
    start_time = float(data.get('start', 0))
    end_time = float(data.get('end', 10))

    if not video_filename:
        return jsonify({'error': '缺少文件名参数'}), 400

    if start_time >= end_time:
        return jsonify({'error': '开始时间不能大于等于结束时间'}), 400

    video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
    if not os.path.exists(video_path):
        return jsonify({'error': '视频文件不存在'}), 404

    try:
        import cv2
        import numpy as np
        
        # 打开视频文件
        cap = cv2.VideoCapture(video_path)
        
        # 获取视频属性
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        # 验证时间范围
        if end_time > duration:
            end_time = duration
        if start_time >= duration:
            return jsonify({'error': '开始时间超过视频时长'}), 400

        # 计算开始和结束帧
        start_frame = int(start_time * fps)
        end_frame = min(int(end_time * fps), total_frames - 1)
        
        # 设置起始帧
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        
        # 创建输出视频
        output_filename = f"cropped_{uuid.uuid4().hex}.mp4"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        # 使用 H.264 编码
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        frame_count = start_frame
        success = True
        
        print(f"开始裁剪: {start_time}s 到 {end_time}s")
        print(f"总帧数: {total_frames}, 裁剪帧范围: {start_frame} - {end_frame}")
        
        while success and frame_count <= end_frame:
            success, frame = cap.read()
            if success:
                out.write(frame)
                frame_count += 1
        
        # 释放资源
        cap.release()
        out.release()
        
        # 验证输出文件
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            # 获取输出视频的时长
            cap_out = cv2.VideoCapture(output_path)
            out_frames = int(cap_out.get(cv2.CAP_PROP_FRAME_COUNT))
            out_duration = out_frames / fps if fps > 0 else 0
            cap_out.release()
            
            print(f"裁剪完成: {output_filename}, 时长: {out_duration:.2f}秒")
            
            return jsonify({
                'success': True,
                'video_url': f"/processed/{output_filename}",
                'duration': out_duration,
                'message': f'视频裁剪成功！输出时长: {out_duration:.2f}秒'
            })
        else:
            return jsonify({'error': '裁剪后的视频文件创建失败'}), 500
            
    except Exception as e:
        logger.error(f"视频裁剪失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'裁剪失败: {str(e)}'}), 500

# app.py - 使用 OpenCV 重写 concat_videos 函数
@app.route('/concat_videos', methods=['POST'])
def concat_videos():
    data = request.json
    filenames = data.get('filenames', [])
    
    if len(filenames) < 2:
        return jsonify({'error': '至少需要两个视频进行拼接'}), 400

    try:
        import cv2
        import numpy as np
        
        # 获取第一个视频的属性作为基准
        first_video_path = os.path.join(app.config['UPLOAD_FOLDER'], filenames[0])
        if not os.path.exists(first_video_path):
            return jsonify({'error': f'文件不存在: {filenames[0]}'}), 404
        
        cap_first = cv2.VideoCapture(first_video_path)
        fps = cap_first.get(cv2.CAP_PROP_FPS)
        width = int(cap_first.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap_first.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap_first.release()
        
        # 创建输出视频
        output_filename = f"concat_{uuid.uuid4().hex}.mp4"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        total_frames = 0
        
        for filename in filenames:
            video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if not os.path.exists(video_path):
                out.release()
                if os.path.exists(output_path):
                    os.remove(output_path)
                return jsonify({'error': f'文件不存在: {filename}'}), 404
            
            cap = cv2.VideoCapture(video_path)
            
            # 检查视频尺寸是否匹配
            vid_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            vid_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            if vid_width != width or vid_height != height:
                print(f"视频 {filename} 尺寸不匹配，进行缩放: {vid_width}x{vid_height} -> {width}x{height}")
            
            success = True
            while success:
                success, frame = cap.read()
                if success:
                    # 如果尺寸不匹配，调整尺寸
                    if frame.shape[1] != width or frame.shape[0] != height:
                        frame = cv2.resize(frame, (width, height))
                    out.write(frame)
                    total_frames += 1
            
            cap.release()
        
        out.release()
        
        # 计算总时长
        total_duration = total_frames / fps if fps > 0 else 0
        
        return jsonify({
            'success': True,
            'video_url': f"/processed/{output_filename}",
            'duration': total_duration,
            'message': f'视频拼接成功！总时长: {total_duration:.2f}秒'
        })
        
    except Exception as e:
        logger.error(f"视频拼接失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'视频拼接失败: {str(e)}'}), 500

@app.route('/processed/<filename>')
def serve_processed_file(filename):
    """提供处理后的文件"""
    filepath = os.path.join(app.config['PROCESSED_FOLDER'], filename)
    if not os.path.exists(filepath):
        return jsonify({'error': '文件不存在'}), 404
    return send_file(filepath)

@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': '文件太大'}), 413

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"服务器错误: {error}")
    return jsonify({'error': '内部服务器错误'}), 500

if __name__ == '__main__':
    # 启动时清理旧文件
    cleanup_old_files(UPLOAD_FOLDER)
    cleanup_old_files(PROCESSED_FOLDER)
    
    app.run(debug=True, port=5000)