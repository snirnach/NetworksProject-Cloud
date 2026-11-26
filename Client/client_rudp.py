import math
import random
import socket
from RUDP.rudp_protocol import RUDPPacket

DEBUG = True

_real_print = print

def print(*args, **kwargs):
    if DEBUG:
        _real_print(*args, **kwargs)

class RUDPClient:
    # Client for sending data reliably over UDP
    # Uses handshake, sliding window, and timeout-based retransmission

    def __init__(self, my_ip, server_ip, server_port):
        self.my_ip = my_ip
        self.server_addr = (server_ip, server_port)

        # Create socket and set timeout to wait for responses
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if hasattr(socket, "SIO_UDP_CONNRESET"):
            self.sock.ioctl(socket.SIO_UDP_CONNRESET, False)
        self.sock.settimeout(2)  # timeout for retransmissions

        self.seq_num = 0
        self.expected_seq = 0
        self.connected = False
        self.data_base_seq = 0
        
        # Window size starts at 1, grows if no timeouts (Slow Start)
        self.window_size = 4
        # threshold to slow down window growth
        self.ssthresh = 16
        # Track ACKs for linear growth in Congestion Avoidance phase
        self.ack_count = 0

        # simulating packet lost
        self.packet_loss_probabilty = 0.01
        self.timeout_retries = 5

    def handshake(self):
        # Perform 3-way handshake: SYN -> SYN-ACK -> ACK
        print(f"[Client] Connecting to {self.server_addr}...")

        retries = 0

        while retries < self.timeout_retries:
            try:
                # Send SYN
                syn_pkt = RUDPPacket(flags=RUDPPacket.SYN, seq_num=self.seq_num, src_ip=self.my_ip)
                self.sock.sendto(syn_pkt.to_bytes(), self.server_addr)
                print("[Client] Sent SYN")

                while True:
                    # Wait for SYN-ACK
                    data, _ = self.sock.recvfrom(2048)
                    pkt = RUDPPacket.from_bytes(data)

                    if not pkt:
                        continue

                    if (pkt.flags & RUDPPacket.SYN) and (pkt.flags & RUDPPacket.ACK):
                        print(f"[Client] Got SYN-ACK")

                        self.expected_seq = 0

                        # Send final ACK
                        ack_pkt = RUDPPacket(
                            flags=RUDPPacket.ACK,
                            seq_num=self.seq_num,
                            ack_num=pkt.seq_num + 1,
                            src_ip=self.my_ip
                        )
                        self.sock.sendto(ack_pkt.to_bytes(), self.server_addr)

                        print("[Client] Handshake done!")
                        self.connected = True
                        self.seq_num = 1
                        self.data_base_seq = self.seq_num
                        return True

            except socket.timeout:
                retries += 1
                print(f"[Client] Timeout waiting for SYN-ACK, retry {retries}/{self.timeout_retries}")

            except ConnectionResetError as e:
                print(f"[Client] UDP reset (server closed/port unreachable): {e}")
                self.connected = False
                return False

            except Exception as e:
                print(f"[Client] Error: {e}")
                retries += 1

        print("[Client] Handshake failed")
        return False

    def send_data(self, data):
        # Send data reliably using sliding window and retransmission
        if not self.connected:
            print("[Client] Not connected!")
            return False

        retries = 0

        # Break data into 1024-byte chunks
        chunk_size = int(1024 * math.pow(1 - self.packet_loss_probabilty, 4))
        packets = []
        for i in range(0, len(data), chunk_size):
            chunk = data[i:i + chunk_size]
            pkt = RUDPPacket(seq_num=self.seq_num + len(packets), src_ip=self.my_ip, payload=chunk)
            packets.append(pkt)

        total_packets = len(packets)
        base = 0  # first un-acked packet
        next_to_send = 0  # next packet in line to send

        print(f"[Client] Sending {total_packets} packets...")

        while base < total_packets:
            try:
                # Send packets that fit in the window
                while next_to_send < base + self.window_size and next_to_send < total_packets:
                    pkt = packets[next_to_send]
                    self.sock.sendto(pkt.to_bytes(), self.server_addr)
                    print(f"[Client] Sent packet {next_to_send} (window={self.window_size})")
                    next_to_send += 1

                # Wait for ACK
                data, _ = self.sock.recvfrom(2048)
                ack_pkt = RUDPPacket.from_bytes(data)

                if ack_pkt and (ack_pkt.flags & RUDPPacket.ACK):
                    # Figure out which packet was acked
                    acked_num = ack_pkt.ack_num - self.data_base_seq

                    if acked_num > base:
                        print(f"[Client] Got ACK for packet {acked_num - 1}")
                        base = acked_num  # slide window forward
                        retries = 0

                        # no timeout, grow window
                        if self.window_size < self.ssthresh:
                            # Slow Start: Exponential growth
                            self.window_size += 1
                            print(f"[Client] Slow Start: Window grew to {self.window_size}")
                        else:
                            # Congestion Avoidance: Linear growth
                            self.ack_count += 1
                            if self.ack_count >= self.window_size:
                                self.window_size += 1
                                self.ack_count = 0  # Reset the counter for the next window
                                print(f"[Client] Congestion Avoidance: Window grew to {self.window_size}")

            except socket.timeout:
                retries += 1
                if retries >= self.timeout_retries:
                    print(f"[Client] Too many timeouts ({retries}). Giving up.")
                    self.connected = False
                    return False
                print("[Client] Timeout - packet lost, resending...")
                self.ssthresh = max(1, self.window_size // 2)
                self.window_size = 4
                self.ack_count = 0
                next_to_send = base
                print(f"[Client] Reset window to 1, retrying from packet {base}")

            except ConnectionResetError as e:
                print(f"[Client] UDP reset (server closed/port unreachable): {e}")
                self.connected = False
                return False

        self.seq_num += total_packets
        print("[Client] All data sent successfully")
        return True

    def receive_data(self):
        # Receive data from server until full HTTP response or FIN is received
        if not self.connected:
            return None

        self.expected_seq = 0
        print("[Client] Waiting for data...")
        received_chunks = bytearray()
        buffer = {}

        # Use shorter timeout and tolerate multiple idle periods
        old_timeout = self.sock.gettimeout()
        self.sock.settimeout(0.2)
        idle_timeouts = 0
        MAX_IDLE_TIMEOUTS = 30  # 30 * 0.2s = 6 seconds without progress

        try:
            while True:
                try:
                    data, _ = self.sock.recvfrom(2048)
                    idle_timeouts = 0  # reset idle counter because we received something

                    pkt = RUDPPacket.from_bytes(data)
                    if not pkt:
                        continue

                    # Simulate DATA loss only (not ACK loss here)
                    if pkt.flags == 0 and random.random() < self.packet_loss_probabilty:
                        print(f"[Client] Simulating DATA loss, lost packet seq {pkt.seq_num}")
                        continue

                    # Ignore pure ACK packets that belong to the request path
                    if (pkt.flags & RUDPPacket.ACK) and not (pkt.flags & (RUDPPacket.SYN | RUDPPacket.FIN)) and len(pkt.payload) == 0:
                        continue

                    # If server sent FIN, acknowledge and stop receiving
                    if pkt.flags & RUDPPacket.FIN:
                        print("[Client] Got FIN. Download complete.")
                        ack = RUDPPacket(
                            flags=RUDPPacket.ACK,
                            seq_num=self.seq_num,
                            ack_num=pkt.seq_num + 1,
                            src_ip=self.my_ip
                        )
                        self.sock.sendto(ack.to_bytes(), self.server_addr)
                        break

                    # In-order packet
                    if pkt.seq_num == self.expected_seq:
                        received_chunks.extend(pkt.payload)
                        self.expected_seq += 1

                        # Deliver any buffered out-of-order packets
                        while self.expected_seq in buffer:
                            received_chunks.extend(buffer.pop(self.expected_seq))
                            self.expected_seq += 1

                        # Simulate ACK loss (outgoing ACK)
                        if random.random() >= self.packet_loss_probabilty:
                            ack = RUDPPacket(
                                flags=RUDPPacket.ACK,
                                seq_num=self.seq_num,
                                ack_num=self.expected_seq,
                                src_ip=self.my_ip
                            )
                            self.sock.sendto(ack.to_bytes(), self.server_addr)
                        else:
                            print(f"[Client] Simulating ACK loss, ACK {self.expected_seq} dropped")

                    # Out-of-order packet (future sequence number)
                    elif pkt.seq_num > self.expected_seq:
                        if pkt.seq_num not in buffer:
                            buffer[pkt.seq_num] = pkt.payload

                        # Send cumulative ACK for last in-order packet
                        ack = RUDPPacket(
                            flags=RUDPPacket.ACK,
                            seq_num=self.seq_num,
                            ack_num=self.expected_seq,
                            src_ip=self.my_ip
                        )
                        self.sock.sendto(ack.to_bytes(), self.server_addr)

                    # Duplicate packet (already received)
                    else:
                        # Re-send cumulative ACK
                        ack = RUDPPacket(
                            flags=RUDPPacket.ACK,
                            seq_num=self.seq_num,
                            ack_num=self.expected_seq,
                            src_ip=self.my_ip
                        )
                        self.sock.sendto(ack.to_bytes(), self.server_addr)

                    # Check if full HTTP response has arrived
                    is_full_http, payload = self.is_full_http_response(received_chunks)
                    if is_full_http:
                        return payload

                except socket.timeout:
                    # No packet received during this interval
                    idle_timeouts += 1

                    # Send duplicate ACK to help sender recover
                    dup_ack = RUDPPacket(
                        flags=RUDPPacket.ACK,
                        seq_num=self.seq_num,
                        ack_num=self.expected_seq,
                        src_ip=self.my_ip
                    )
                    self.sock.sendto(dup_ack.to_bytes(), self.server_addr)

                    if idle_timeouts >= MAX_IDLE_TIMEOUTS:
                        print("[Client] Too many idle timeouts. Stopping receive.")
                        break

                except ConnectionResetError as e:
                    print(f"[Client] UDP reset (server closed/port unreachable): {e}")
                    self.connected = False
                    break

        finally:
            self.sock.settimeout(old_timeout)

        return bytes(received_chunks)

    def is_full_http_response(self,received_chunks:bytes | bytearray):
            payload = bytes(received_chunks)
            if not payload:
                return False, b""
            headers_end = payload.find(b"\r\n\r\n")
            if headers_end == -1:
                return False, b""
            headers_content = bytes(payload[:headers_end])
            lines = headers_content.split(b"\r\n")
            headersDict={}
            for line in lines:
                if b":" in line:                    
                    key,value = line.split(b":",1)
                    headersDict[key.decode().lower()] = value.decode().strip()
            content_length = int(headersDict.get("content-length", "0"))
            packet_length = headers_end + 4 + content_length
            if len(payload)<packet_length:
                return False, b""
            full_response = bytes(payload[:packet_length])
            payload = (payload[packet_length:])
            return True, full_response

    def close(self):
        # Send FIN and close connection
        if self.connected:
            fin = RUDPPacket(flags=RUDPPacket.FIN, seq_num=self.seq_num, src_ip=self.my_ip)
            self.sock.sendto(fin.to_bytes(), self.server_addr)
            self.sock.close()
            print("[Client] Connection closed")