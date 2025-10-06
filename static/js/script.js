// 全局变量
let currentVideoFilename = '';
let currentVideoDuration = 0;
let isDragging = false;
let frameUpdateTimeout = null;

// 初始化事件监听器
document.addEventListener('DOMContentLoaded', function() {
    // 字体大小滑块事件
    const fontSizeSlider = document.getElementById('fontSizeSlider');
    const fontSizeValue = document.getElementById('fontSizeValue');
    
    if (fontSizeSlider && fontSizeValue) {
        fontSizeSlider.addEventListener('input', function() {
            const size = this.value;
            fontSizeValue.textContent = size + 'px';
        });
    }
    
    // 进度条滑块事件
    const frameSlider = document.getElementById('frameSlider');
    const currentTime = document.getElementById('currentTime');
    
    if (frameSlider && currentTime) {
        // 滑块输入事件
        frameSlider.addEventListener('input', function() {
            const time = parseFloat(this.value);
            currentTime.textContent = time.toFixed(1) + 's';
            
            // 防抖处理，避免频繁请求
            clearTimeout(frameUpdateTimeout);
            frameUpdateTimeout = setTimeout(() => {
                if (!isDragging) {
                    getFrameAtTime(time);
                }
            }, 300);
        });
        
        // 滑块拖动开始
        frameSlider.addEventListener('mousedown', function() {
            isDragging = true;
        });
        
        // 滑块拖动结束
        frameSlider.addEventListener('mouseup', function() {
            isDragging = false;
            const time = parseFloat(this.value);
            getFrameAtTime(time);
        });
        
        // 触摸事件支持
        frameSlider.addEventListener('touchstart', function() {
            isDragging = true;
        });
        
        frameSlider.addEventListener('touchend', function() {
            isDragging = false;
            const time = parseFloat(this.value);
            getFrameAtTime(time);
        });
    }
    
    // 视频播放器时间更新时同步进度条
    const originalVideo = document.getElementById('originalVideo');
    if (originalVideo) {
        originalVideo.addEventListener('timeupdate', function() {
            if (!isDragging && frameSlider) {
                const currentTimeElement = document.getElementById('currentTime');
                const currentVideoTime = this.currentTime;
                
                frameSlider.value = currentVideoTime;
                if (currentTimeElement) {
                    currentTimeElement.textContent = currentVideoTime.toFixed(1) + 's';
                }
            }
        });
    }
});

// 上传视频
async function uploadVideo() {
    const fileInput = document.getElementById('videoUpload');
    const statusElement = document.getElementById('uploadStatus');
    
    if (!fileInput.files[0]) {
        showStatus('请选择视频文件', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('video', fileInput.files[0]);

    try {
        showStatus('上传中...', 'info');
        
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        
        if (response.ok) {
            currentVideoFilename = data.filename;
            currentVideoDuration = data.duration || 0;
            
            // 显示视频预览区域
            document.getElementById('videoPreviewArea').style.display = 'block';
            document.getElementById('noVideoMessage').style.display = 'none';
            
            // 设置视频源
            const videoElement = document.getElementById('originalVideo');
            const sourceElement = document.getElementById('videoSource');
            sourceElement.src = `/uploads/${currentVideoFilename}`;
            videoElement.load();
            
            // 配置进度条
            const slider = document.getElementById('frameSlider');
            if (slider) {
                slider.max = currentVideoDuration;
            }
            
            showStatus('视频上传成功！', 'success');
            
            // 初始获取第一帧
            setTimeout(() => getFrameAtTime(0), 500);
            
        } else {
            showStatus('上传失败: ' + data.error, 'error');
        }
    } catch (error) {
        showStatus('上传出错: ' + error.message, 'error');
    }
}

// 显示状态消息
function showStatus(message, type) {
    const statusElement = document.getElementById('uploadStatus');
    if (statusElement) {
        statusElement.textContent = message;
        statusElement.className = type;
    }
}

// 获取指定时间的帧
async function getFrameAtTime(time) {
    if (!currentVideoFilename) {
        showFrameInfo('请先上传视频', 'error');
        return;
    }

    try {
        showFrameInfo('加载中...', 'info');
        
        const response = await fetch('/get_frame', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                filename: currentVideoFilename,
                time: time
            })
        });

        const data = await response.json();
        
        if (response.ok) {
            const previewImage = document.getElementById('previewImage');
            if (previewImage) {
                previewImage.src = data.image_url;
                previewImage.style.display = 'block';
                previewImage.alt = `视频帧 - ${time.toFixed(2)}秒`;
            }
            
            showFrameInfo(`时间: ${time.toFixed(2)}秒`, 'success');
            
        } else {
            showFrameInfo('获取帧失败: ' + data.error, 'error');
        }
    } catch (error) {
        showFrameInfo('获取帧出错: ' + error.message, 'error');
    }
}

