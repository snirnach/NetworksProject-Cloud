import socket
import struct

SERVER_PORT = 53
ADMIN_PORT = 5354  #Port for admin commands
DNS_HEADER_SIZE = 12

#Encode domain name for DNS request (example: "www.google.com" -> 3www6google3com0) - just as in the DNS server
def encode_dns_name(domain):
    domain = domain.strip(".")
    labels = domain.split(".")
    encoded = b""
    for label in labels:
        encoded += bytes([len(label)])
        encoded += label.encode("ascii")
    encoded += b"\x00"
    return encoded

#Build a DNS request packet to send to the server, we always send 1 request at a time so id doesnt change
def build_dns_request(domain, transaction_id=0x1234):
    header = struct.pack("!HHHHHH", transaction_id, 0x0100, 1, 0, 0, 0)
    qname = encode_dns_name(domain)
    question = qname + struct.pack("!HH", 1, 1)  # A record, IN class
    return header + question

#Decode the name from the DNS packet
def decode_dns_name(data, offset):
    parts = []
    while True:
        length = data[offset]
        if length == 0:     #if length is 0, we're done reading the name and end the loop
            offset += 1
            break

        offset += 1
        part = data[offset : offset + length].decode('ascii') #Read substring from index offset to offset + length
        parts.append(part)
        offset += length

    domain_name = ".".join(parts)
    return domain_name, offset

#Get IP addresses from the DNS response
def get_dns_response(response):
    _, _, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", response[:DNS_HEADER_SIZE])
    offset = DNS_HEADER_SIZE
    #Skip questions
    for i in range(qdcount):
        _, offset = decode_dns_name(response, offset)
        offset += 4  # skip QTYPE and QCLASS
    records = []
    for i in range(ancount):
        name, offset = decode_dns_name(response, offset)
        rtype, rclass, _, rdlength = struct.unpack("!HHIH", response[offset:offset + 10])
        offset += 10
        rdata = response[offset:offset + rdlength]
        offset += rdlength
        if rtype == 1 and rclass == 1 and rdlength == 4:
            ip = socket.inet_ntoa(rdata)
            records.append((name, ip))
    return records

#Send a request to our DNS server
def request_domain(domain, dns_ip):
    print(f"[Client] Sending request for: {domain}")
    request = build_dns_request(domain)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3.0)
    sock.sendto(request, (dns_ip, SERVER_PORT))
    try:
        response, server_addr = sock.recvfrom(512)
        print(f"[Client] Got response from {server_addr}")
    except socket.timeout:
        print("[Client] Timeout. No response from server.")
        sock.close()
        return []
    sock.close()
    records = get_dns_response(response)
    if len(records) == 0:
        print(f"[Client] No IP found for {domain}")
    else:
        print("[Client] Results:")
        for name, ip in records:
            print(f"[Client]  {name} -> {ip}")
    return records

#Register a domain to the DNS server
def register_domain(domain, ip, dns_ip):
    print(f"[Client] Registering: {domain} -> {ip}")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3.0)

    message = f"REGISTER {domain} {ip}"
    try:
        sock.sendto(message.encode('utf-8'), (dns_ip, ADMIN_PORT))
        response, _ = sock.recvfrom(512)
        response_text = response.decode('utf-8')

        if response_text.startswith("OK"):
            print(f"[Client] Success: {response_text}")
            sock.close()
            return True
        else:
            print(f"[Client] Error: {response_text}")
            sock.close()
            return False
    except socket.timeout:
        print("[Client] Timeout. No response from server.")
        sock.close()
        return False
    except Exception as e:
        print(f"[Client] Error: {e}")
        sock.close()
        return False


if __name__ == "__main__":
    domain = input("Enter domain to resolve: ").strip()
    dns_ip = input("DNS server IP (default 127.0.0.1): ").strip() or "127.0.0.1"
    if domain == "":
        print("[Client] No domain given.")
    else:
        request_domain(domain, dns_ip)