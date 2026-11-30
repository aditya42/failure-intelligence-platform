"""Local deterministic protocol stub for integration tests, not an AI model."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/embeddings":
            result={"data":[{"embedding":[1.0]+[0.0]*1535}]}
        elif self.path == "/v1/chat/completions":
            result={"choices":[{"message":{"content":json.dumps({"claims":[{"hypothesis":"Possible inventory failure","evidence_ids":["E1"]}]})}}]}
        elif self.path == "/rest/api/3/issue":
            result={"key":"MOCK-1"}
        elif self.path == "/slack":
            result={"ok":True}
        else:
            self.send_error(404)
            return
        response=json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(response)))
        self.end_headers()
        self.wfile.write(response)

ThreadingHTTPServer(("0.0.0.0",8090),Handler).serve_forever()
