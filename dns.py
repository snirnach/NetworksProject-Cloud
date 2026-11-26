import argparse
import socket
import struct
import threading
import time

ip_adress = ""
PORT = 53
ADMIN_PORT = 5354  #Port for admin commands
DNS_HEADER_SIZE = 12
EXTERNAL_DNS_SERVER = "8.8.8.8"  #Google's public DNS
CACHE_TTL_SECONDS = 3600  #Entries expire after 60 minutes

#Local cache: each entry is {ip, expires} so we can get rid of expired entries
DNS_RECORDS = {
    # "snirmovies.duckdns.org": {"ip": "13.61.107.100", "expires": float("inf")},
}
cache_lock = threading.Lock()  #Protect cache from more than a single access at a time


#Background thread that cleans up expired cache entries
def cache_cleanup_thread():
    while True:
        time.sleep(CACHE_TTL_SECONDS)  # Clean every 60 minutes
        with cache_lock:
            expired = [domain for domain, entry in DNS_RECORDS.items()
                       if entry["expires"] != float("inf") and time.time() >= entry["expires"]]
            for domain in expired:
                del DNS_RECORDS[domain]
                print(f"[Cache Cleanup] Removed expired entry: {domain}")


#Background thread that listens for admin commands
def admin_listener_thread():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((ip_adress, ADMIN_PORT))
    print(f"[Admin] Listening for admin commands on {ip_adress}:{ADMIN_PORT}...")

    while True:
        try:
            data, addr = sock.recvfrom(512)
            t = threading.Thread(target=handle_admin_command, args=(data, addr, sock))
            print(f"[Admin] got a command from {addr}")
            t.start()
        except Exception as e:
            print(f"[Admin] Error: {e}")


#Handle admin commands from client (REGISTER <domain> <ip>)
def handle_admin_command(data, addr, sock):
    try:
        message = data.decode('utf-8').strip()
        parts = message.split()

        if parts[0].upper() == "REGISTER" and len(parts) == 3:
            domain = parts[1].lower()
            ip = parts[2]

            with cache_lock:
                DNS_RECORDS[domain] = {"ip": ip, "expires": float("inf")}  # Add a record

            response = f"OK: Registered {domain} -> {ip}"
            print(f"[Admin] {domain} -> {ip} (from {addr})")
        else:
            response = "ERROR: Usage: REGISTER <domain> <ip>"

        sock.sendto(response.encode('utf-8'), addr)
    except Exception as e:
        print(f"[Admin] Error: {e}")
        sock.sendto(b"ERROR: Server error", addr)


#Encode domain name for DNS query (example: "www.google.com" turns to 3www6google3com0)
def encode_dns_name(domain):
    domain = domain.strip(".")
    labels = domain.split(".")
    encoded = b""
    for label in labels:
        encoded += bytes([len(label)])  # Take next words length and add it to the encoded string
        encoded += label.encode("ascii")  # Add the next word to the encoded string, and move on to the next word
    encoded += b"\x00"  # Add the end of the domain name
    return encoded


#Decode the name from the DNS packet
def decode_dns_name(data, offset):
    parts = []
    while True:
        length = data[offset]
        if length == 0:  # if length is 0, we're done reading the name and end the loop
            offset += 1
            break

        offset += 1
        part = data[offset: offset + length].decode('ascii')  # Read substring from index offset to offset + length
        parts.append(part)
        offset += length

    domain_name = ".".join(parts)
    return domain_name, offset


#Builds a DNS query packet for external DNS server
def build_dns_query(domain, transaction_id=0x1234):
    header = struct.pack("!HHHHHH", transaction_id, 0x0100, 1, 0, 0,
                         0)  # Header format: ID, Flags, QDCOUNT, ANCOUNT, NSCOUNT, ARCOUNT
    qname = encode_dns_name(domain)
    question = qname + struct.pack("!HH", 1, 1)  # A record, IN class
    return header + question


#Get IP address from DNS response
def get_ip(response):
    _, _, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", response[:DNS_HEADER_SIZE])
    offset = DNS_HEADER_SIZE
    # Skip question section
    for i in range(qdcount):
        _, offset = decode_dns_name(response, offset)
        offset += 4  # skip QTYPE and QCLASS

    #Answer section - first A record
    for i in range(ancount):
        _, offset = decode_dns_name(response, offset)
        rtype, rclass, _, rdlength = struct.unpack("!HHIH", response[offset:offset + 10])
        offset += 10
        rdata = response[offset:offset + rdlength]  #Take the IP
        offset += rdlength
        #Process only A records (IPv4)
        if rtype == 1 and rclass == 1 and rdlength == 4:  #If the record is an A record, IN class, and has a length of 4
            ip = socket.inet_ntoa(rdata)
            return ip

    return None


