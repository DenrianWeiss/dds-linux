"""Bound TTY setup when a close races with an unfinished baud-rate change."""
from pathlib import Path
p=Path('/src/drivers/bluetooth/hci_qca.c')
s=p.read_text()
if 'dds_tx_deadline' not in s:
 old='''while (!skb_queue_empty(&qca->txq))
		usleep_range(100, 200);'''
 assert old in s
 i=s.index('static int qca_set_baudrate(')
 j=s.index('struct sk_buff *skb;',i)
 s=s[:j]+'''unsigned long dds_tx_deadline;
	'''+s[j:]
 s=s[:i]+s[i:].replace(old,'''dds_tx_deadline = jiffies + msecs_to_jiffies(1000);
	while (!skb_queue_empty(&qca->txq)) {
		if (!hu->serdev && time_after_eq(jiffies, dds_tx_deadline))
			return -ETIMEDOUT;
		usleep_range(100, 200);
	}''',1)
 old='if (ret && retries < MAX_INIT_RETRIES) {'
 assert s.count(old)==1
 s=s.replace(old,'''/* The DDS TTY cannot reset the chip without cycling external power. */
	if (ret && protocol == QCA_WCN6750 && !hu->serdev)
		return ret;
	'''+old)
 p.write_text(s)
