import socket

#Similar TCP (Client's side) implementation from Assignment #3
#Changed to a class so we can use it in the main client.py file

class TCPClient: 
    def __init__(self, server_ip, server_port, timeout=3.0):
        self.server_ip = server_ip
        self.server_port = server_port
        self.timeout = timeout
        self.sock = None
        self.connected = False

    #Open TCP connection and do the 3-way handshake
    def handshake(self):
        try:
            print(f"[Client] Connecting to {self.server_ip}:{self.server_port}...")
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.server_ip, self.server_port))

            print("[Client] TCP connection has been made")
            self.connected = True
            return True

        except socket.timeout:
            print("[Client] Timeout during TCP connect")
        except ConnectionRefusedError:
            print("[Client] Connection refused by server")
        except Exception as e:
            print(f"[Client] Handshake error: {e}")

        if self.sock:
            self.sock.close()
            self.sock = None
        self.connected = False
        return False

    #Send data using the open TCP connection
    def send_data(self, data):
        if not self.connected:
            print("[Client] Not connected! must do handshake first!")
            return False

        try:
            data = data
            self.sock.sendall(data)
            print(f"[Client] Sent {len(data)} bytes")
            return True

        except Exception as e:
            print(f"[Client] Send error: {e}")
            return False

    #Receive data from the TCP connection
    def receive_data(self, buffer_size=4096):
        if not self.connected:
            print("[Client] Not connected! must do handshake first!")
            return None

        try:
            data = b""

            #Read headers
            while b"\r\n\r\n" not in data:
                chunk = self.sock.recv(buffer_size)
                if not chunk:
                    print("[Client] Connection closed while reading headers")
                    return data
                data += chunk

            head_end = data.find(b"\r\n\r\n")
            headers = data[:head_end + 4]
            body = data[head_end + 4:]

            #Get Content-Length (server uses it)
            headers_text = headers.decode("iso-8859-1", errors="replace")
            content_length = 0
            for line in headers_text.split("\r\n"):
                if line.lower().startswith("content-length:"):
                    content_length = int(line.split(":", 1)[1].strip())
                    break

            #Read body
            while len(body) < content_length:
                chunk = self.sock.recv(buffer_size)
                if not chunk:
                    print("[Client] Connection closed while reading body")
                    break
                body += chunk

            full = headers + body
            print(f"[Client] Received {len(full)} bytes (headers+body), body={len(body)}/{content_length}")
            return full

        except socket.timeout:
            print("[Client] Timeout waiting for data")
            return None
        except Exception as e:
            print(f"[Client] Receive error: {e}")
            return None
    
    #Close the TCP connection
    def close(self):
        if self.sock:
            self.sock.close()
            self.sock = None
            self.connected = False
            print("[Client] TCP connection closed")