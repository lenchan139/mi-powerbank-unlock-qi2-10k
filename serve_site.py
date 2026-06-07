#!/usr/bin/env python3
"""
Local HTTPS server for Xiaomi Powerbank configuration website.
WebHID requires HTTPS or localhost to work in browsers.

Usage:
    python3 serve_site.py [port]

Then open: http://localhost:8080
"""

import http.server
import os
import socketserver
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
SITE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")


class CORSHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SITE_DIR, **kwargs)

    def end_headers(self):
        # WebHID needs these headers
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        # Ensure JS modules load correctly
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def guess_type(self, path):
        """Ensure correct MIME types for JS modules."""
        if path.endswith(".js"):
            return "application/javascript"
        if path.endswith(".css"):
            return "text/css"
        if path.endswith(".html"):
            return "text/html"
        if path.endswith(".svg"):
            return "image/svg+xml"
        return super().guess_type(path)


if __name__ == "__main__":
    os.chdir(SITE_DIR)

    print(f"\n{'=' * 50}")
    print(f"  Xiaomi Powerbank Config Server")
    print(f"  Serving: {SITE_DIR}")
    print(f"  URL:     http://localhost:{PORT}")
    print(f"{'=' * 50}")
    print(f"\n  Open in Chrome/Edge (WebHID supported):")
    print(f"  http://localhost:{PORT}")
    print(f"\n  Steps:")
    print(f"  1. Connect powerbank via USB-C data cable")
    print(f"  2. Press button 8x to enter data mode")
    print(f"  3. Click '建立连接' to pair")
    print(f"\n  Press Ctrl+C to stop\n")

    with socketserver.TCPServer(("", PORT), CORSHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")
            sys.exit(0)
