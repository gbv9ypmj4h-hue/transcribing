import sys
import os
import mido

def merge_midi(out_path, in_paths):
    try:
        if not in_paths:
            print("ERROR: No input MIDI files specified.")
            return

        merged_mid = mido.MidiFile(type=1)
        
        # Take ticks_per_beat from the first input file
        first_mid = mido.MidiFile(in_paths[0])
        merged_mid.ticks_per_beat = first_mid.ticks_per_beat
        
        # Collect global meta events (tempo, time signatures) from the first file's track 0
        meta_track = mido.MidiTrack()
        for msg in first_mid.tracks[0]:
            if msg.is_meta and msg.type in ['tempo', 'key_signature', 'time_signature', 'set_tempo']:
                meta_track.append(msg.copy(time=0)) # set meta events at start
        
        merged_mid.tracks.append(meta_track)
        
        # Process each input file
        for idx, path in enumerate(in_paths):
            if not os.path.exists(path):
                print(f"WARNING: File {path} not found. Skipping...")
                continue
                
            mid = mido.MidiFile(path)
            base_name = os.path.splitext(os.path.basename(path))[0]
            
            # Add tracks that contain notes
            for track_idx, track in enumerate(mid.tracks):
                has_notes = any(msg.type in ['note_on', 'note_off'] for msg in track)
                
                # Copy the track if it has notes, or if it's the only track in the file
                if has_notes or (len(mid.tracks) == 1):
                    new_track = mido.MidiTrack()
                    
                    # Set track name based on input file and track index
                    track_name = f"{base_name}_Trk{track_idx}"
                    new_track.append(mido.MetaMessage('track_name', name=track_name, time=0))
                    
                    # Copy messages (skip global tempo/time signature meta events to avoid duplicates)
                    for msg in track:
                        if not msg.is_meta or msg.type in ['track_name', 'instrument_name', 'midi_port']:
                            new_track.append(msg)
                            
                    merged_mid.tracks.append(new_track)
                    
        # Save merged file
        merged_mid.save(out_path)
        print(f"SUCCESS: Merged {len(in_paths)} MIDI files into:")
        print(f"  - {os.path.basename(out_path)}")
        
    except Exception as e:
        print(f"ERROR: Failed to merge MIDI: {str(e)}")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("ERROR: Usage: python midi_merge.py <output_path>::<input_path1>::<input_path2>...")
    else:
        # Check if arguments are joined by '::'
        args_str = sys.argv[1]
        if '::' in args_str:
            parts = args_str.split('::')
            out_path = parts[0]
            in_paths = parts[1:]
        else:
            if len(sys.argv) < 3:
                print("ERROR: Usage: python midi_merge.py <output_path> <input_path1> <input_path2> ...")
                sys.exit(1)
            out_path = sys.argv[1]
            in_paths = sys.argv[2:]
            
        merge_midi(out_path, in_paths)
