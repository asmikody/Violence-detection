#!/usr/bin/env python3
"""
OpenWakeWord Demo - Optimized for USB Mic
Clean output, reduced false positives
"""

import os
import sys
import warnings

# Suppress ALSA warnings BEFORE importing pyaudio
os.environ['PYTHONWARNINGS'] = 'ignore'

# Redirect ALSA errors to null
try:
    from ctypes import *
    ERROR_HANDLER_FUNC = CFUNCTYPE(None, c_char_p, c_int, c_char_p, c_int, c_char_p)
    def py_error_handler(filename, line, function, err, fmt):
        pass
    c_error_handler = ERROR_HANDLER_FUNC(py_error_handler)
    asound = cdll.LoadLibrary('libasound.so.2')
    asound.snd_lib_error_set_handler(c_error_handler)
except:
    pass

import openwakeword
from openwakeword.model import Model
import pyaudio
import numpy as np
from datetime import datetime
import signal
import time

# Configuration
CHUNK_SIZE = 1600  # 80ms chunks at 16kHz
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
DETECTION_THRESHOLD = 0.05  # Increased from 0.5 to reduce false positives
COOLDOWN_TIME = 1.0  # Seconds to wait before detecting again (reduces repeats)
VAD_THRESHOLD = 0.3       # Silero VAD threshold (0-1); filters non-speech noise, reducing false positives
ENABLE_SPEEX = False        # Speex noise suppression; supported on x86/Arm64 Linux only

class WakeWordDemo:
    def __init__(self):
        self.running = True
        self.last_detection_time = 0
        
        # Initialize model
        print("Loading wake word model...")
        self.model = Model(
            wakeword_models=['/home/kody/wake_word_test/models/Hello_Odigo.onnx','/home/kody/wake_word_test/models/Hey_Odigo.onnx','/home/kody/wake_word_test/models/Hi_Odigo.onnx'],  # Only one model
            inference_framework='onnx',
            enable_speex_noise_suppression=ENABLE_SPEEX,  # Suppress constant background noise (Linux x86/Arm64)
            vad_threshold=VAD_THRESHOLD                   # Silero VAD gate: prediction only passes when speech is detected
        )
        print("Model loaded successfully\n")
        
        # Initialize PyAudio
        self.pa = pyaudio.PyAudio()
        self.stream = None
        
        # Setup signal handler for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
    
    def signal_handler(self, sig, frame):
        """Handle Ctrl+C gracefully"""
        print('\n\nShutting down...')
        self.running = False
    
    def find_usb_mic(self):
        """Find USB microphone device index"""
        usb_devices = []
        
        for i in range(self.pa.get_device_count()):
            info = self.pa.get_device_info_by_index(i)
            device_name = info['name'].lower()
            
            # Look for USB audio devices
            if (info['maxInputChannels'] > 0 and 
                ('usb' in device_name or 'respeaker' in device_name or 
                 'xvf' in device_name)):
                usb_devices.append({
                    'index': i,
                    'name': info['name'],
                    'channels': info['maxInputChannels'],
                    'rate': int(info['defaultSampleRate'])
                })
        
        if not usb_devices:
            print("No USB microphone found!")
            print("Available input devices:")
            for i in range(self.pa.get_device_count()):
                info = self.pa.get_device_info_by_index(i)
                if info['maxInputChannels'] > 0:
                    print(f"  [{i}] {info['name']}")
            return None
        
        # Use the first USB device found
        device = usb_devices[0]
        print(f"Using USB Microphone:")
        print(f"  Device: {device['name']}")
        print(f"  Index: {device['index']}")
        print(f"  Sample Rate: {device['rate']} Hz\n")
        
        return device['index']
    
    def start_detection(self):
        """Start wake word detection"""
        try:
            # Find USB microphone
            device_index = self.find_usb_mic()
            if device_index is None:
                print("Cannot proceed without USB microphone")
                return
            
            # Open audio stream
            print("Starting wake word detection...")
            self.stream = self.pa.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=RATE,
                input=True,
                frames_per_buffer=CHUNK_SIZE,
                input_device_index=device_index
            )
            
            print("\n" + "="*60)
            print("WAKE WORD DETECTION ACTIVE")
            print("="*60)
            print(f"Wake Word: 'Hello_Odigo', 'Hi_Odigo', 'Hey_Odigo'")
            print(f"Threshold: {DETECTION_THRESHOLD}")
            print(f"Cooldown: {COOLDOWN_TIME}s")
            print(f"VAD Threshold: {VAD_THRESHOLD}")
            print(f"Speex Noise Suppression: {ENABLE_SPEEX}")
            print("\nListening... (Press Ctrl+C to stop)")
            print("="*60 + "\n")
            
            # Main detection loop
            while self.running:
                # Read audio data
                audio_data = self.stream.read(CHUNK_SIZE, exception_on_overflow=False)
                audio_array = np.frombuffer(audio_data, dtype=np.int16)
                
                # Get prediction
                predictions = self.model.predict(audio_array)
                
                # Check for wake word detection with cooldown
                current_time = time.time()
                for wake_word, score in predictions.items():  
                    # print(f"Score -> {score}")  
                    if score >= DETECTION_THRESHOLD:
                        # Only trigger if cooldown period has passed
                        if current_time - self.last_detection_time >= COOLDOWN_TIME:
                            self.on_wake_word_detected(score)
                            self.last_detection_time = current_time
                    
        except Exception as e:
            print(f"\nError: {e}")
            import traceback
            traceback.print_exc()
            
        finally:
            self.cleanup()
    
    def on_wake_word_detected(self, confidence):
        """Callback when wake word is detected"""
        print(f"\n{'='*40}")
        print(f"WAKE WORD DETECTED!")
        print(f"Confidence: {confidence:.2f}")
        print(f"[{datetime.now()}]")
        print(f"{'='*40}\n")
        
        # ============================================
        # APPLICATION CODE HERE
        # ============================================
        # Add your activation logic:
        # - Start speech recognition
        # ============================================
    
    def cleanup(self):
        """Clean up resources"""
        print("\nCleaning up...")
        if self.stream is not None:
            self.stream.stop_stream()
            self.stream.close()
        if self.pa is not None:
            self.pa.terminate()
        print("Cleanup complete")

# Run the demo
if __name__ == "__main__":
    print("\n" + "="*60)
    print("Wake Word Detection - USB Microphone")
    print("="*60 + "\n")
    
    detector = WakeWordDemo()
    detector.start_detection()