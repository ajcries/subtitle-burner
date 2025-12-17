import os
import subprocess
import uuid
from flask import Flask, render_template, request, send_file, after_this_request

app = Flask(__name__)

# Configuration
UPLOAD_FOLDER = 'uploads'
PROCESSED_FOLDER = 'processed'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ABS_UPLOAD_FOLDER = os.path.join(BASE_DIR, UPLOAD_FOLDER)
ABS_PROCESSED_FOLDER = os.path.join(BASE_DIR, PROCESSED_FOLDER)

os.makedirs(ABS_UPLOAD_FOLDER, exist_ok=True)
os.makedirs(ABS_PROCESSED_FOLDER, exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/burn', methods=['POST'])
def burn_subtitles():
    if 'video' not in request.files or 'subtitle' not in request.files:
        return "Missing files", 400

    video = request.files['video']
    subtitle = request.files['subtitle']
    
    # Get Style Options from the form
    font_size = request.form.get('font_size', '24')
    font_color = request.form.get('font_color', 'white') # white, yellow, cyan
    bg_box = request.form.get('bg_box', 'false') # 'true' or 'false'

    # Color Mapping: FFmpeg uses &HBBGGRR (Blue-Green-Red) NOT Red-Green-Blue
    colors = {
        'white': '&HFFFFFF',
        'yellow': '&H00FFFF', # B=00 G=FF R=FF
        'green': '&H00FF00',
        'cyan': '&HFFFF00'
    }
    primary_color = colors.get(font_color, '&HFFFFFF')

    # Box Logic
    # BorderStyle=1 is normal text with outline. BorderStyle=3 is an opaque box.
    if bg_box == 'true':
        border_style = "3"
        outline = "0" # No outline needed if box is on
    else:
        border_style = "1"
        outline = "1"

    unique_id = str(uuid.uuid4())
    video_ext = os.path.splitext(video.filename)[1]
    sub_ext = os.path.splitext(subtitle.filename)[1]
    
    video_filename = f"{unique_id}_vid{video_ext}"
    subtitle_filename = f"{unique_id}_sub{sub_ext}"
    output_filename = f"{unique_id}_output.mp4"

    video.save(os.path.join(ABS_UPLOAD_FOLDER, video_filename))
    subtitle.save(os.path.join(ABS_UPLOAD_FOLDER, subtitle_filename))

    try:
        # VTT Conversion
        if subtitle_filename.lower().endswith('.vtt'):
            srt_filename = f"{unique_id}_sub.srt"
            subprocess.run(['ffmpeg', '-y', '-i', subtitle_filename, srt_filename], cwd=ABS_UPLOAD_FOLDER, check=True)
            subtitle_filename = srt_filename

        # Construct Style String
        # Alignment=2 is Bottom Center
        style_string = (
            f"FontName=Arial,FontSize={font_size},"
            f"PrimaryColour={primary_color},"
            f"BorderStyle={border_style},Outline={outline},"
            f"Alignment=2,MarginV=20"
        )

        command = [
            'ffmpeg',
            '-y', 
            '-i', video_filename,
            '-vf', f"subtitles={subtitle_filename}:force_style='{style_string}'",
            '-c:v', 'libx264',
            '-preset', 'ultrafast', 
            '-c:a', 'copy',
            os.path.join(ABS_PROCESSED_FOLDER, output_filename)
        ]

        subprocess.run(command, cwd=ABS_UPLOAD_FOLDER, check=True)

        # Cleanup
        try:
            os.remove(os.path.join(ABS_UPLOAD_FOLDER, video_filename))
            # Clean up all possible subtitle temp files
            for f in os.listdir(ABS_UPLOAD_FOLDER):
                if f.startswith(unique_id):
                    os.remove(os.path.join(ABS_UPLOAD_FOLDER, f))
        except Exception as e:
            print(f"Cleanup Error: {e}")

        output_full_path = os.path.join(ABS_PROCESSED_FOLDER, output_filename)

        @after_this_request
        def remove_file(response):
            try:
                if os.path.exists(output_full_path):
                    os.remove(output_full_path)
            except Exception:
                pass
            return response

        return send_file(output_full_path, as_attachment=True, download_name='subtitled_video.mp4')

    except subprocess.CalledProcessError as e:
        print(f"FFmpeg Error: {e}")
        return f"FFmpeg Error. Check logs.", 500
    except Exception as e:
        print(f"General Error: {e}")
        return f"An error occurred: {str(e)}", 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)