import struct
import socket


class DHCPPacket:
    # Packet format for struct.pack/unpack
    # B = opcode, I = transaction id, 6s = mac, 4s = my ip, 4s = server ip, 4s = dns ip
    PACKET_FORMAT = '!B I 6s 4s 4s 4s'

    # DHCP packet types
    DISCOVER = 1
    OFFER = 2
    REQUEST = 3
    ACK = 4

    def __init__(self, opcode, transaction_id, mac_address, your_ip='0.0.0.0', server_ip='0.0.0.0', dns_ip='0.0.0.0'):
        self.opcode = opcode
        self.transaction_id = transaction_id
        self.mac_address = mac_address  # like "aa:bb:cc:dd:ee:ff"
        self.your_ip = your_ip  # like "192.168.1.10"
        self.server_ip = server_ip
        self.dns_ip = dns_ip

    def to_bytes(self):
        # Convert MAC address from string to binary
        mac_no_colons = self.mac_address.replace(':', '')
        mac_bytes = bytes.fromhex(mac_no_colons)

        # Convert IP addresses from string to binary
        try:
            your_ip_bytes = socket.inet_aton(self.your_ip)
            server_ip_bytes = socket.inet_aton(self.server_ip)
            dns_ip_bytes = socket.inet_aton(self.dns_ip)
        except OSError:
            # If something is wrong with IP format, return empty
            return b''

        # Pack everything into binary format
        result = struct.pack(self.PACKET_FORMAT,
                           self.opcode,
                           self.transaction_id,
                           mac_bytes,
                           your_ip_bytes,
                           server_ip_bytes,
                           dns_ip_bytes)
        return result

    @classmethod
    def from_bytes(cls, data):
        # Try to unpack the data
        try:
            unpacked = struct.unpack(cls.PACKET_FORMAT, data)
        except struct.error:
            # If unpacking fails, return None
            return None

        opcode = unpacked[0]
        trans_id = unpacked[1]

        # Convert MAC from binary back to string format
        mac_bytes = unpacked[2]
        mac_str = ':'.join(f'{b:02x}' for b in mac_bytes)

        # Convert IPs from binary back to string format
        your_ip = socket.inet_ntoa(unpacked[3])
        server_ip = socket.inet_ntoa(unpacked[4])
        dns_ip = socket.inet_ntoa(unpacked[5])

        # Create and return the packet object
        return cls(opcode, trans_id, mac_str, your_ip, server_ip, dns_ip)

    def __str__(self):
        # For printing the packet nicely
        packet_names = {1: "DISCOVER", 2: "OFFER", 3: "REQUEST", 4: "ACK"}
        packet_name = packet_names.get(self.opcode, "UNKNOWN")
        return f"[DHCP {packet_name}] ID:{self.transaction_id} MAC:{self.mac_address} IP:{self.your_ip}"