// 获取当前进度条位置的帧
function getCurrentFrame() {
    const slider = document.getElementById('frameSlider');
    if (slider) {
        const time = parseFloat(slider.value);
        getFrameAtTime(time);
    }
}

// 显示帧信息
function showFrameInfo(message, type) {
    const frameInfo = document.getElementById('frameInfo');
    if (frameInfo) {
        frameInfo.textContent = message;
        frameInfo.className = type;
    }
}

// 添加字幕函数
async function addSubtitle() {
    if (!currentVideoFilename) {
        alert('请先上传视频');
        return;
    }

    const subtitleText = document.getElementById('subtitleText').value;
    const fontSize = parseInt(document.getElementById('fontSizeSlider').value);
    const startTime = parseFloat(document.getElementById('subStartTime').value);
    const endTime = parseFloat(document.getElementById('subEndTime').value);
    const position = document.getElementById('subPosition').value;

    if (!subtitleText) {
        alert('请输入字幕文本');
        return;
    }

    if (startTime >= endTime) {
        alert('开始时间必须小于结束时间');
        return;
    }

    // 显示加载状态
    const button = document.querySelector('.subtitle-section button');
    const originalText = button.textContent;
    button.textContent = '处理中...';
    button.disabled = true;

    try {
        const response = await fetch('/add_subtitle', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                filename: currentVideoFilename,
                subtitle: subtitleText,
                font_size: fontSize,
                start_time: startTime,
                end_time: endTime,
                position: position
            })
        });

        const data = await response.json();
        
        if (response.ok) {
            if (data.success) {
                // 显示结果区域
                const resultDiv = document.getElementById('subtitleResult');
                const videoElement = document.getElementById('subtitledVideo');
                
                if (resultDiv && videoElement) {
                    // 设置视频源（添加时间戳防止缓存）
                    videoElement.src = data.video_url + '?t=' + new Date().getTime();
                    resultDiv.style.display = 'block';
                    
                    // 显示成功消息
                    showSubtitleStatus('字幕添加成功！视频已生成，请查看下方预览。', 'success');
                    
                    // 滚动到结果区域
                    resultDiv.scrollIntoView({ behavior: 'smooth' });
                }
            } else {
                showSubtitleStatus('添加字幕失败: ' + (data.error || '未知错误'), 'error');
            }
        } else {
            showSubtitleStatus('添加字幕失败: ' + (data.error || '服务器错误'), 'error');
        }
    } catch (error) {
        console.error('添加字幕错误:', error);
        showSubtitleStatus('网络错误: ' + error.message, 'error');
    } finally {
        // 恢复按钮状态
        button.textContent = originalText;
        button.disabled = false;
    }
}

// 裁剪视频函数
a// 更新裁剪视频函数
async function cropVideo() {
    if (!currentVideoFilename) {
        alert('请先上传视频');
        return;
    }

    const startTime = parseFloat(document.getElementById('cropStart').value);
    const endTime = parseFloat(document.getElementById('cropEnd').value);

    if (startTime >= endTime) {
        alert('开始时间必须小于结束时间');
        return;
    }

    const button = document.querySelector('.crop-section button');
    const originalText = button.textContent;
    button.textContent = '裁剪中...';
    button.disabled = true;

    try {
        const response = await fetch('/crop_video', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                filename: currentVideoFilename,
                start: startTime,
                end: endTime
            })
        });

        const data = await response.json();
        
        if (response.ok) {
            if (data.success) {
                const resultDiv = document.getElementById('cropResult');
                const videoElement = document.getElementById('croppedVideo');
                
                videoElement.src = data.video_url + '?t=' + new Date().getTime();
                resultDiv.style.display = 'block';
                
                // 显示更多信息
                showCropStatus(`视频裁剪成功！时长: ${data.duration.toFixed(2)}秒`, 'success');
                resultDiv.scrollIntoView({ behavior: 'smooth' });
            } else {
                showCropStatus('裁剪失败: ' + (data.error || '未知错误'), 'error');
            }
        } else {
            showCropStatus('裁剪失败: ' + (data.error || '服务器错误'), 'error');
        }
    } catch (error) {
        console.error('裁剪错误:', error);
        showCropStatus('网络错误: ' + error.message, 'error');
    } finally {
        button.textContent = originalText;
        button.disabled = false;
    }
}

// 更新拼接视频函数
async function concatVideos() {
    if (!currentVideoFilename) {
        alert('请先上传视频');
        return;
    }

    const button = document.querySelector('.concat-section button');
    const originalText = button.textContent;
    button.textContent = '拼接中...';
    button.disabled = true;

    try {
        const response = await fetch('/concat_videos', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                filenames: [currentVideoFilename, currentVideoFilename] // 示例：用同一个视频拼接两次
            })
        });

        const data = await response.json();
        
        if (response.ok) {
            if (data.success) {
                const resultDiv = document.getElementById('concatResult');
                const videoElement = document.getElementById('concatVideo');
                
                videoElement.src = data.video_url + '?t=' + new Date().getTime();
                resultDiv.style.display = 'block';
                
                showConcatStatus(`视频拼接成功！总时长: ${data.duration.toFixed(2)}秒`, 'success');
                resultDiv.scrollIntoView({ behavior: 'smooth' });
            } else {
                showConcatStatus('拼接失败: ' + (data.error || '未知错误'), 'error');
            }
        } else {
            showConcatStatus('拼接失败: ' + (data.error || '服务器错误'), 'error');
        }
    } catch (error) {
        console.error('拼接错误:', error);
        showConcatStatus('网络错误: ' + error.message, 'error');
    } finally {
        button.textContent = originalText;
        button.disabled = false;
    }
}

