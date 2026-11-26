from Client.client_TCP import TCPClient
from Client.client_rudp import RUDPClient
from Client.Client_DHCP import DHCPClient
from Client import client_dns

import socket
import threading

MAX_RETRIES = 5


def force_connection_close(resp: bytes) -> bytes:
    """Replace/append Connection: close in the response headers."""
    end = resp.find(b"\r\n\r\n")
    if end == -1:
        return resp

    head = resp[:end].decode("iso-8859-1", errors="replace").split("\r\n")
    body = resp[end + 4 :]

    out = []
    replaced = False
    for line in head:
        if line.lower().startswith("connection:"):
            out.append("Connection: close")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append("Connection: close")

    return ("\r\n".join(out)).encode("iso-8859-1") + b"\r\n\r\n" + body

def parse_headers_dict(header_lines: list[bytes]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in header_lines:
        if b":" in line:
            k, v = line.split(b":", 1)
            headers[k.decode("utf-8", errors="ignore").lower().strip()] = v.decode(
                "utf-8", errors="ignore"
            ).strip()
    return headers

class Client_logic:
    def __init__(self, dns_ip: str | None = None):

        # ---- proxy ----
        self.server_socket: socket.socket | None = None
        self.proxy_host = "127.0.0.1"
        self.proxy_port = 8000

        # ---- state ----
        self.is_tcp = True
        self.running = True
        self.rudp_loss_probability = 0.01

        # ---- Network / DHCP / DNS ----
        self.my_ip = "127.0.0.1"
        dns_server_ip = "127.0.0.1"

        if dns_ip:
            # Cloud mode: bypass LAN-only DHCP broadcast and use cloud DNS directly
            dns_server_ip = dns_ip
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                self.my_ip = s.getsockname()[0]
                s.close()
            except Exception:
                self.my_ip = "0.0.0.0"
        else:
            # Local LAN mode: discover IP and DNS via DHCP
            self.dhcp_client = DHCPClient()
            ip_config = self.dhcp_client.connect_and_get_ip()
            if ip_config:
                print(ip_config)
                self.my_ip = ip_config.get("my_ip")
                dns_server_ip = ip_config.get("dns_ip")

        # ---- DNS Resolution ----
        server_ip = "127.0.0.1"
        try:
            records = client_dns.request_domain("snirmovies.duckdns.org", dns_server_ip)
            if records:
                server_ip = records[0][1]
                print(f"Received server IP {server_ip} from DNS ({dns_server_ip})")
        except Exception as e:
            print(f"DNS request failed: {e}. Using default localhost.")
        self.server_ip = server_ip

        # ---- start proxy in background ----
        self.proxy_thread = threading.Thread(target=self.start_local_proxy, daemon=True)
        self.proxy_thread.start()
        

    # ---------------- proxy server ----------------

    def start_local_proxy(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket = s
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((self.proxy_host,self.proxy_port))
        s.listen(50)
        s.settimeout(0.5)  # lets us exit when self.running becomes False

        print(f"[proxy] listening on http://{self.proxy_host}:{self.proxy_port}")

        try:
            while self.running:
                try:
                    conn, addr = s.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break

                # Handle each browser connection in its own thread (simple & safe)
                threading.Thread(
                    target=self.handle_GUI_connection,
                    args=(conn, addr),
                    daemon=True,
                ).start()

        finally:
            try:
                s.close()
            except OSError:
                pass
            print("[proxy] stopped")

    def handle_GUI_connection(self, conn: socket.socket, addr):
        with conn:
            conn.settimeout(10.0)
            buffer = b""

            while self.running:
                try:
                    data = conn.recv(4096)
                except socket.timeout:
                    # browser can keep idle connections - close on timeout
                    break
                except OSError:
                    break

                if not data:
                    break

                buffer += data

                while True:
                    headers_end = buffer.find(b"\r\n\r\n")
                    if headers_end == -1:
                        break

                    headers_blob = buffer[:headers_end]
                    lines = headers_blob.split(b"\r\n")
                    headers_dict = parse_headers_dict(lines)

                    content_length = int(headers_dict.get("content-length", "0"))
                    packet_len = headers_end + 4 + content_length
                    if len(buffer) < packet_len:
                        break

                    full_request = buffer[:packet_len]
                    buffer = buffer[packet_len:]

                    # Forward request to real server via TCP or RUDP
                    response = self.forward_request(full_request)

                    if not response:
                        # Return 502 if upstream failed
                        resp = (
                            b"HTTP/1.1 502 Bad Gateway\r\n"
                            b"Content-Length: 11\r\n"
                            b"Connection: close\r\n"
                            b"\r\n"
                            b"Bad Gateway"
                        )
                        conn.sendall(resp)
                        return

                    # Keep proxy behavior simple: always close
                    response = force_connection_close(response)
                    conn.sendall(response)
                    return  # close after one request to avoid hanging keep-alive

    def forward_request(self, request_bytes: bytes) -> bytes | None:
        if self.is_tcp:
            client = TCPClient(self.server_ip, 80)
        else:
            client = RUDPClient(self.my_ip, self.server_ip, 8080)
            client.packet_loss_probabilty = self.rudp_loss_probability

        # handshake retries
        retries = 0
        max_retries = getattr(client, "timeout_retries", MAX_RETRIES)
        while retries < max_retries and not client.handshake():
            retries += 1

        if retries >= max_retries:
            return None

        if not client.send_data(request_bytes):
            try:
                client.close()
            except Exception:
                pass
            return None

        resp = client.receive_data()
        client.close()
        try:
            client.close()
        except Exception:
            pass
        return resp
    
        # ---------------- clean shutdown ----------------
    def closeEvent(self, event):
        # Stop proxy loop
        self.running = False

        # Close listening socket to unblock accept()
        if self.server_socket:
            try:
                self.server_socket.close()
            except OSError:
                pass

        event.accept()

    def set_loss_probability(self, value: float):

        request = (
            f"POST /loss_probability/{value} HTTP/1.1\r\n"
            f"Host: {self.server_ip}\r\n"
            f"Connection: close\r\n"
            f"Content-Length: 0\r\n"
            f"\r\n"
        )
        res = self.forward_request(request.encode())
        if not res:
            return 
        # Parse status line
        status_line = res.split(b"\r\n", 1)[0]

        if b"200" in status_line:
            self.rudp_loss_probability = value
            print(f"[Client] Loss probability successfully changed on server, changed on client")
            return 




