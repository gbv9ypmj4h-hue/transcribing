import os
import subprocess
import sys
from pathlib import Path

def run_pipeline(input_file):
    # static_ffmpeg のパスを追加
    base_path = Path(os.environ["APPDATA"]) / "Python" / "Python313" / "site-packages" / "static_ffmpeg" / "bin"
    ffmpeg_bin = base_path / "win32"
    
    if ffmpeg_bin.exists():
        os.environ["PATH"] = str(ffmpeg_bin) + os.pathsep + os.environ["PATH"]
        if hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(str(ffmpeg_bin))
            except:
                pass

    try:
        os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3' 
        import torchaudio
        # soundfile バックエンドを試みる
        try:
            torchaudio.set_audio_backend("soundfile")
            print("DEBUG: Set torchaudio backend to 'soundfile'", flush=True)
        except:
            print("DEBUG: Failed to set torchaudio backend to 'soundfile'", flush=True)
            
        from basic_pitch.inference import predict_and_save
    except ImportError:
        print("エラー: 必要なライブラリが不足しています。", flush=True)
        return

    input_path = Path(input_file)
    if not input_path.exists():
        print(f"エラー: ファイル {input_file} が見つかりません。", flush=True)
        return

    output_base = Path("audio_output")
    output_base.mkdir(exist_ok=True)
    
    print(f"--- 1. 音源分離を開始します ({input_path.name}) ---", flush=True)
    try:
        print("Demucs実行中... (これには数分かかります)", flush=True)
        # 環境変数を引き継いで実行
        env = os.environ.copy()
        env["TORCHAUDIO_BACKEND"] = "soundfile"
        subprocess.run([
            sys.executable, "-m", "demucs", 
            "-n", "htdemucs_6s",
            "--mp3",
            "-o", str(output_base), 
            str(input_path)
        ], check=True, env=env)
    except subprocess.CalledProcessError as e:
        print(f"Demucsの実行に失敗しました: {e}", flush=True)
        return

    separated_dir = output_base / "htdemucs_6s" / input_path.stem
    if not separated_dir.exists():
        potential_dirs = list(output_base.glob(f"**/{input_path.stem}"))
        if potential_dirs:
            separated_dir = potential_dirs[0]
        else:
            print(f"エラー: 分離されたディレクトリが見つかりませんでした。", flush=True)
            return

    print(f"分離完了: {separated_dir}", flush=True)

    print(f"\n--- 2. MIDI変換を開始します ---", flush=True)
    midi_output_dir = Path("midi_output") / input_path.stem
    midi_output_dir.mkdir(parents=True, exist_ok=True)

    found_audio = False
    for audio_file in list(separated_dir.glob("*.mp3")) + list(separated_dir.glob("*.wav")):
        found_audio = True
        print(f"変換中: {audio_file.name} ...", flush=True)
        try:
            predict_and_save(
                audio_path_list=[str(audio_file)],
                output_directory=str(midi_output_dir),
                save_midi=True,
                sonify_midi=False,
                save_model_outputs=False,
                save_notes=False
            )
        except Exception as e:
            print(f"MIDI変換中にエラーが発生しました ({audio_file.name}): {e}", flush=True)

    if not found_audio:
        print("エラー: 変換対象のオーディオファイル (.mp3 または .wav) が見つかりませんでした。", flush=True)
    else:
        print(f"\n全工程が完了しました！", flush=True)
        print(f"MIDIファイルはこちらにあります: {midi_output_dir}", flush=True)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("使い方: python audio_to_midi.py [変換したいMP3ファイルのパス]", flush=True)
    else:
        run_pipeline(sys.argv[1])
