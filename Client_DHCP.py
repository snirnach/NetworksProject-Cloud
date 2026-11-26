import socket
import random
import uuid

from DHCP.dhcp_protocol import DHCPPacket

class DHCPClient:
    # DHCP client that asks the server for an IP address

    def __init__(self, mac_address=None):
        # if mac address is null we use the computer mac address
        if mac_address is None:
            mac_num = uuid.getnode()
            mac_hex = '{:012x}'.format(mac_num)
            self.mac_address = ':'.join(mac_hex[i:i+2] for i in range(0, 12, 2))
        else:
            self.mac_address = mac_address
        # Generate a random transaction ID
        self.transaction_id = random.randint(1, 1000000)
        # We will get these from the server
        self.my_ip = None
        self.server_ip = None
        self.dns_ip = None

    def connect_and_get_ip(self):

        print(f"[DHCP Client] Starting auto-config with MAC: {self.mac_address}")
        if self.discover():
            if self.request():
                return self.get_ip_config()
        print("[DHCP Client] Failed to get IP automatically.")
        return None

    def discover(self, server_host='255.255.255.255', server_port=6767, client_port = 6868):
        # Send DISCOVER packet to ask for an IP
        print(f"[DISCOVER] Sending DISCOVER packet...")

        # Create DISCOVER packet
        discover_packet = DHCPPacket(
            opcode=DHCPPacket.DISCOVER,
            transaction_id=self.transaction_id,
            mac_address=self.mac_address
        )

        # Create socket and send
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            # bind socket to client port
            sock.bind(("",client_port))

            # Send DISCOVER
            sock.sendto(discover_packet.to_bytes(), (server_host, server_port))
            print(f"[DISCOVER] Sent to {server_host}:{server_port}")

            # Wait for OFFER
            print(f"[DISCOVER] Waiting for OFFER...")
            sock.settimeout(5)  # Wait 5 seconds max
            data, addr = sock.recvfrom(1024)

            # Parse OFFER packet
            offer_packet = DHCPPacket.from_bytes(data)
            if offer_packet is None or offer_packet.opcode != DHCPPacket.OFFER:
                print(f"[DISCOVER] Got bad packet")
                return False

            # Save the offered IP
            self.my_ip = offer_packet.your_ip
            self.server_ip = offer_packet.server_ip
            self.dns_ip = offer_packet.dns_ip

            print(f"[DISCOVER] Got OFFER - IP: {self.my_ip}, Server: {self.server_ip}, DNS: {self.dns_ip}")
            return True

        except socket.timeout:
            print(f"[DISCOVER] No response from server (timeout)")
            return False
        except Exception as e:
            print(f"[DISCOVER] Error: {e}")
            return False
        finally:
            sock.close()

    def request(self, server_host='255.255.255.255', server_port=6767, client_port = 6868):
        # Send REQUEST packet to confirm the IP
        if self.my_ip is None:
            print(f"[REQUEST] No IP to request (run DISCOVER first)")
            return False

        print(f"[REQUEST] Sending REQUEST for IP {self.my_ip}...")

        # Create REQUEST packet
        request_packet = DHCPPacket(
            opcode=DHCPPacket.REQUEST,
            transaction_id=self.transaction_id,
            mac_address=self.mac_address,
            your_ip=self.my_ip,
            server_ip=self.server_ip,
            dns_ip=self.dns_ip
        )

        # Create socket and send
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            # bind socket to client port
            sock.bind(("",client_port))

            # Send REQUEST
            sock.sendto(request_packet.to_bytes(), (server_host, server_port))
            print(f"[REQUEST] Sent to {server_host}:{server_port}")

            # Wait for ACK
            print(f"[REQUEST] Waiting for ACK...")
            sock.settimeout(5)  # Wait 5 seconds max
            data, addr = sock.recvfrom(1024)

            # Parse ACK packet
            ack_packet = DHCPPacket.from_bytes(data)
            if ack_packet is None or ack_packet.opcode != DHCPPacket.ACK:
                print(f"[REQUEST] Got bad packet")
                return False

            print(f"[REQUEST] Got ACK - IP confirmed: {ack_packet.your_ip}")
            return True

        except socket.timeout:
            print(f"[REQUEST] No response from server (timeout)")
            return False
        except Exception as e:
            print(f"[REQUEST] Error: {e}")
            return False
        finally:
            sock.close()

    def get_ip_config(self):
        # Return the IP configuration we got from the server
        return {
            "my_ip": self.my_ip,
            "server_ip": self.server_ip,
            "dns_ip": self.dns_ip
        }

    def print_config(self):
        # Print the configuration nicely
        if self.my_ip is None:
            print("No IP configuration yet")
            return

        print("DHCP Configuration:")
        print(f"My IP Address:    {self.my_ip}")
        print(f"Server IP:        {self.server_ip}")
        print(f"DNS Server:       {self.dns_ip}")
        print(f"MAC Address:      {self.mac_address}")



