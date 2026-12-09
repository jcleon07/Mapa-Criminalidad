"""Imitación local de la API REST de Supabase solo para las funciones RPC, sobre el PostgreSQL de prueba.

    PGHOST=... PGPORT=... PGUSER=postgres python pruebas/sql/supabase_local.py 54321

Sirve para probar de punta a punta (navegador -> API -> "Supabase" -> SQL) sin conectarse a Supabase:
    SUPABASE_URL=http://127.0.0.1:54321 SUPABASE_CLAVE_SECRETA=local python -m backend.api
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cliente_psql import ClientePsql  # noqa: E402

CLIENTE = ClientePsql()


class Rpc(BaseHTTPRequestHandler):
    def log_message(self, formato, *args):
        sys.stderr.write("supabase_local: %s\n" % (formato % args))

    def do_POST(self):
        if not self.headers.get("apikey"):
            self.send_error(401)
            return
        argumentos = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/rest/v1/consulta":          # lo que hace AlmacenSupabase al guardar una consulta
            try:
                CLIENTE.insertar_consulta(argumentos)
            except RuntimeError as error:
                sys.stderr.write(f"supabase_local: {error}\n")
                self.send_error(400)
                return
            self.send_response(201)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if not self.path.startswith("/rest/v1/rpc/"):
            self.send_error(404)
            return
        try:
            resultado = CLIENTE.rpc(self.path.rsplit("/", 1)[-1], argumentos)
        except RuntimeError as error:
            sys.stderr.write(f"supabase_local: {error}\n")
            self.send_error(400)
            return
        datos = json.dumps(resultado).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 54321), Rpc).serve_forever()
