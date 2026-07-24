from music21 import converter, midi
import sys

def analyze_midi(path):
    try:
        score = converter.parse(path)
        print(f"Analysis for: {path}")
        print(f"Duration: {score.duration.quarterLength} quarter notes")
        
        parts = score.parts
        print(f"Number of parts (tracks): {len(parts)}")
        
        for i, part in enumerate(parts):
            notes = list(part.recurse().notes)
            print(f"Part {i}: {part.partName or 'Unnamed'} - {len(notes)} notes")
            if len(notes) > 0:
                print(f"  First 5 notes: {[str(n.pitch) for n in notes[:5]]}")
        
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    analyze_midi(sys.argv[1])
