import os
import subprocess
import sys
from pathlib import Path

def synthesize_midi(midi_file, sf2_path, output_wav=None):
    """
    MIDIファイルをFluidSynthを使用してWAVに変換（音を付ける）します。
    """
    midi_path = Path(midi_file)
    sf2_path = Path(sf2_path)
    
    if not midi_path.exists():
        print(f"エラー: MIDIファイルが見つかりません: {midi_file}")
        return False
    
    if not sf2_path.exists():
        print(f"エラー: SoundFont (.sf2) が見つかりません: {sf2_path}")
        print("以下のサイトなどから .sf2 ファイルをダウンロードして配置してください。")
        print("例: https://musical-artifacts.com/artifacts/433 (GeneralUser GS)")
        return False

    if output_wav is None:
        output_wav = midi_path.with_suffix(".wav")
    
    print(f"\n--- 音声合成開始 ---")
    print(f"入力: {midi_path.name}")
    print(f"音源: {sf2_path.name}")
    
    # FluidSynthの実行
    # -ni : インタラクティブモード無効、GUI無効
    # -F  : ファイルに出力
    # -g  : ボリューム (1.0)
    try:
        # まずはシステムのパスにあるか確認
        cmd = ["fluidsynth", "-ni", str(sf2_path), str(midi_path), "-F", str(output_wav), "-g", "1.0"]
        
        # もしカレントディレクトリに fluidsynth.exe を置いている場合はそれを使う
        if Path("fluidsynth.exe").exists():
            cmd[0] = str(Path("fluidsynth.exe").absolute())
        
        print(f"コマンド実行中: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"成功！音声ファイルが作成されました: {output_wav}")
            return True
        else:
            print(f"FluidSynthがエラーを返しました:\n{result.stderr}")
            return False
            
    except FileNotFoundError:
        print("エラー: 'fluidsynth' が見つかりません。")
        print("1. fluidsynth-win10-x64.zip をダウンロードして解凍してください。")
        print("2. 解凍した bin フォルダの中身を、このスクリプトと同じ場所にコピーしてください。")
        return False

if __name__ == "__main__":
    # 使い方: python midi_to_audio_pro.py [MIDIパス] [SoundFontパス]
    if len(sys.argv) < 3:
        print("使い方: python midi_to_audio_pro.py [MIDIファイル] [SoundFont(.sf2)ファイル]")
        
        # サンプルとして前回の出力をデフォルトに設定
        sample_midi = "simple_midi_output/ScreenRecording_01-01-2026 16-20-34_1/vocals.mid"
        sample_sf2 = "piano.sf2"
        print(f"\n実行例: python midi_to_audio_pro.py \"{sample_midi}\" \"{sample_sf2}\"")
    else:
        synthesize_midi(sys.argv[1], sys.argv[2])
