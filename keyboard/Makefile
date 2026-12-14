PREFIX ?= /usr/local
.PHONY: check install
check:
	python3 -c "from pathlib import Path; p=Path('desktop/dds-keyboard'); compile(p.read_bytes(),str(p),'exec')"
install: check
	mkdir -p "$(DESTDIR)$(PREFIX)/bin" "$(DESTDIR)/usr/share/applications" "$(DESTDIR)/etc/udev/rules.d"
	install -m755 desktop/dds-keyboard "$(DESTDIR)$(PREFIX)/bin/dds-keyboard"
	install -m644 desktop/dds-keyboard.desktop "$(DESTDIR)/usr/share/applications/dds-keyboard.desktop"
	install -m644 desktop/71-dds-keyboard.rules "$(DESTDIR)/etc/udev/rules.d/71-dds-keyboard.rules"
	install -m644 desktop/dds_sticks.py desktop/dds_local.py "$(DESTDIR)$(PREFIX)/bin/"
	mkdir -p "$(DESTDIR)/etc/xdg/autostart"
	install -m644 desktop/dds-stick-autostart.desktop "$(DESTDIR)/etc/xdg/autostart/"
.PHONY: speech
speech:
	python3 scripts/input-assets.py
	mkdir -p "$(DESTDIR)$(PREFIX)/share"
	cp -R work/dds-speech "$(DESTDIR)$(PREFIX)/share/"
	install -m644 /usr/share/common-licenses/Apache-2.0 "$(DESTDIR)$(PREFIX)/share/dds-speech/"
