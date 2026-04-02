import json
import subprocess
import os
import re
import time

# Get the directory where the script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)

# Configuration settings
INPUT_FILE = os.path.join(PROJECT_ROOT, 'input', 'sysprompt.json')
OUTPUT_VIDEO = os.path.join(PROJECT_ROOT, 'output', 'output_video.mp4')
VOICE = "en-US-GuyNeural"

# Temporary files are created in the script directory (current working dir during execution)
AUDIO_FILE = 'full_audio.mp3'
VTT_FILE = 'full_audio.vtt' 
ASS_FILE = 'full_audio.ass'

def generate_audio_and_vtt():
    print("--- Step 1: Generating Audio & VTT ---")
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found.")
        return False

    with open(INPUT_FILE, 'r') as f:
        data = json.load(f)

    full_text = []
    for scene in data:
        text = scene.get('voice')
        if text:
            full_text.append(text)
    
    combined_text = " ".join(full_text)
    
    # edge-tts automatically names the subtitle file based on media file if --write-subtitles is passed with value
    # But usually it's --write-subtitles <filename>
    
    command = [
        "edge-tts",
        "--text", combined_text,
        "--write-media", AUDIO_FILE,
        "--write-subtitles", VTT_FILE,
        "--voice", VOICE
    ]
    
    try:
        subprocess.run(command, check=True)
        print(f"Generated {AUDIO_FILE} and {VTT_FILE}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error generating audio: {e}")
        return False

def convert_vtt_to_ass():
    print("--- Step 2: Converting VTT to Polished ASS ---")
    if not os.path.exists(VTT_FILE):
        return False
        
    with open(VTT_FILE, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    ass_content = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "WrapStyle: 1",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # Style: Segoe UI, Size 60, White Text, Black Outline, Semi-transparent Box Background, Bottom Center, Fade effect handled in events
        "Style: Default,Segoe UI,60,&H00FFFFFF,&H000000FF,&H00000000,&H60000000,-1,0,0,0,100,100,0,0,3,2,0,2,10,10,80,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]

    time_pattern = re.compile(r"(\d{2}:\d{2}:\d{2})[.,](\d{3}) --> (\d{2}:\d{2}:\d{2})[.,](\d{3})")

    current_start = None
    current_end = None
    text_buffer = []

    for line in lines:
        line = line.strip()
        if not line:
            if current_start and current_end and text_buffer:
                text = "\\N".join(text_buffer)
                formatted_text = f"{{\\fad(150,150)}}{text}" 
                start_hms, start_ms = current_start
                end_hms, end_ms = current_end
                ass_start = f"{start_hms}.{start_ms[:2]}"
                ass_end = f"{end_hms}.{end_ms[:2]}"
                ass_content.append(f"Dialogue: 0,{ass_start},{ass_end},Default,,0,0,0,,{formatted_text}")
                current_start = None
                current_end = None
                text_buffer = []
            continue

        if line.isdigit() or "WEBVTT" in line:
            continue

        match = time_pattern.match(line)
        if match:
            current_start = (match.group(1), match.group(2))
            current_end = (match.group(3), match.group(4))
        else:
            clean_line = re.sub(r'<[^>]+>', '', line)
            text_buffer.append(clean_line)

    if current_start and current_end and text_buffer:
        text = "\\N".join(text_buffer)
        formatted_text = f"{{\\fad(150,150)}}{text}"
        start_hms, start_ms = current_start
        end_hms, end_ms = current_end
        ass_content.append(f"Dialogue: 0,{start_hms}.{start_ms[:2]},{end_hms}.{end_ms[:2]},Default,,0,0,0,,{formatted_text}")

    with open(ASS_FILE, 'w', encoding='utf-8') as f:
        f.write("\n".join(ass_content))
    print(f"Converted to {ASS_FILE}")
    return True

def render_video():
    print("--- Step 3: Rendering Video with FFmpeg ---")
    if not os.path.exists(AUDIO_FILE) or not os.path.exists(ASS_FILE):
        return False
        
    command = [
        "ffmpeg",
        "-y", 
        "-f", "lavfi",
        "-i", "color=c=0x282a36:s=1920x1080:r=30",
        "-i", AUDIO_FILE,
        "-vf", f"subtitles={ASS_FILE}", 
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        "-pix_fmt", "yuv420p",
        OUTPUT_VIDEO
    ]

    try:
        subprocess.run(command, check=True)
        print(f"Successfully created {OUTPUT_VIDEO}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error creating video: {e}")
        return False

def cleanup():
    print("--- Step 4: Cleaning up temp files ---")
    files_to_remove = [AUDIO_FILE, VTT_FILE, ASS_FILE]
    for f in files_to_remove:
        if os.path.exists(f):
            try:
                os.remove(f)
                print(f"Removed {f}")
            except Exception as e:
                print(f"Could not remove {f}: {e}")

def main():
    # Change working directory to script directory so temp files are created here
    # and ffmpeg can find them easily without complex escaping
    os.chdir(SCRIPT_DIR)
    
    if generate_audio_and_vtt():
        if convert_vtt_to_ass():
            if render_video():
                cleanup()
                print("\nDONE! You can find your video here:")
                print(os.path.abspath(OUTPUT_VIDEO))

if __name__ == "__main__":
    main()
