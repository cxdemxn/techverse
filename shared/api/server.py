import argparse
from socketserver import ThreadingMixIn
from wsgiref.simple_server import make_server, WSGIServer
from .app import application
from .database import init
class ThreadedServer(ThreadingMixIn, WSGIServer):
    daemon_threads=True
if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--port',type=int,default=8000); parser.add_argument('--host',default='127.0.0.1'); args=parser.parse_args()
    init()
    with make_server(args.host,args.port,application,server_class=ThreadedServer) as server:
        print(f'TechVerse running at http://{args.host}:{args.port}',flush=True); server.serve_forever()
