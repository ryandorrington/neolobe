#!/bin/bash
# Install the mitmproxy CA certificate on macOS

set -e

CERT_PATH="$HOME/.mitmproxy/mitmproxy-ca-cert.pem"

if [ ! -f "$CERT_PATH" ]; then
    echo "Error: Certificate not found at $CERT_PATH"
    echo ""
    echo "You need to run mitmproxy once to generate the certificate:"
    echo "  mitmproxy --mode regular@8080"
    echo "  (then press 'q' to quit)"
    exit 1
fi

echo "Installing mitmproxy CA certificate..."
echo ""
echo "This will add the certificate to your system keychain."
echo "You may be prompted for your password."
echo ""

# macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    sudo security add-trusted-cert -d -r trustRoot \
        -k /Library/Keychains/System.keychain \
        "$CERT_PATH"

    echo ""
    echo "Certificate installed successfully!"
    echo ""
    echo "Note: You may need to restart your browser for the change to take effect."

# Linux (assumes update-ca-certificates is available)
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    echo "Linux detected. Installing certificate..."

    # Copy to system CA directory
    sudo cp "$CERT_PATH" /usr/local/share/ca-certificates/mitmproxy-ca-cert.crt
    sudo update-ca-certificates

    echo ""
    echo "Certificate installed to system store."
    echo ""
    echo "For Firefox, you'll need to import the certificate manually:"
    echo "  Settings -> Privacy & Security -> View Certificates -> Import"
    echo "  Select: $CERT_PATH"
    echo ""
    echo "For Chrome/Chromium, you may need to import via:"
    echo "  Settings -> Privacy and security -> Security -> Manage certificates"

else
    echo "Unsupported OS: $OSTYPE"
    echo "Please install the certificate manually from: $CERT_PATH"
    exit 1
fi
