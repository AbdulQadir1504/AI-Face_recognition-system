"""
Utility functions for face recognition and encoding
"""

import os
import cv2
import face_recognition
import numpy as np
from pathlib import Path
import pickle
from config import KNOWN_FACES_DIR, FACE_MODEL, UNKNOWN_FACE_THRESHOLD


class FaceEncoder:
    """Handles encoding of known faces from the known_faces directory"""
    
    def __init__(self):
        self.known_face_encodings = []
        self.known_face_names = []
        self.encoding_model = FACE_MODEL
        
    def load_known_faces(self):
        """Load and encode all face images in the known_faces directory"""
        faces_dir = Path(KNOWN_FACES_DIR)
        
        if not faces_dir.exists():
            print(f"Warning: '{KNOWN_FACES_DIR}' directory not found.")
            return False
        
        print(f"Loading known faces from '{KNOWN_FACES_DIR}'...")
        
        valid_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.gif'}
        image_count = 0
        loaded_count = 0
        
        for person_dir in faces_dir.iterdir():
            if not person_dir.is_dir():
                continue
                
            person_name = person_dir.name
            print(f"  Processing person: {person_name}")
            
            for image_file in person_dir.iterdir():
                if image_file.suffix.lower() not in valid_extensions:
                    continue
                
                image_count += 1
                try:
                    # Load image
                    image = face_recognition.load_image_file(str(image_file))
                    
                    # Get face encodings
                    face_encodings = face_recognition.face_encodings(
                        image, 
                        model=self.encoding_model
                    )
                    
                    if face_encodings:
                        # Use the first face found in the image
                        self.known_face_encodings.append(face_encodings[0])
                        self.known_face_names.append(person_name)
                        loaded_count += 1
                    else:
                        print(f"    Warning: No face detected in {image_file.name}")
                        
                except Exception as e:
                    print(f"    Error processing {image_file.name}: {str(e)}")
        
        print(f"Loaded {loaded_count} out of {image_count} images for {len(set(self.known_face_names))} persons")
        return len(self.known_face_encodings) > 0
    
    def recognize_face(self, face_encoding):
        """
        Recognize a face by comparing with known faces
        
        Returns:
            tuple: (name, distance, is_known)
        """
        if not self.known_face_encodings:
            return "Unknown", 1.0, False
        
        # Compare face with known faces
        distances = face_recognition.face_distance(
            self.known_face_encodings,
            face_encoding
        )
        
        if len(distances) == 0:
            return "Unknown", 1.0, False
        
        # Find best match
        best_match_index = np.argmin(distances)
        best_distance = distances[best_match_index]
        
        # Determine if it's a known face
        is_known = best_distance <= UNKNOWN_FACE_THRESHOLD
        
        if is_known:
            name = self.known_face_names[best_match_index]
            return name, best_distance, True
        else:
            return "Unknown", best_distance, False
    
    def save_encodings(self, filepath="face_encodings.pkl"):
        """Save encoded faces to a pickle file for faster loading"""
        try:
            with open(filepath, 'wb') as f:
                pickle.dump({
                    'encodings': self.known_face_encodings,
                    'names': self.known_face_names
                }, f)
            print(f"Face encodings saved to {filepath}")
            return True
        except Exception as e:
            print(f"Error saving encodings: {str(e)}")
            return False
    
    def load_encodings(self, filepath="face_encodings.pkl"):
        """Load previously encoded faces from pickle file"""
        try:
            with open(filepath, 'rb') as f:
                data = pickle.load(f)
                self.known_face_encodings = data['encodings']
                self.known_face_names = data['names']
            print(f"Face encodings loaded from {filepath}")
            return True
        except Exception as e:
            print(f"Error loading encodings: {str(e)}")
            return False


class FaceDetector:
    """Handles face detection and drawing on frames"""
    
    def __init__(self, model=FACE_MODEL):
        self.model = model
    
    def detect_faces(self, frame):
        """
        Detect faces in a frame
        
        Returns:
            list: Face locations in (top, right, bottom, left) format
        """
        # Handle BGRA frames (4 channels) by converting to BGR first
        if len(frame.shape) == 3 and frame.shape[2] == 4:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        
        # Convert BGR to RGB (OpenCV uses BGR, face_recognition uses RGB)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame = rgb_frame.astype(np.uint8)  # Ensure uint8
        
        # Detect faces
        face_locations = face_recognition.face_locations(rgb_frame, model=self.model)
        return face_locations
    
    def get_face_encodings(self, frame, face_locations):
        """Get encodings for detected faces"""
        # Handle BGRA frames (4 channels) by converting to BGR first
        if len(frame.shape) == 3 and frame.shape[2] == 4:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame = rgb_frame.astype(np.uint8)  # Ensure uint8
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
        return face_encodings
    
    @staticmethod
    def draw_box_and_label(frame, face_location, name, distance, is_known, color, show_distance=True):
        """Draw bounding box and label on frame"""
        top, right, bottom, left = face_location
        
        # Draw bounding box
        cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
        
        # Prepare label
        if is_known:
            label = f"{name}"
            if show_distance:
                label += f" ({distance:.2f})"
        else:
            label = f"UNKNOWN ({distance:.2f})"
        
        # Draw label background
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_DUPLEX, 0.6, 1)[0]
        label_y = top - 10 if top > label_size[1] + 10 else bottom + 20
        
        cv2.rectangle(
            frame,
            (left, label_y - label_size[1] - 5),
            (left + label_size[0], label_y + 5),
            color,
            cv2.FILLED
        )
        
        # Draw text
        text_color = (255, 255, 255) if not is_known else (0, 0, 0)
        cv2.putText(frame, label, (left, label_y), cv2.FONT_HERSHEY_DUPLEX, 0.6, text_color, 1)
        
        return frame


def create_known_faces_directory():
    """Create the known_faces directory structure if it doesn't exist"""
    faces_dir = Path(KNOWN_FACES_DIR)
    if not faces_dir.exists():
        faces_dir.mkdir(parents=True, exist_ok=True)
        print(f"Created '{KNOWN_FACES_DIR}' directory")
        print(f"Add subdirectories named after each person (e.g., 'known_faces/John', 'known_faces/Jane')")
        print(f"Place face images in each subdirectory")


def get_system_stats(face_encoder):
    """Get current system statistics"""
    stats = {
        'known_persons': len(set(face_encoder.known_face_names)),
        'loaded_faces': len(face_encoder.known_face_encodings),
    }
    return stats