#Query external DNS server (Google 8.8.8.8) for a domain
def query_external_dns(domain):
    try:
        query = build_dns_query(domain)  #Get a DNS request
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  #Make UDP socket
        sock.settimeout(5.0)  #5 second timeout
        sock.sendto(query, (EXTERNAL_DNS_SERVER, PORT))
        response, _ = sock.recvfrom(512)  # et response from external DNS server
        sock.close()  #Close socket

        ip = get_ip(response)
        return ip
    except socket.timeout:
        print(f"Timeout querying external DNS for {domain}")
        return None
    except Exception as e:
        print(f"Error querying external DNS: {e}")
        return None


#Builds a DNS response packet to send back to the client.
def build_dns_response(data, ip, domain):
    #Copy transaction ID from request so client knows this is the response
    transaction_id = data[:2]

    if ip:
        #Standard response with an answer
        flags = b'\x81\x80'  #Standard response flags
        counts = struct.pack('!HHHH', 1, 1, 0, 0)  #1 question, 1 answer
        header = transaction_id + flags + counts
        #Copy question section from original query
        _, end_of_name = decode_dns_name(data, DNS_HEADER_SIZE)
        question_section = data[DNS_HEADER_SIZE: end_of_name + 4]
        #Build answer section with full domain name
        encoded_name = encode_dns_name(domain)
        #Type=1 (A record), Class=1 (IN), TTL=60 seconds, Length=4 (IPv4)
        answer_RR = struct.pack('!HHIH', 1, 1, 60, 4)  #RR = Resource Record
        encoded_ip = socket.inet_aton(ip)  #Convert IP to bytes
        answer_section = encoded_name + answer_RR + encoded_ip
        return header + question_section + answer_section
    else:
        #NXDOMAIN response - domain not found
        #Flags: QR=1 (response), OPCODE=0 (query), AA=0, TC=0, RD=1, RA=1, Z=0, RCODE=3 (NXDOMAIN)
        flags = b'\x81\x83'  #Standard response with NXDOMAIN error code
        counts = struct.pack('!HHHH', 1, 0, 0, 0)  #1 question, 0 answers
        header = transaction_id + flags + counts
        #Copy question section from original query
        _, end_of_name = decode_dns_name(data, DNS_HEADER_SIZE)
        question_section = data[DNS_HEADER_SIZE: end_of_name + 4]
        return header + question_section


#Handle a single DNS request
def handle_client(sock, data, addr):
    try:
        domain_name, _ = decode_dns_name(data, DNS_HEADER_SIZE)
        print(f"Looking up: {domain_name}")

        ip_to_return = None
        with cache_lock:  #Lock the cache for our access only during this thread
            if domain_name in DNS_RECORDS:
                entry = DNS_RECORDS[domain_name]
                if time.time() < entry["expires"]:
                    ip_to_return = entry["ip"]
                    print(f"Found in cache: {domain_name} -> {ip_to_return}")
                else:
                    del DNS_RECORDS[domain_name]  #Remove the expired entry from the cache
                    print(f"Cache expired for {domain_name}, re-querying...")

        if ip_to_return is None:
            print(f"Not in cache, querying external DNS server ({EXTERNAL_DNS_SERVER})...")
            ip_to_return = query_external_dns(domain_name)
            if ip_to_return:
                with cache_lock:
                    DNS_RECORDS[domain_name] = {"ip": ip_to_return, "expires": time.time() + CACHE_TTL_SECONDS}
                print(f"Resolved and cached: {domain_name} -> {ip_to_return}")
            else:
                print(f"Could not resolve: {domain_name} -> returning NXDOMAIN")

        response = build_dns_response(data, ip_to_return, domain_name)
        sock.sendto(response, addr)
        print(f"Sent response to {addr}")
    except Exception as e:
        print(f"Error processing request from {addr}: {e}")


def start_server():
    ap = argparse.ArgumentParser(description="DNS Server")
    ap.add_argument("--host", default="127.0.0.1")

    args = ap.parse_args()

    global ip_adress
    ip_adress = args.host
    

    #Start cache cleanup thread
    cleanup = threading.Thread(target=cache_cleanup_thread, daemon=True)
    cleanup.start()

    #Start admin listener thread for admin commands
    admin = threading.Thread(target=admin_listener_thread, daemon=True)
    admin.start()

    #Start the DNS server
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    sock.bind((ip_adress, PORT))
    print(f"DNS Server is running on {ip_adress}:{PORT}...")
    print("Waiting for requests...")

    while True:
        #Receive a DNS request
        try:
            data, addr = sock.recvfrom(512)
        except Exception as e:
            print(f"[DNS] Socket error: {e}")
            continue

        print(f"\nRequest received from: {addr}")
        #Start a thread so we can take care of other clients
        t = threading.Thread(target=handle_client, args=(sock, data, addr))
        t.start()


if __name__ == "__main__":
    start_server()