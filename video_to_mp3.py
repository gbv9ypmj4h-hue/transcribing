import sys
import os
import subprocess

def install_and_import_moviepy():
    try:
        # Try importing VideoFileClip using both modern (v2.x) and legacy (v1.x) structures
        try:
            from moviepy import VideoFileClip
        except ImportError:
            from moviepy.editor import VideoFileClip
        return VideoFileClip
    except ImportError:
        print("Required Python library 'moviepy' is not found.")
        print("Attempting to install 'moviepy' automatically via pip...")
        try:
            # Call pip using the currently executing python executable to target the correct environment
            subprocess.run([sys.executable, "-m", "pip", "install", "moviepy"], check=True)
            print("Successfully installed 'moviepy'!")
            
            # Try importing again using both modern (v2.x) and legacy (v1.x) structures
            try:
                from moviepy import VideoFileClip
            except ImportError:
                from moviepy.editor import VideoFileClip
            return VideoFileClip
        except Exception as e:
            print(f"Auto-install failed: {e}")
            return None

def extract_mp3(video_path):
    video_path = os.path.abspath(video_path)
    base, _ = os.path.splitext(video_path)
    output_path = base + ".mp3"
    
    print(f"Extracting audio from: {os.path.basename(video_path)} ...")
    
    # Method 1: Try ffmpeg command line directly
    try:
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", video_path, "-vn", "-ar", "44100", "-ac", "2", "-b:a", "192k", output_path],
            check=True, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE
        )
        print(f"Successfully extracted audio to: {os.path.basename(output_path)} (via ffmpeg)")
        return True
    except Exception as e:
        # ffmpeg might not be in PATH
        pass
        
    # Method 2: Try moviepy (with legacy/modern import compatibility)
    VideoFileClip = install_and_import_moviepy()
    if VideoFileClip:
        try:
            print("Processing video file using moviepy...")
            video = VideoFileClip(video_path)
            
            # In moviepy v2.x write_audiofile is on the audio subclip
            # We handle it defensively
            if hasattr(video, "audio") and video.audio:
                video.audio.write_audiofile(output_path, bitrate="192k", logger=None)
            else:
                # Fallback for older/other structures
                video.write_audiofile(output_path, bitrate="192k", logger=None)
                
            video.close()
            print(f"Successfully extracted audio to: {os.path.basename(output_path)} (via moviepy)")
            return True
        except Exception as e:
            print(f"moviepy processing failed: {e}")
            pass

    # Method 3: Try pydub
    try:
        from pydub import AudioSegment
        audio = AudioSegment.from_file(video_path)
        audio.export(output_path, format="mp3", bitrate="192k")
        print(f"Successfully extracted audio to: {os.path.basename(output_path)} (via pydub)")
        return True
    except Exception as e:
        pass
        
    print("\nError: Failed to extract audio.")
    print("Please install 'ffmpeg' on your system manually, or ensure you have internet access to allow 'pip install moviepy'.")
    return False

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Error: No video file path provided.")
        sys.exit(1)
    
    success = extract_mp3(sys.argv[1])
    sys.exit(0 if success else 1)