// 显示裁剪状态
function showCropStatus(message, type) {
    showSectionStatus('.crop-section', message, type);
}

// 显示拼接状态
function showConcatStatus(message, type) {
    showSectionStatus('.concat-section', message, type);
}

// 通用状态显示函数
function showSectionStatus(sectionSelector, message, type) {
    const existingStatus = document.querySelector(`${sectionSelector} .section-status`);
    if (existingStatus) {
        existingStatus.remove();
    }
    
    const statusDiv = document.createElement('div');
    statusDiv.className = `section-status ${type}`;
    statusDiv.textContent = message;
    statusDiv.style.cssText = `
        margin: 10px 0;
        padding: 10px;
        border-radius: 5px;
        font-weight: bold;
        ${type === 'success' ? 'background: #d4edda; color: #155724; border: 1px solid #c3e6cb;' : ''}
        ${type === 'error' ? 'background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb;' : ''}
        ${type === 'info' ? 'background: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb;' : ''}
    `;
    
    const section = document.querySelector(sectionSelector);
    if (section) {
        const button = section.querySelector('button');
        if (button && button.parentNode) {
            button.parentNode.insertBefore(statusDiv, button.nextSibling);
        }
    }
    
    if (type !== 'error') {
        setTimeout(() => {
            if (statusDiv.parentNode) {
                statusDiv.remove();
            }
        }, 5000);
    }
}

// 下载视频函数
function downloadVideo(videoElementId) {
    const videoElement = document.getElementById(videoElementId);
    if (!videoElement) {
        alert('视频元素不存在');
        return;
    }
    
    const videoUrl = videoElement.src;
    
    if (!videoUrl) {
        alert('没有可下载的视频');
        return;
    }
    
    // 创建下载链接
    const a = document.createElement('a');
    a.href = videoUrl;
    a.download = `video_${new Date().getTime()}.mp4`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

// 重置字幕表单
function resetSubtitle() {
    document.getElementById('subtitleText').value = '';
    document.getElementById('subStartTime').value = '0';
    document.getElementById('subEndTime').value = '5';
    document.getElementById('fontSizeSlider').value = '24';
    document.getElementById('fontSizeValue').textContent = '24px';
    document.getElementById('subPosition').value = 'bottom';
    
    // 隐藏结果区域
    const resultDiv = document.getElementById('subtitleResult');
    if (resultDiv) {
        resultDiv.style.display = 'none';
    }
    
    showSubtitleStatus('表单已重置，可以添加新的字幕', 'info');
}

// 显示字幕处理状态
function showSubtitleStatus(message, type) {
    // 移除现有的状态消息
    const existingStatus = document.querySelector('.subtitle-status');
    if (existingStatus) {
        existingStatus.remove();
    }
    
    // 创建新的状态消息
    const statusDiv = document.createElement('div');
    statusDiv.className = `subtitle-status ${type}`;
    statusDiv.textContent = message;
    statusDiv.style.cssText = `
        margin: 10px 0;
        padding: 10px;
        border-radius: 5px;
        font-weight: bold;
        ${type === 'success' ? 'background: #d4edda; color: #155724; border: 1px solid #c3e6cb;' : ''}
        ${type === 'error' ? 'background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb;' : ''}
        ${type === 'info' ? 'background: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb;' : ''}
    `;
    
    // 插入到按钮后面
    const button = document.querySelector('.subtitle-section button');
    if (button && button.parentNode) {
        button.parentNode.insertBefore(statusDiv, button.nextSibling);
    }
    
    // 5秒后自动消失（错误消息不自动消失）
    if (type !== 'error') {
        setTimeout(() => {
            if (statusDiv.parentNode) {
                statusDiv.remove();
            }
        }, 5000);
    }
}

// 调试信息函数
function debugVideoInfo() {
    console.log('=== 调试信息 ===');
    console.log('当前视频文件:', currentVideoFilename);
    console.log('视频时长:', currentVideoDuration);
    
    const inputs = {
        subtitleText: document.getElementById('subtitleText').value,
        fontSize: document.getElementById('fontSizeSlider').value,
        startTime: document.getElementById('subStartTime').value,
        endTime: document.getElementById('subEndTime').value,
        position: document.getElementById('subPosition').value
    };
    console.log('字幕参数:', inputs);
}