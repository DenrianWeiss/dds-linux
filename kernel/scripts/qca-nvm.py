from pathlib import Path
p=Path('/src/drivers/bluetooth/btqca.c')
s=p.read_text()
if 'DDS NVM' not in s:
 old='msleep(10);\n\n\t/* Download NVM configuration */'
 assert old in s
 s=s.replace(old,'''/* DDS NVM: let Moselle finish the patch reboot. */
	msleep(soc_type == QCA_WCN6750 ? 150 : 10);

	/* Download NVM configuration */''')
 old='if (ret)\n\t\t\tgoto out;\n\n\t\tsegment += segsize;'
 assert old in s
 s=s.replace(old,'''if (ret) {
			bt_dev_err(hdev, "QCA transfer offset %u", (unsigned int)(segment-data));
			goto out;
		}

		segment += segsize;''')
 p.write_text(s)
# Moselle 1.2 on this board stops responding to every UART command after
# patch download if the optional 0x28 patch configuration command was sent.
old='if (soc_type == QCA_WCN6750)\n\t\tqca_send_patch_config_cmd(hdev);'
if old in s:
 s=s.replace(old,'''if (soc_type == QCA_WCN6750 && le32_to_cpu(ver.soc_id) != 0x40140120)
		qca_send_patch_config_cmd(hdev);''')
 p.write_text(s)
assert 'le32_to_cpu(ver.soc_id) != 0x40140120' in s
# Only patch the RAM copy of the vendor's placeholder BD_ADDR.
if 'dds_bdaddr' not in s:
 marker='static int qca_tlv_check_data('
 assert marker in s
 s=s.replace(marker,'''static unsigned long long dds_bdaddr;
module_param(dds_bdaddr, ullong, 0600);
MODULE_PARM_DESC(dds_bdaddr, "Local Bluetooth address on DDS (48 bit)");

'''+marker)
 marker='memcpy(&config->bdaddr, tlv_nvm->data, sizeof(bdaddr_t));'
 assert marker in s
 s=s.replace(marker,marker+'''
				if (soc_type == QCA_WCN6750 && dds_bdaddr &&
				    dds_bdaddr < (1ULL << 48) &&
				    !memcmp(tlv_nvm->data, (u8[]){0xad, 0x5a, 0, 0, 0, 0}, 6)) {
					__le64 addr = cpu_to_le64(dds_bdaddr);

					memcpy(tlv_nvm->data, &addr, 6);
				}''')
 p.write_text(s)
