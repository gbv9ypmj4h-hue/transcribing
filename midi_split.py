import sys
import os
import mido

def split_midi(file_path):
    try:
        # Load MIDI file
        mid = mido.MidiFile(file_path)
        base, ext = os.path.splitext(file_path)
        
        # Collect global meta messages (tempo, key signature, time signature) from Track 0
        global_meta_messages = []
        if len(mid.tracks) > 0:
            for msg in mid.tracks[0]:
                if msg.is_meta and msg.type in ['tempo', 'key_signature', 'time_signature', 'set_tempo']:
                    global_meta_messages.append(msg)

        saved_files = []
        
        # Check if type 0 (single track but potentially multiple channels)
        if mid.type == 0:
            print("INFO: Input file is Type 0 (Single Track). Splitting by MIDI channel...")
            track = mid.tracks[0]
            
            # Group messages by channel
            channel_messages = {}
            for msg in track:
                if hasattr(msg, 'channel'):
                    ch = msg.channel
                    if ch not in channel_messages:
                        channel_messages[ch] = []
                    channel_messages[ch].append(msg)
            
            # Export each channel as a separate track in a new MIDI file
            for ch, msgs in channel_messages.items():
                # Check if there are note messages for this channel
                has_notes = any(m.type in ['note_on', 'note_off'] for m in msgs)
                if not has_notes:
                    continue
                
                new_mid = mido.MidiFile(type=0)
                new_mid.ticks_per_beat = mid.ticks_per_beat
                new_track = mido.MidiTrack()
                
                # Add global metadata
                new_track.extend(global_meta_messages)
                new_track.append(mido.MetaMessage('track_name', name=f"Channel_{ch}", time=0))
                
                # Add channel messages
                # We need to maintain delta times. In mido, time is relative (delta time).
                # To extract messages while keeping correct timing, we must convert delta times to absolute ticks, 
                # filter, and convert back to delta times.
                abs_time = 0
                temp_events = []
                for m in track:
                    abs_time += m.time
                    if not hasattr(m, 'channel') and m.is_meta:
                        # Keep meta events
                        temp_events.append((abs_time, m))
                    elif hasattr(m, 'channel') and m.channel == ch:
                        temp_events.append((abs_time, m))
                
                # Sort by absolute time and convert back to delta
                temp_events.sort(key=lambda x: x[0])
                last_time = 0
                for abs_t, m in temp_events:
                    m_copy = m.copy(time=abs_t - last_time)
                    new_track.append(m_copy)
                    last_time = abs_t
                
                new_mid.tracks.append(new_track)
                out_path = f"{base}_channel_{ch}{ext}"
                new_mid.save(out_path)
                saved_files.append(out_path)
                
        else:
            # Type 1 or Type 2: Split by Track
            for i, track in enumerate(mid.tracks):
                # Check if track has notes
                has_notes = any(msg.type in ['note_on', 'note_off'] for msg in track)
                if not has_notes and i > 0:
                    continue  # Skip tracks with no notes (except Track 0 if it's metadata only)
                
                new_mid = mido.MidiFile(type=1)
                new_mid.ticks_per_beat = mid.ticks_per_beat
                
                # Create Meta Track
                meta_track = mido.MidiTrack()
                meta_track.extend(global_meta_messages)
                new_mid.tracks.append(meta_track)
                
                # Create Data Track
                track_name = f"Track_{i}"
                data_track = mido.MidiTrack()
                
                for msg in track:
                    if msg.type == 'track_name':
                        track_name = msg.name
                    # Avoid duplicate tempo/time_signature meta messages in data track
                    if not msg.is_meta or msg.type == 'track_name' or msg.type == 'instrument_name':
                        data_track.append(msg)
                
                # If this is track 0 and it actually contains notes, we append it
                if i != 0 or has_notes:
                    new_mid.tracks.append(data_track)
                    
                    # Sanitize track name for filename
                    safe_name = "".join([c if c.isalnum() or c in ['_', '-'] else '_' for c in track_name])
                    out_path = f"{base}_track_{i}_{safe_name}{ext}"
                    new_mid.save(out_path)
                    saved_files.append(out_path)
        
        if saved_files:
            print(f"SUCCESS: Split MIDI into {len(saved_files)} files:")
            for f in saved_files:
                print(f"  - {os.path.basename(f)}")
        else:
            print("ERROR: No tracks containing notes were found to split.")
            
    except Exception as e:
        print(f"ERROR: Failed to split MIDI: {str(e)}")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("ERROR: Please specify the input MIDI file path.")
    else:
        split_midi(sys.argv[1])
