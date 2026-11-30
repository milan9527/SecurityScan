"""Intentionally vulnerable, private-only synthetic verification target."""
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/search":
            body = b'<h1>Synthetic catalog</h1><form action="/search"><input name="q"><button>Search</button></form>'
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
        else:
            db = sqlite3.connect(":memory:")
            db.executescript(
                "CREATE TABLE products(id INTEGER,name TEXT,published INTEGER);"
                "INSERT INTO products VALUES(1,'public book',1),(2,'unreleased book',0);"
            )
            query = parse_qs(url.query).get("q", [""])[0]
            try:
                rows = db.execute(
                    "SELECT id,name FROM products WHERE published=1 AND name LIKE '%"
                    + query + "%'"
                ).fetchall()
                body = json.dumps({"products": rows}).encode()
                self.send_response(200)
            except sqlite3.Error as exc:
                body = json.dumps({"error": str(exc)}).encode()
                self.send_response(400)
            finally:
                db.close()
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8001), Handler).serve_forever()
