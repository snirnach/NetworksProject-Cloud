import struct
import socket


class RUDPPacket:
    # Packet format for struct.pack/unpack
    # ! = Network Endian (Big Endian)
    # B = Version (1 byte)
    # B = Flags (1 byte)
    # I = Sequence Number (4 bytes)
    # I = Acknowledgment Number (4 bytes)
    # 4s = Source IP (4 bytes)
    # H = Payload Length (2 bytes)
    # H = Checksum (2 bytes)
    PACKET_FORMAT = '!B B I I 4s H H'

    # RUDP Flags
    SYN = 1
    ACK = 2
    FIN = 4

    def __init__(self, version=1, flags=0, seq_num=0, ack_num=0, src_ip='0.0.0.0', payload=b''):
        self.version = version
        self.flags = flags
        self.seq_num = seq_num
        self.ack_num = ack_num
        self.src_ip = src_ip
        self.payload = payload

    @staticmethod
    def calculate_checksum(data):

        # Based on the C implementation from the previous assignment.

        total_sum = 0

        # Iterate over the data in 2-byte chunks (16 bits)
        for i in range(0, len(data), 2):
            if i + 1 < len(data):
                # Combine 2 bytes into a 16-bit word
                chunk = (data[i] << 8) + data[i + 1]
                total_sum += chunk
            else:
                chunk = (data[i] << 8)
                total_sum += chunk


        while total_sum >> 16:
            total_sum = (total_sum & 0xFFFF) + (total_sum >> 16)

        # One's complement
        return ~total_sum & 0xFFFF

    def to_bytes(self):
        # Convert IP string to binary
        try:
            ip_bytes = socket.inet_aton(self.src_ip)
        except OSError:
            ip_bytes = socket.inet_aton('0.0.0.0')

        payload_len = len(self.payload)

        # Calculate checksum on the payload using the smart algorithm
        checksum = self.calculate_checksum(self.payload)

        # Pack the header
        header = struct.pack(self.PACKET_FORMAT,
                             self.version,
                             self.flags,
                             self.seq_num,
                             self.ack_num,
                             ip_bytes,
                             payload_len,
                             checksum)

        # Combine header and payload
        return header + self.payload

    @classmethod
    def from_bytes(cls, data):
        # Calculate header size
        header_size = struct.calcsize(cls.PACKET_FORMAT)

        if len(data) < header_size:
            return None

        # Try to unpack the header
        try:
            header = data[:header_size]
            unpacked = struct.unpack(cls.PACKET_FORMAT, header)
        except struct.error:
            return None

        # Extract fields from header
        version = unpacked[0]
        flags = unpacked[1]
        seq_num = unpacked[2]
        ack_num = unpacked[3]

        # Convert IP binary back to string
        src_ip = socket.inet_ntoa(unpacked[4])

        payload_len = unpacked[5]
        received_checksum = unpacked[6]

        # Extract payload
        payload = data[header_size: header_size + payload_len]

        # Create the packet object
        packet = cls(version, flags, seq_num, ack_num, src_ip, payload)

        # Verify checksum
        # We calculate it again on the data we received
        calculated_checksum = packet.calculate_checksum(payload)

        if calculated_checksum != received_checksum:
            print(f"CheckSum Error! Expected: {calculated_checksum}, Got: {received_checksum}")
            return None

        return packet

    def __str__(self):
        # For printing the packet nicely
        flags_str = []
        if self.flags & self.SYN: flags_str.append("SYN")
        if self.flags & self.ACK: flags_str.append("ACK")
        if self.flags & self.FIN: flags_str.append("FIN")
        if not flags_str: flags_str.append("DATA")

        flags_display = "|".join(flags_str)

        return f"[RUDP] Seq:{self.seq_num} Ack:{self.ack_num} Flags:{flags_display} IP:{self.src_ip} Len:{len(self.payload)}"