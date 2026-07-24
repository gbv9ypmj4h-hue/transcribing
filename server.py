import http.server
import socketserver
import json
import os
import sys
import subprocess
import tempfile
import urllib.parse
import shutil
import gc

PORT = int(os.environ.get('PORT', 5000))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, 'expo_app_remote_logs.txt')

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

class StudioApiHandler(http.server.BaseHTTPRequestHandler):

    def _set_headers(self, status=200, content_type='application/json'):
        self.send_response(status)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.send_header('Content-Type', content_type)
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers(200)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/api/health':
            self._set_headers(200)
            self.wfile.write(json.dumps({'status': 'ok', 'message': 'Expo Backend Server is Running'}).encode('utf-8'))
            return
        
        if parsed.path == '/api/logs':
            self._set_headers(200, 'text/plain; charset=utf-8')
            if os.path.exists(LOG_FILE):
                with open(LOG_FILE, 'r', encoding='utf-8', errors='ignore') as f:
                    self.wfile.write(f.read().encode('utf-8'))
            else:
                self.wfile.write(b"No remote logs recorded yet.\n")
            return

        # Static files serving for output audio/score (subdirectories search supported)
        if parsed.path.startswith('/outputs/'):
            filename = parsed.path.replace('/outputs/', '')
            
            # Search recursively in BASE_DIR and audio_output
            found_path = None
            search_dirs = [os.path.join(BASE_DIR, 'audio_output'), BASE_DIR]
            for s_dir in search_dirs:
                if not os.path.exists(s_dir):
                    continue
                for root, _, files in os.walk(s_dir):
                    if filename in files:
                        found_path = os.path.join(root, filename)
                        break
                if found_path:
                    break
            
            if found_path and os.path.isfile(found_path):
                ext = os.path.splitext(found_path)[1].lower()
                mime = 'audio/mpeg' if ext == '.mp3' else ('audio/midi' if ext in ['.mid', '.midi'] else 'application/octet-stream')
                self._set_headers(200, mime)
                with open(found_path, 'rb') as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_headers(404)
                self.wfile.write(json.dumps({'error': 'File not found'}).encode('utf-8'))
                return

        self._set_headers(404)
        self.wfile.write(json.dumps({'error': 'Not found'}).encode('utf-8'))

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        content_type = self.headers.get('Content-Type', '')
        
        if parsed.path == '/api/logs':
            self.handle_receive_log()
        elif parsed.path == '/api/video-to-mp3':
            self.handle_video_to_mp3(content_type)
        elif parsed.path == '/api/separate-audio':
            self.handle_separate_audio(content_type)
        elif parsed.path == '/api/audio-to-score':
            self.handle_audio_to_score(content_type)
        elif parsed.path == '/api/midi-to-score':
            self.handle_midi_to_score(content_type)
        else:
            self._set_headers(404)
            self.wfile.write(json.dumps({'error': 'Endpoint not found'}).encode('utf-8'))

    def handle_receive_log(self):
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            log_data = json.loads(body)
            
            log_line = f"[{log_data.get('timestamp')}] [{log_data.get('level', 'INFO').upper()}] {log_data.get('message')}\n"
            if log_data.get('details'):
                log_line += f"  Details: {json.dumps(log_data.get('details'), ensure_ascii=False)}\n"
            if log_data.get('stack'):
                log_line += f"  Stack: {log_data.get('stack')}\n"
            log_line += "-" * 60 + "\n"

            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write(log_line)

            self._set_headers(200)
            self.wfile.write(json.dumps({'status': 'logged'}).encode('utf-8'))
        except Exception as e:
            self._set_headers(500)
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))

    def save_uploaded_file(self, content_type):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)

        if 'multipart/form-data' in content_type:
            try:
                boundary = content_type.split("boundary=")[1].encode('utf-8')
                parts = body.split(b'--' + boundary)
                for part in parts:
                    if b'filename="' in part:
                        header, content = part.split(b'\r\n\r\n', 1)
                        content = content.rsplit(b'\r\n', 1)[0]
                        
                        header_str = header.decode('utf-8', errors='ignore')
                        fn_start = header_str.find('filename="') + 10
                        fn_end = header_str.find('"', fn_start)
                        filename = header_str[fn_start:fn_end]
                        
                        tmp_dir = tempfile.mkdtemp()
                        file_path = os.path.join(tmp_dir, filename)
                        with open(file_path, 'wb') as f:
                            f.write(content)
                        return file_path, tmp_dir
            except Exception as e:
                print("Error parsing multipart:", e)
                return None, None
        else:
            try:
                data = json.loads(body.decode('utf-8'))
                filename = data.get('filename', 'upload.bin')
                import base64
                file_bytes = base64.b64decode(data.get('fileData', ''))
                tmp_dir = tempfile.mkdtemp()
                file_path = os.path.join(tmp_dir, filename)
                with open(file_path, 'wb') as f:
                    f.write(file_bytes)
                return file_path, tmp_dir
            except Exception as e:
                print("Error parsing json upload:", e)
                return None, None
        return None, None

    def handle_video_to_mp3(self, content_type):
        file_path, tmp_dir = self.save_uploaded_file(content_type)
        if not file_path:
            self._set_headers(400)
            self.wfile.write(json.dumps({'error': 'Invalid file upload'}).encode('utf-8'))
            return

        try:
            script_path = os.path.join(BASE_DIR, 'video_to_mp3.py')
            res = subprocess.run([sys.executable, script_path, file_path], capture_output=True, text=True)
            
            base_name, _ = os.path.splitext(file_path)
            mp3_path = base_name + '.mp3'
            
            if os.path.exists(mp3_path):
                out_dir = os.path.join(BASE_DIR, 'audio_output')
                os.makedirs(out_dir, exist_ok=True)
                target_filename = f"converted_{os.path.basename(mp3_path)}"
                target_path = os.path.join(out_dir, target_filename)
                shutil.copyfile(mp3_path, target_path)
                
                import base64
                with open(target_path, 'rb') as f:
                    b64_data = base64.b64encode(f.read()).decode('utf-8')
                
                self._set_headers(200)
                self.wfile.write(json.dumps({
                    'status': 'success',
                    'filename': target_filename,
                    'fileUrl': f'/outputs/{target_filename}',
                    'base64': b64_data
                }).encode('utf-8'))
            else:
                self._set_headers(500)
                self.wfile.write(json.dumps({'error': f'Conversion failed: {res.stderr or res.stdout}'}).encode('utf-8'))
        except Exception as e:
            self._set_headers(500)
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))
        finally:
            gc.collect()
            if tmp_dir and os.path.exists(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)

    def handle_separate_audio(self, content_type):
        file_path, tmp_dir = self.save_uploaded_file(content_type)
        if not file_path:
            self._set_headers(400)
            self.wfile.write(json.dumps({'error': 'Invalid file upload'}).encode('utf-8'))
            return

        try:
            script_path = os.path.join(BASE_DIR, 'audio_to_midi_ai.py')
            res = subprocess.run([sys.executable, script_path, file_path, 'separate'], capture_output=True, text=True)
            
            # Scan recursively for all generated MP3 files
            files = []
            search_dirs = [os.path.join(BASE_DIR, 'audio_output'), BASE_DIR]
            for s_dir in search_dirs:
                if not os.path.exists(s_dir):
                    continue
                for root, _, f_names in os.walk(s_dir):
                    for f in f_names:
                        if f.endswith('.mp3'):
                            files.append({'filename': f, 'url': f'/outputs/{f}'})

            self._set_headers(200)
            self.wfile.write(json.dumps({
                'status': 'success',
                'message': res.stdout,
                'files': files
            }).encode('utf-8'))
        except Exception as e:
            self._set_headers(500)
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))
        finally:
            gc.collect()
            if tmp_dir and os.path.exists(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)

    def handle_audio_to_score(self, content_type):
        file_path, tmp_dir = self.save_uploaded_file(content_type)
        if not file_path:
            self._set_headers(400)
            self.wfile.write(json.dumps({'error': 'Invalid file upload'}).encode('utf-8'))
            return

        try:
            ai_script = os.path.join(BASE_DIR, 'audio_to_midi_ai.py')
            subprocess.run([sys.executable, ai_script, file_path, 'midi'], capture_output=True, text=True)

            midi_dir = os.path.join(BASE_DIR, 'midi_output_ai')
            gen_midi = None
            if os.path.exists(midi_dir):
                m_files = [os.path.join(midi_dir, f) for f in os.listdir(midi_dir) if f.endswith('.mid')]
                if m_files:
                    gen_midi = max(m_files, key=os.path.getmtime)

            if gen_midi and os.path.exists(gen_midi):
                vis_script = os.path.join(BASE_DIR, 'midi_visualizer.py')
                subprocess.run([sys.executable, vis_script, gen_midi], capture_output=True, text=True)

                score_json_path = os.path.join(BASE_DIR, 'debug_score_data.json')
                if os.path.exists(score_json_path):
                    with open(score_json_path, 'r', encoding='utf-8') as sf:
                        score_data = json.load(sf)
                    
                    self._set_headers(200)
                    self.wfile.write(json.dumps({
                        'status': 'success',
                        'scoreData': score_data
                    }).encode('utf-8'))
                    return

            self._set_headers(500)
            self.wfile.write(json.dumps({'error': 'Failed to generate score data from audio'}).encode('utf-8'))
        except Exception as e:
            self._set_headers(500)
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))
        finally:
            gc.collect()
            if tmp_dir and os.path.exists(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)

    def handle_midi_to_score(self, content_type):
        file_path, tmp_dir = self.save_uploaded_file(content_type)
        if not file_path:
            self._set_headers(400)
            self.wfile.write(json.dumps({'error': 'Invalid file upload'}).encode('utf-8'))
            return

        try:
            vis_script = os.path.join(BASE_DIR, 'midi_visualizer.py')
            res = subprocess.run([sys.executable, vis_script, file_path], capture_output=True, text=True)

            score_json_path = os.path.join(BASE_DIR, 'debug_score_data.json')
            if os.path.exists(score_json_path):
                with open(score_json_path, 'r', encoding='utf-8') as sf:
                    score_data = json.load(sf)
                
                self._set_headers(200)
                self.wfile.write(json.dumps({
                    'status': 'success',
                    'scoreData': score_data
                }).encode('utf-8'))
            else:
                self._set_headers(500)
                self.wfile.write(json.dumps({'error': f'MIDI visualizer error: {res.stderr or res.stdout}'}).encode('utf-8'))
        except Exception as e:
            self._set_headers(500)
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))
        finally:
            gc.collect()
            if tmp_dir and os.path.exists(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)

def run_server():
    server = ReusableTCPServer(('0.0.0.0', PORT), StudioApiHandler)
    print(f"==================================================")
    print(f"Expo Studio Backend API Server running on port {PORT}")
    print(f"Local Health Check: http://localhost:{PORT}/api/health")
    print(f"==================================================")
    server.serve_forever()

if __name__ == '__main__':
    run_server()
