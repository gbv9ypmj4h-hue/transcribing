import sys
import base64
import os
import tempfile
from music21 import converter

def convert_midi_data_to_xml(midi_base64):
    try:
        # Decode base64 to binary
        midi_binary = base64.b64decode(midi_base64)
        
        # Create a temporary file to load MIDI
        # music21's converter.parse works best with file paths
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mid') as tmp:
            tmp.write(midi_binary)
            tmp_path = tmp.name
            
        try:
            # Load MIDI
            score = converter.parse(tmp_path)
            
            # Convert to MusicXML
            # We use another temp file for output
            with tempfile.NamedTemporaryFile(delete=False, suffix='.xml') as out_tmp:
                out_path = out_tmp.name
            
            try:
                score.write('musicxml', out_path)
                
                with open(out_path, 'r', encoding='utf-8') as f:
                    xml_content = f.read()
                
                return xml_content
            finally:
                if os.path.exists(out_path):
                    os.remove(out_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
                
    except Exception as e:
        return f"ERROR: {str(e)}"

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python midi_to_xml.py <midi_base64>")
        sys.exit(1)
        
    midi_base64 = sys.argv[1]
    result = convert_midi_data_to_xml(midi_base64)
    
    # Use a separator to distinguish between metadata and the actual XML
    print("---XML_START---")
    print(result)
    print("---XML_END---")
