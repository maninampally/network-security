import sys
from pathlib import Path


# Allow running this file directly (e.g. `python exception.py`) from any folder.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from networksecurity.logging import logger

class NetworkSecurityError(Exception):
    """Base exception for network security errors."""
    def __init__(self, error_message, error_details: sys):
        self.error_message = error_message
        _,_,exc_tb = error_details.exc_info()

        self.lineno = exc_tb.tb_lineno
        self.file_name = exc_tb.tb_frame.f_code.co_filename

    def __str__(self):
        return f"Error occurred in script: {self.file_name} at line number: {self.lineno} with message: {self.error_message}"
        self.file_name, self.lineno, str(self.error_message)
    
if __name__ == "__main__":
    try:
        logger.logging.info("Starting the network security module")
        a = 1 / 0
        print("This will not print")
    except Exception as e:
        raise NetworkSecurityError(e, sys)
        print(network_security_error)
    