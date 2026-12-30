# A Debian that runs systemd, for the kind `box` in tools/lab.py.
FROM debian:13
ARG PACKAGES
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends systemd systemd-sysv dbus kmod iptables $PACKAGES > /dev/null
CMD ["/sbin/init"]
