"""
picobot - A lightweight AI agent framework
"""

import warnings

# requests 2.32.x has overly strict version checks for urllib3/chardet
warnings.filterwarnings("ignore", category=DeprecationWarning, module="requests")
warnings.filterwarnings("ignore", message="urllib3.*doesn't match a supported version")

__version__ = "0.1.0"
__logo__ = "🐈"
