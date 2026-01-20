#!/bin/bash
# Configure system proxy settings on macOS

set -e

PROXY_HOST="127.0.0.1"
PROXY_PORT="8080"

usage() {
    echo "Usage: $0 {enable|disable|status}"
    echo ""
    echo "Commands:"
    echo "  enable   - Enable system proxy (routes traffic through neolobe)"
    echo "  disable  - Disable system proxy"
    echo "  status   - Show current proxy status"
}

# Get the active network service (usually Wi-Fi or Ethernet)
get_network_service() {
    # Get the primary network interface
    local interface=$(route -n get default 2>/dev/null | grep 'interface:' | awk '{print $2}')

    if [ -z "$interface" ]; then
        echo "Wi-Fi"  # Default fallback
        return
    fi

    # Map interface to network service name
    networksetup -listallhardwareports | grep -A1 "Device: $interface" | head -1 | sed 's/Hardware Port: //'
}

enable_proxy() {
    if [[ "$OSTYPE" != "darwin"* ]]; then
        echo "This script only supports macOS for system proxy configuration."
        echo ""
        echo "For Linux, configure your browser to use proxy: $PROXY_HOST:$PROXY_PORT"
        echo "Or set environment variables:"
        echo "  export http_proxy=http://$PROXY_HOST:$PROXY_PORT"
        echo "  export https_proxy=http://$PROXY_HOST:$PROXY_PORT"
        exit 1
    fi

    local service=$(get_network_service)
    echo "Enabling proxy on: $service"

    # Enable HTTP proxy
    networksetup -setwebproxy "$service" "$PROXY_HOST" "$PROXY_PORT" off
    networksetup -setwebproxystate "$service" on

    # Enable HTTPS proxy
    networksetup -setsecurewebproxy "$service" "$PROXY_HOST" "$PROXY_PORT" off
    networksetup -setsecurewebproxystate "$service" on

    echo "Proxy enabled: $PROXY_HOST:$PROXY_PORT"
    echo ""
    echo "All HTTP/HTTPS traffic will now go through neolobe."
    echo "Run '$0 disable' to turn off the proxy."
}

disable_proxy() {
    if [[ "$OSTYPE" != "darwin"* ]]; then
        echo "For Linux, unset the proxy environment variables:"
        echo "  unset http_proxy"
        echo "  unset https_proxy"
        exit 0
    fi

    local service=$(get_network_service)
    echo "Disabling proxy on: $service"

    networksetup -setwebproxystate "$service" off
    networksetup -setsecurewebproxystate "$service" off

    echo "Proxy disabled."
}

show_status() {
    if [[ "$OSTYPE" != "darwin"* ]]; then
        echo "Checking environment variables..."
        echo "http_proxy: ${http_proxy:-not set}"
        echo "https_proxy: ${https_proxy:-not set}"
        exit 0
    fi

    local service=$(get_network_service)
    echo "Network service: $service"
    echo ""
    echo "HTTP Proxy:"
    networksetup -getwebproxy "$service"
    echo ""
    echo "HTTPS Proxy:"
    networksetup -getsecurewebproxy "$service"
}

case "$1" in
    enable)
        enable_proxy
        ;;
    disable)
        disable_proxy
        ;;
    status)
        show_status
        ;;
    *)
        usage
        exit 1
        ;;
esac
