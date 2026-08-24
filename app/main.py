"""
Vortex AI Video Upscaler - Native Desktop Application Entry Point
"""

import os
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

# Add project root and app directory to sys.path
WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from app.bootstrapper import run_bootstrap
from app.gui.main_window import VortexMainWindow

def main():
    # 1. Run bootstrap check to ensure binaries and model weights are ready
    print("=" * 60)
    print("          VORTEX AI VIDEO UPSCALER (DESKTOP STUDIO)")
    print("=" * 60)
    
    bootstrap_ok = run_bootstrap()
    if not bootstrap_ok:
        print("[-] Bootstrapper encountered errors. Check output above.")
        
    # 2. Launch Native Qt Desktop GUI Application
    # Enable High DPI scaling
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
    
    app = QApplication(sys.argv)
    app.setApplicationName("Vortex AI Video Upscaler")
    app.setOrganizationName("VortexAI")
    
    window = VortexMainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
