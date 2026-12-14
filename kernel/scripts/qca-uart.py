"""Select the WCN6750 protocol on RG DDS's externally powered UART."""
from pathlib import Path
p=Path('/src/drivers/bluetooth/hci_qca.c')
s=p.read_text()
if '#include <linux/tty.h>' not in s:
    s=s.replace('#include ', '#include <linux/tty.h>\n#include ',1)
s=s.replace('tty_name(hu->tty)','hu->tty->name')
p.write_text(s)
if 'dds_wcn6750' in s: raise SystemExit(0)
i=s.index('static int qca_setup(struct hci_uart *hu)\n{')
j=s.index('static const struct hci_uart_proto qca_proto =',i)
part=s[i:j]
# Retain normal TTY speed, power and retry paths. Only the chip's version
# response format and patch/NVM selection depend on its actual identity.
part=part.replace('struct qca_btsoc_version ver;', '''struct qca_btsoc_version ver;
    enum qca_btsoc_type protocol = soc_type;

    if (dds_wcn6750 && !hu->serdev && hu->tty &&
        !strcmp(hu->tty->name, "ttyHS0"))
        protocol = QCA_WCN6750;'''.replace('    ','\t'))
part=part.replace('struct qca_serdev *qcadev;', '').replace('enum qca_btsoc_type protocol = soc_type;', 'enum qca_btsoc_type protocol = soc_type;\n\tstruct qca_serdev *qcadev;')
part=part.replace('qca_read_soc_version(hdev, &ver, soc_type)', 'qca_read_soc_version(hdev, &ver, protocol)').replace('qca_baudrate, soc_type, ver,','qca_baudrate, protocol, ver,').replace('if (soc_type == QCA_ROME)','if (protocol == QCA_ROME)').replace('(soc_type == QCA_WCN6750) ?', '(protocol == QCA_WCN6750) ?')
assert part.count('&ver, protocol)')==2 and 'qca_baudrate, protocol, ver,' in part
p.write_text(s[:i]+'''static bool dds_wcn6750;
module_param(dds_wcn6750, bool, 0444);
MODULE_PARM_DESC(dds_wcn6750, "Use WCN6750 firmware protocol on RG DDS ttyHS0");

'''+part+s[j:])
