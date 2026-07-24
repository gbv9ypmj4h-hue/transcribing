import os
import subprocess
import sys
from pathlib import Path

def transcribe_drums(input_wav_path, output_midi_path, detected_bpm=120.0):
    try:
        import librosa
        import numpy as np
        import pretty_midi

        print(f"DEBUG: Starting custom drum transcription for {input_wav_path}", flush=True)
        y, sr = librosa.load(str(input_wav_path), sr=None)
        
        onset_frames = librosa.onset.onset_detect(y=y, sr=sr, backtrack=True)
        onset_times = librosa.frames_to_time(onset_frames, sr=sr)
        
        n_fft = 2048
        hop_length = 512
        stft = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop_length))
        frequencies = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
        
        idx_low = np.where((frequencies >= 20) & (frequencies <= 130))[0]
        idx_mid = np.where((frequencies >= 180) & (frequencies <= 2500))[0]
        idx_high = np.where((frequencies >= 5000) & (frequencies <= 16000))[0]
        
        pm = pretty_midi.PrettyMIDI(initial_tempo=detected_bpm)
        drum_inst = pretty_midi.Instrument(program=0, is_drum=True, name="Drums")
        
        for onset_time in onset_times:
            center_frame = int(onset_time * sr / hop_length)
            start_frame = max(0, center_frame)
            end_frame = min(stft.shape[1], center_frame + 3)
            if start_frame >= end_frame:
                continue
                
            frame_slice = stft[:, start_frame:end_frame]
            energy_low = np.mean(frame_slice[idx_low, :]) if len(idx_low) > 0 else 0
            energy_mid = np.mean(frame_slice[idx_mid, :]) if len(idx_mid) > 0 else 0
            energy_high = np.mean(frame_slice[idx_high, :]) if len(idx_high) > 0 else 0
            
            total_energy = energy_low + energy_mid + energy_high
            if total_energy < 1e-4:
                continue
                
            r_low = energy_low / total_energy
            r_mid = energy_mid / total_energy
            r_high = energy_high / total_energy
            
            if r_high > 0.5:
                pitch = 42  # Closed Hi-hat
            elif r_low > 0.45:
                pitch = 36  # Kick
            else:
                pitch = 38  # Snare
                
            velocity = int(60 + 67 * min(1.0, total_energy / 2.0))
            duration = 0.1
            start_time = onset_time
            end_time = start_time + duration
            
            note = pretty_midi.Note(
                velocity=velocity,
                pitch=pitch,
                start=start_time,
                end=end_time
            )
            drum_inst.notes.append(note)
            
        pm.instruments.append(drum_inst)
        pm.write(str(output_midi_path))
        print(f"DEBUG: Saved custom drum MIDI to {output_midi_path} with {len(drum_inst.notes)} notes (BPM: {detected_bpm})", flush=True)
    except Exception as e:
        print(f"Error in transcribe_drums: {e}", flush=True)
        raise e

