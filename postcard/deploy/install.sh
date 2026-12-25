#!/bin/sh
# Install or update on Raspberry Pi OS Lite (32-bit). Run: sudo sh deploy/install.sh
set -eu
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
cd "$(dirname "$0")/.."

apt-get update
apt-get install -y python3-pil python3-spidev python3-gpiozero python3-lgpio
raspi-config nonint do_spi 0                     # 0 means "turn it on"
systemctl enable systemd-time-wait-sync.service

id postcard >/dev/null 2>&1 ||
    useradd --system --home-dir /var/lib/postcard --shell /usr/sbin/nologin postcard
install -d -o postcard -g postcard -m 700 /var/lib/postcard

systemctl stop postcard 2>/dev/null || true
rm -rf /opt/postcard
install -d /opt/postcard
cp -r postcard /opt/postcard/
chmod -R a+rX /opt/postcard

cat > /usr/local/bin/postcard <<'CMD'
#!/bin/sh
# Runs as the limited "postcard" user, never as root.
cd /var/lib/postcard 2>/dev/null || cd /
exec runuser -u postcard -- env PYTHONPATH=/opt/postcard \
    POSTCARD_DATA=/var/lib/postcard python3 -m postcard "$@"
CMD
chmod 755 /usr/local/bin/postcard
usermod -aG spi,gpio postcard

install -m 644 deploy/postcard.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable postcard
echo
echo "Installed. Next:"
echo "  sudo postcard test-screen            (add: --screen lcd, for an LCD)"
echo "  sudo postcard password"
echo "  sudo systemctl start postcard"
echo "If the screen test fails right after the first install, reboot once."
