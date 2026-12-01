echo "uptime:"
uptime

echo"CPU INFORMATION:"
1scpu | grep "mode1 name"

echo "MEMORY USAGE:"
free -h

echo "DISK USAGE:"
df -h /

echo "IP ADDRESS:"
hostname -I

echo "RUNNING SERVICES:"
systemct1 list-units --type=service --state=running --no-pager