def run_pipeline(input_file):
    # Add static_ffmpeg path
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
        # Suppress TensorFlow warnings
        os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3' 
        import basic_pitch.inference as bpi
        
        # Load ONNX model directly
        package_root = Path(bpi.__file__).parent
        onnx_model_path = package_root / "saved_models" / "icassp_2022" / "nmp.onnx"
        
        if onnx_model_path.exists():
            print(f"DEBUG: Loading AI model via ONNX: {onnx_model_path}", flush=True)
            ai_model = bpi.Model(str(onnx_model_path))
        else:
            print("Error: AI model (nmp.onnx) not found.", flush=True)
            return

    except Exception as e:
        print(f"Error: Failed to load basic-pitch library: {e}", flush=True)
        sys.exit(1)

    mode = "all"
    onset_threshold = 0.5
    frame_threshold = 0.3
    min_note_len = 127.7
    pitch_bends = False
    demucs_shifts = 0

    if "::" in input_file:
        parts = input_file.split("::")
        input_file = parts[0]
        if len(parts) > 1:
            mode = parts[1]
        if len(parts) > 2:
            try: onset_threshold = float(parts[2])
            except: pass
        if len(parts) > 3:
            try: frame_threshold = float(parts[3])
            except: pass
        if len(parts) > 4:
            try: min_note_len = float(parts[4])
            except: pass
        if len(parts) > 5:
            pitch_bends = (parts[5].lower() == "true")
        if len(parts) > 6:
            try: demucs_shifts = int(parts[6])
            except: pass

    print(f"DEBUG Parameters - Mode: {mode}, Onset: {onset_threshold}, Frame: {frame_threshold}, Min Note Len: {min_note_len}ms, Pitch Bends: {pitch_bends}, Demucs Shifts: {demucs_shifts}", flush=True)

    # Use abspath to prevent junction point resolution (which turns 'デスクトップ' into 'fXNgbv')
    input_file_abs = os.path.abspath(input_file)
    input_path = Path(input_file_abs)
    
    # Auto-repair path if encoding mismatch occurred (typical in Node.js -> Python Windows shell argument passing)
    if not input_path.exists():
        try:
            # Try converting UTF-8 interpretation back to bytes and decoding as Shift_JIS/CP932
            repaired_bytes = input_file.encode('cp932', errors='ignore')
            repaired_str = repaired_bytes.decode('utf-8', errors='ignore')
            repaired_path = Path(os.path.abspath(repaired_str))
            if repaired_path.exists():
                input_path = repaired_path
                input_file_abs = str(repaired_path)
                print(f"Path auto-repaired (CP932->UTF8): {input_file_abs}", flush=True)
        except:
            pass
            
    if not input_path.exists():
        try:
            # Try converting Latin1/UTF-8 back and forth
            repaired_bytes = input_file.encode('utf-8', errors='ignore')
            repaired_str = repaired_bytes.decode('cp932', errors='ignore')
            repaired_path = Path(os.path.abspath(repaired_str))
            if repaired_path.exists():
                input_path = repaired_path
                input_file_abs = str(repaired_path)
                print(f"Path auto-repaired (UTF8->CP932): {input_file_abs}", flush=True)
        except:
            pass

    if not input_path.exists():
        print(f"Error: File {input_file_abs} not found.", flush=True)
        sys.exit(1)

    # Detect BPM of the audio file using librosa
    detected_bpm = 120.0
    try:
        import librosa
        print(f"Detecting BPM of audio file: {input_path.name}...", flush=True)
        y, sr = librosa.load(str(input_path), sr=None)
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        if hasattr(tempo, "__len__"):
            detected_bpm = float(tempo[0])
        else:
            detected_bpm = float(tempo)
        detected_bpm = round(detected_bpm, 1)
        if detected_bpm <= 0:
            detected_bpm = 120.0
        print(f"Auto-detected BPM: {detected_bpm}", flush=True)
    except Exception as e:
        print(f"Warning: BPM detection failed: {e}. Defaulting to 120.0", flush=True)

    output_dir = input_path.parent / f"{input_path.stem}_separated"

    # 1. Demucs Source Separation
    if mode in ["separate", "all"]:
        output_dir.mkdir(exist_ok=True)
        temp_demucs_dir = output_dir / "temp"
        
        print(f"--- 1. Starting Source Separation (Demucs) for {input_path.name} ---", flush=True)
        instruments = ["vocals", "drums", "bass", "guitar", "piano", "other"]
        already_separated = all((output_dir / f"{inst}.mp3").exists() for inst in instruments)
        
        if not already_separated:
            try:
                print("Demucs is running... (This may take a few minutes)", flush=True)
                env = os.environ.copy()
                env["TORCHAUDIO_BACKEND"] = "soundfile"
                cmd = [
                    sys.executable, "-m", "demucs", 
                    "-n", "htdemucs_6s",
                    "--mp3",
                    "-o", str(temp_demucs_dir)
                ]
                if demucs_shifts > 0:
                    cmd.extend(["--shifts", str(demucs_shifts)])
                cmd.append(str(input_path))
                
                subprocess.run(cmd, check=True, env=env)
                
                generated_dir = temp_demucs_dir / "htdemucs_6s" / input_path.stem
                if generated_dir.exists():
                    for mp3_file in generated_dir.glob("*.mp3"):
                        dest = output_dir / mp3_file.name
                        if dest.exists():
                            dest.unlink()
                        mp3_file.rename(dest)
                
                # Clean up temp
                import shutil
                shutil.rmtree(temp_demucs_dir, ignore_errors=True)
            except subprocess.CalledProcessError as e:
                print(f"Failed to execute Demucs: {e}", flush=True)
                sys.exit(1)
        else:
            print(f"Separated data already exists: {output_dir}", flush=True)
            
        # Generate left_guitar.mp3 and right_guitar.mp3 from guitar.mp3 if they don't exist
        guitar_mp3 = output_dir / "guitar.mp3"
        left_guitar = output_dir / "left_guitar.mp3"
        right_guitar = output_dir / "right_guitar.mp3"
        
        if guitar_mp3.exists() and (not left_guitar.exists() or not right_guitar.exists()):
            try:
                print("Splitting guitar.mp3 into left_guitar.mp3 and right_guitar.mp3...", flush=True)
                # Use FFmpeg to split stereo mp3 to left/right mono mp3 files
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(guitar_mp3),
                    "-filter_complex", "[0:a]pan=mono|c0=FL[left]",
                    "-map", "[left]", str(left_guitar)
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(guitar_mp3),
                    "-filter_complex", "[0:a]pan=mono|c0=FR[right]",
                    "-map", "[right]", str(right_guitar)
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print("Successfully saved left_guitar.mp3 and right_guitar.mp3.", flush=True)
            except Exception as e:
                print(f"Warning: Failed to split guitar.mp3: {e}", flush=True)
                # Fallback: Copy guitar.mp3 if splitting fails
                import shutil
                if not left_guitar.exists():
                    shutil.copy(str(guitar_mp3), str(left_guitar))
                if not right_guitar.exists():
                    shutil.copy(str(guitar_mp3), str(right_guitar))
                
        print(f"Separation complete: {output_dir}", flush=True)

    # 2. AI MIDI Conversion
    if mode in ["midi", "all"]:
        print(f"\n--- 2. Starting AI MIDI Conversion (ONNX) ---", flush=True)
        
        if mode == "midi":
            output_midi_path = input_path.parent / (input_path.stem + ".mid")
            print(f"Converting: {input_path.name} ...", flush=True)
            if input_path.name.lower() in ["drums.wav", "drums.mp3"]:
                try:
                    transcribe_drums(input_path, output_midi_path, detected_bpm)
                    if not output_midi_path.exists():
                        print(f"Error: Output MIDI file not created: {output_midi_path}", flush=True)
                        sys.exit(1)
                except Exception as e:
                    print(f"Error during drum MIDI conversion ({input_path.name}): {e}", flush=True)
                    sys.exit(1)
            else:
                try:
                    from basic_pitch.inference import predict
                    import pretty_midi
                    results = predict(
                        str(input_path), 
                        ai_model,
                        onset_threshold=onset_threshold,
                        frame_threshold=frame_threshold,
                        minimum_note_length=min_note_len,
                        multiple_pitch_bends=pitch_bends,
                        midi_tempo=detected_bpm
                    )
                    midi_data = results[1] 
                    midi_data.write(str(output_midi_path))
                    print(f"Saved: {output_midi_path} (BPM: {detected_bpm})", flush=True)
                    if not output_midi_path.exists():
                        print(f"Error: Output MIDI file not created: {output_midi_path}", flush=True)
                        sys.exit(1)
                except Exception as e:
                    print(f"Error during MIDI conversion ({input_path.name}): {e}", flush=True)
                    sys.exit(1)
        else:
            found_audio = False
            # Scan both .mp3 and .wav to support legacy files if any
            for audio_file in list(output_dir.glob("*.mp3")) + list(output_dir.glob("*.wav")):
                found_audio = True
                output_midi_path = output_dir / (audio_file.stem + ".mid")
                
                if output_midi_path.exists():
                    print(f"MIDI file already exists: {output_midi_path.name} (skipping)", flush=True)
                    continue
                    
                print(f"Converting: {audio_file.name} ...", flush=True)
                if audio_file.name.lower() in ["drums.wav", "drums.mp3"]:
                    try:
                        transcribe_drums(audio_file, output_midi_path, detected_bpm)
                        if not output_midi_path.exists():
                            print(f"Error: Output MIDI file not created: {output_midi_path}", flush=True)
                            sys.exit(1)
                    except Exception as e:
                        print(f"Error during drum MIDI conversion ({audio_file.name}): {e}", flush=True)
                        sys.exit(1)
                else:
                    try:
                        from basic_pitch.inference import predict
                        import pretty_midi
                        results = predict(
                            str(audio_file), 
                            ai_model,
                            onset_threshold=onset_threshold,
                            frame_threshold=frame_threshold,
                            minimum_note_length=min_note_len,
                            multiple_pitch_bends=pitch_bends,
                            midi_tempo=detected_bpm
                        )
                        midi_data = results[1] 
                        midi_data.write(str(output_midi_path))
                        print(f"Saved: {output_midi_path} (BPM: {detected_bpm})", flush=True)
                        if not output_midi_path.exists():
                            print(f"Error: Output MIDI file not created: {output_midi_path}", flush=True)
                            sys.exit(1)
                    except Exception as e:
                        print(f"Error during MIDI conversion ({audio_file.name}): {e}", flush=True)
                        sys.exit(1)

            if not found_audio:
                print("Error: No target audio (.mp3 or .wav) files found.", flush=True)
            else:
                print(f"\nAll processes completed successfully! Outputs are in: {output_dir}", flush=True)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python audio_to_midi_ai.py [path_to_audio_file]", flush=True)
        sys.exit(1)
    else:
        run_pipeline(sys.argv[1])
