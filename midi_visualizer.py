import sys
import json
import os
from pathlib import Path
from music21 import converter, pitch, key, duration, meter

def get_degree_label(midi_pitch, root_midi):
    diff = (midi_pitch - root_midi) % 12
    return ['1', '1#', '2', '2#', '3', '4', '4#', '5', '5#', '6', '6#', '7'][diff]

def analyze_midi_to_json(midi_path):
    path = Path(midi_path)
    if not path.exists():
        return json.dumps({"error": f"File {midi_path} not found"})

    try:
        score = converter.parse(str(path))
        
        # 1. 調の判定
        detected_key = score.analyze('key')
        if detected_key.mode == 'minor':
            detected_key = detected_key.relative
        root_name = detected_key.tonic.name
        mode = detected_key.mode
        root_midi = detected_key.tonic.midi

        # 2. テンポ (BPM) の取得
        bpm = 120.0
        try:
            mm = score.metronomeMarkBoundaries()
            if mm: bpm = float(mm[0][2].number)
        except: pass
        
        # 3. 拍子
        ts = score.recurse().getElementsByClass(meter.TimeSignature)
        time_sig = f"{ts[0].numerator}/{ts[0].denominator}" if ts else "4/4"
        numerator = ts[0].numerator if ts else 4

        # 4. ノート抽出 (全トラック対応)
        tracks = []
        for i, part in enumerate(score.parts):
            track_notes = []
            all_notes = part.flatten().notes
            for n in all_notes:
                start_sec = float(n.offset * 60.0 / bpm)
                dur_sec = float(n.duration.quarterLength * 60.0 / bpm)
                
                class_name = n.__class__.__name__
                
                if n.isChord or class_name == 'PercussionChord':
                    pitches_to_add = []
                    if class_name == 'PercussionChord':
                        for sub_note in getattr(n, 'notes', []):
                            if hasattr(sub_note, 'storedInstrument') and sub_note.storedInstrument and hasattr(sub_note.storedInstrument, 'percMapPitch'):
                                pitches_to_add.append(sub_note.storedInstrument.percMapPitch)
                    else:
                        for cn in n.pitches:
                            pitches_to_add.append(cn.midi)
                            
                    for p in pitches_to_add:
                        if p is not None:
                            track_notes.append({
                                "start": start_sec, "end": start_sec + dur_sec,
                                "pitch": p, "duration": dur_sec,
                                "degree": get_degree_label(p, root_midi)
                            })
                elif class_name == 'Unpitched':
                    p = None
                    if hasattr(n, 'storedInstrument') and n.storedInstrument and hasattr(n.storedInstrument, 'percMapPitch'):
                        p = n.storedInstrument.percMapPitch
                    if p is not None:
                        track_notes.append({
                            "start": start_sec, "end": start_sec + dur_sec,
                            "pitch": p, "duration": dur_sec,
                            "degree": get_degree_label(p, root_midi)
                        })
                elif hasattr(n, 'pitch'):
                    track_notes.append({
                        "start": start_sec, "end": start_sec + dur_sec,
                        "pitch": n.pitch.midi, "duration": dur_sec,
                        "degree": get_degree_label(n.pitch.midi, root_midi)
                    })
            
            if track_notes:
                track_notes.sort(key=lambda x: x['start'])
                has_percussion = any(el.__class__.__name__ in ['Unpitched', 'PercussionChord'] for el in all_notes)
                tracks.append({
                    "name": part.partName or f"Track {i+1}",
                    "notes": track_notes,
                    "isPercussion": has_percussion
                })

        result = {
            "title": path.name,
            "bpm": bpm,
            "key": f"{root_name} {mode}",
            "rootMidi": root_midi,
            "timeSignature": time_sig,
            "numerator": numerator,
            "tracks": tracks
        }
        return json.dumps(result)

    except Exception as e:
        return json.dumps({"error": str(e)})

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No MIDI path provided"}))
    else:
        # JSONだけを標準出力に返す
        print(analyze_midi_to_json(sys.argv[1]))
