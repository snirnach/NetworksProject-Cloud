#!/usr/bin/env python3
# DHCP Server starter script

import argparse
import signal
import socket
import sys
import time
from dhcp_server import DHCPServer

def get_real_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "192.168.1.1"

def main():
    real_ip = get_real_ip()
    base_ip = '.'.join(real_ip.split('.')[:3])
    dynamic_pool_start = f"{base_ip}.100"
    dynamic_pool_end = f"{base_ip}.200"

    # Parse command line arguments
    parser = argparse.ArgumentParser(description='DHCP Server')
    parser.add_argument('--server-ip', type=str, default=real_ip, help='Server IP address')
    parser.add_argument('--pool-start', type=str, default=dynamic_pool_start, help='IP pool start')
    parser.add_argument('--pool-end', type=str, default=dynamic_pool_end, help='IP pool end')
    parser.add_argument('--dns', type=str, default='127.0.0.1', help='DNS server IP')
    parser.add_argument('--lease-time', type=int, default=3600, help='Lease duration in seconds')
    parser.add_argument('--port', type=int, default=6767, help='UDP port to listen on')

    args = parser.parse_args()

    # Create and start server
    server = DHCPServer(
        server_ip=args.server_ip,
        pool_start=args.pool_start,
        pool_end=args.pool_end,
        dns_ip=args.dns,
        lease_time=args.lease_time
    )

    # Function to handle Ctrl+C
    def signal_handler(sig, frame):
        print("Shutting down...")
        server.stop()
        sys.exit(0)

    # Catch Ctrl+C
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Start the server
        server.start(port=args.port)
        print(f"Server is running on port {args.port}. Press Ctrl+C to stop.")

        # Keep the program running and print status every 30 seconds
        while True:
            status = server.get_status()
            print(f"Status - Free IPs: {status['available_ips']}, Used IPs: {status['allocated_ips']}")

            time.sleep(30)

    except KeyboardInterrupt:
        print("Stopped by user")
        server.stop()
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()