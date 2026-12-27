"""Tables: package names that differ from the import name, and modules that are gone."""

from __future__ import annotations

# import name -> name for pip. Only pairs where the names really differ.
PACKAGE: dict[str, str] = {
    "attr": "attrs",
    "bs4": "beautifulsoup4",
    "cairosvg": "CairoSVG",
    "Crypto": "pycryptodome",
    "cv2": "opencv-python",
    "dateutil": "python-dateutil",
    "discord": "discord.py",
    "docx": "python-docx",
    "dotenv": "python-dotenv",
    "fitz": "PyMuPDF",
    "flask_cors": "Flask-Cors",
    "flask_sqlalchemy": "Flask-SQLAlchemy",
    "git": "GitPython",
    "github": "PyGithub",
    "googleapiclient": "google-api-python-client",
    "jose": "python-jose",
    "jwt": "PyJWT",
    "kafka": "kafka-python",
    "ldap": "python-ldap",
    "magic": "python-magic",
    "MySQLdb": "mysqlclient",
    "mysql": "mysql-connector-python",
    "multipart": "python-multipart",
    "nacl": "PyNaCl",
    "OpenSSL": "pyOpenSSL",
    "PIL": "Pillow",
    "pkg_resources": "setuptools<82",
    "pptx": "python-pptx",
    "psycopg2": "psycopg2-binary",
    "rest_framework": "djangorestframework",
    "corsheaders": "django-cors-headers",
    "serial": "pyserial",
    "skimage": "scikit-image",
    "sklearn": "scikit-learn",
    "slugify": "python-slugify",
    "socks": "PySocks",
    "telegram": "python-telegram-bot",
    "usb": "pyusb",
    "websocket": "websocket-client",
    "win32api": "pywin32",
    "win32com": "pywin32",
    "yaml": "PyYAML",
    "zmq": "pyzmq",
}

# module -> (first version without it, what to use instead)
REMOVED: dict[str, tuple[tuple[int, int], str]] = {
    "distutils": ((3, 12), "setuptools contains a copy: python -m pip install setuptools"),
    "imp": ((3, 12), "importlib"),
    "asynchat": ((3, 12), "asyncio"),
    "asyncore": ((3, 12), "asyncio"),
    "smtpd": ((3, 12), "the package aiosmtpd"),
    "lib2to3": ((3, 13), "an update of the package that imports it"),
}
_DEAD = {
    "aifc": "",
    "audioop": "the package audioop-lts",
    "cgi": "the package legacy-cgi, or a web framework",
    "cgitb": "the package legacy-cgi",
    "chunk": "",
    "crypt": "a password library such as argon2-cffi or bcrypt",
    "imghdr": "a package such as filetype",
    "mailcap": "",
    "msilib": "",
    "nis": "",
    "nntplib": "",
    "ossaudiodev": "",
    "pipes": "subprocess, and shlex.quote for pipes.quote",
    "sndhdr": "",
    "spwd": "",
    "sunau": "",
    "telnetlib": "a package such as telnetlib3",
    "uu": "base64 or binascii",
    "xdrlib": "",
}
REMOVED.update({name: ((3, 13), instead) for name, instead in _DEAD.items()})

# names from Python 2
PYTHON2: dict[str, str] = {
    "urllib2": "urllib.request",
    "urlparse": "urllib.parse",
    "httplib": "http.client",
    "ConfigParser": "configparser",
    "Queue": "queue",
    "StringIO": "io.StringIO",
    "cStringIO": "io.StringIO",
    "cPickle": "pickle",
    "Tkinter": "tkinter",
    "commands": "subprocess",
    "HTMLParser": "html.parser",
    "__builtin__": "builtins",
    "SocketServer": "socketserver",
    "Cookie": "http.cookies",
}

# parts of Python that need a system library or a separate system package
SYSTEM: dict[str, str] = {
    "tkinter": "Debian and Ubuntu: sudo apt install python3-tk (only for the Python of the system)",
    "_tkinter": "Debian and Ubuntu: sudo apt install python3-tk (only for the Python of the system)",
    "ensurepip": "Debian and Ubuntu: sudo apt install python3-venv",
    "_ctypes": "Python was built without libffi",
    "_sqlite3": "Python was built without SQLite",
    "_ssl": "Python was built without OpenSSL",
    "_bz2": "Python was built without bzip2",
    "_lzma": "Python was built without xz",
}
