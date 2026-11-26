import socket
import threading
import time
from dhcp_protocol import DHCPPacket



class DHCPServer:
    # DHCP server that gives out IP addresses to clients

    def __init__(self, server_ip='192.168.1.1', pool_start='192.168.1.100', pool_end='192.168.1.200', dns_ip='127.0.0.1', lease_time=3600):
        # Save the settings
        self.server_ip = server_ip
        self.dns_ip = dns_ip
        self.lease_time = lease_time

        # Create list of available IPs
        self.available_ips = self._create_ip_pool(pool_start, pool_end)
        # Dictionary to store which client has which IP
        self.leases = {}

        # Socket and threading stuff
        self.socket = None
        self.running = False
        self.lock = threading.Lock()

        print(f"DHCP Server created - Pool: {pool_start} to {pool_end}, Server: {server_ip}, DNS: {dns_ip}")

    @staticmethod
    def _create_ip_pool(start, end):
        # Create list of IPs from start to end
        start_parts = [int(x) for x in start.split('.')]
        end_parts = [int(x) for x in end.split('.')]

        ips = []
        current = start_parts[:]

        # Keep adding IPs until we reach the end
        while current <= end_parts:
            ip_str = '.'.join(map(str, current))
            ips.append(ip_str)

            # Add 1 to last number (last octet)
            current[3] += 1
            if current[3] > 255:
                current[3] = 0
                current[2] += 1
            if current[2] > 255:
                current[2] = 0
                current[1] += 1

        return set(ips)

    def _get_available_ip(self, mac_address):
        # Give a client an IP address
        with self.lock:
            # Check if this client already has an IP
            if mac_address in self.leases:
                lease = self.leases[mac_address]
                # If the lease didn't expire yet, give same IP
                if lease['expires'] > time.time():
                    return lease['ip']
                else:
                    # Lease expired, so take IP back
                    self.available_ips.add(lease['ip'])
                    del self.leases[mac_address]

            # Give the client an available IP
            if self.available_ips:
                ip = self.available_ips.pop()
                # Save that this client has this IP
                self.leases[mac_address] = {
                    "ip": ip,
                    "expires": time.time() + self.lease_time
                }
                print(f"Gave IP {ip} to MAC {mac_address}")
                return ip

            # No IPs left to give
            print(f"No free IPs for MAC {mac_address}")
            return None

    def _handle_discover(self, packet):
        # Client is asking for an IP (DISCOVER)
        print(f"Got DISCOVER from MAC {packet.mac_address}")

        ip = self._get_available_ip(packet.mac_address)
        if not ip:
            return None

        # Create response packet (OFFER)
        offer = DHCPPacket(
            opcode=DHCPPacket.OFFER,
            transaction_id=packet.transaction_id,
            mac_address=packet.mac_address,
            your_ip=ip,
            server_ip=self.server_ip,
            dns_ip=self.dns_ip
        )

        print(f"Sending OFFER {ip} to MAC {packet.mac_address}")
        return offer

    def _handle_request(self, packet):
        # Client is asking to use the IP we offered (REQUEST)
        print(f"Got REQUEST from MAC {packet.mac_address} for IP {packet.your_ip}")

        with self.lock:
            # Check if we gave this IP to this client
            if packet.mac_address in self.leases:
                lease = self.leases[packet.mac_address]
                if lease['ip'] == packet.your_ip and lease['expires'] > time.time():
                    # OK, give the IP to the client
                    self.leases[packet.mac_address]['expires'] = time.time() + self.lease_time

                    # Create ACK packet
                    ack = DHCPPacket(
                        opcode=DHCPPacket.ACK,
                        transaction_id=packet.transaction_id,
                        mac_address=packet.mac_address,
                        your_ip=packet.your_ip,
                        server_ip=self.server_ip,
                        dns_ip=self.dns_ip
                    )

                    print(f"Sending ACK for {packet.your_ip} to MAC {packet.mac_address}")
                    return ack

        # We didn't offer this IP to this client, so reject
        print(f"REQUEST rejected for MAC {packet.mac_address} IP {packet.your_ip}")
        return None

    def _handle_packet(self, data, client_address):
        # Process incoming packet
        try:
            packet = DHCPPacket.from_bytes(data)
            if packet is None:
                print("Got a bad packet")
                return None

            # Handle based on packet type
            if packet.opcode == DHCPPacket.DISCOVER:
                return self._handle_discover(packet)
            elif packet.opcode == DHCPPacket.REQUEST:
                return self._handle_request(packet)
            else:
                print(f"Unknown packet type: {packet.opcode}")
                return None

        except Exception as e:
            print(f"Error reading packet: {e}")
            return None

    def cleanup_leases(self):
        # Background task to free IPs when their lease expires
        while self.running:
            time.sleep(60)  # Check every 60 seconds
            with self.lock:
                current_time = time.time()
                expired_macs = []

                # Find all expired leases
                for mac, lease in self.leases.items():
                    if lease['expires'] < current_time:
                        expired_macs.append(mac)

                # Free the IPs and remove from leases
                for mac in expired_macs:
                    ip = self.leases[mac]['ip']
                    self.available_ips.add(ip)
                    del self.leases[mac]
                    print(f"[DHCP] Freed IP {ip} from MAC {mac} (Lease expired)")

    def start(self, port=6767):
        # Start the server
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self.socket.bind(('0.0.0.0', port))
            self.running = True

            print(f"Server started on port {port}")

            # Start listening in a separate thread
            listen_thread = threading.Thread(target=self._listen_loop, daemon=True)
            listen_thread.start()

            # Start the background cleanup thread
            cleanup_thread = threading.Thread(target=self.cleanup_leases, daemon=True)
            cleanup_thread.start()

        except Exception as e:
            print(f"Can't start server: {e}")
            raise

    def _listen_loop(self):
        # Keep listening for client requests
        while self.running:
            try:
                # Wait for data from a client
                data, client_address = self.socket.recvfrom(1024)

                # Handle each client in a separate thread
                thread = threading.Thread(
                    target=self._process_and_respond,
                    args=(data, client_address),
                    daemon=True
                )
                thread.start()

            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    print(f"Error in listen loop: {e}")

    def _process_and_respond(self, data, client_address):
        # Process the packet and send a response
        response = self._handle_packet(data, client_address)

        if response:
            try:
                response_bytes = response.to_bytes()
                # Send response to broadcast address on port 6868
                base = '.'.join(self.server_ip.split('.')[:3])
                broadcast = f"{base}.255"
                self.socket.sendto(response_bytes, (broadcast, 6868))
                print(f"Response sent")
            except Exception as e:
                print(f"Can't send response: {e}")

    def stop(self):
        # Stop the server
        self.running = False
        if self.socket:
            self.socket.close()
        print("Server stopped")

    def get_status(self):
        # Return current server status
        with self.lock:
            return {
                "server_ip": self.server_ip,
                "dns_ip": self.dns_ip,
                "available_ips": len(self.available_ips),
                "allocated_ips": len(self.leases),
                "leases": {mac: lease['ip'] for mac, lease in self.leases.items()}
            }

