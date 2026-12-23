PREFIX ?= /usr
DESTDIR ?=
LIBDIR = $(PREFIX)/share/redragon-m811
UDEVDIR ?= $(PREFIX)/lib/udev/rules.d
USERUNITDIR ?= $(PREFIX)/lib/systemd/user
APPID = io.github.rhayannss.RedragonM811

.PHONY: install uninstall run test i18n-update i18n-check

install:
	install -d $(DESTDIR)$(LIBDIR)/m811
	install -m644 m811/*.py $(DESTDIR)$(LIBDIR)/m811/
	install -d $(DESTDIR)$(LIBDIR)/m811/locale
	install -m644 m811/locale/*.po $(DESTDIR)$(LIBDIR)/m811/locale/
	for b in redragon-m811 m811ctl m811-battery; do \
	  sed 's|@LIBDIR@|$(LIBDIR)|' bin/$$b > $$b.tmp; \
	  install -Dm755 $$b.tmp $(DESTDIR)$(PREFIX)/bin/$$b; rm -f $$b.tmp; \
	done
	install -Dm644 data/60-redragon-m811.rules $(DESTDIR)$(UDEVDIR)/60-redragon-m811.rules
	install -Dm644 data/$(APPID).desktop $(DESTDIR)$(PREFIX)/share/applications/$(APPID).desktop
	install -Dm644 data/$(APPID).svg $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/$(APPID).svg
	sed 's|/usr/bin|$(PREFIX)/bin|' data/redragon-m811-battery.service > battery.tmp; \
	  install -Dm644 battery.tmp $(DESTDIR)$(USERUNITDIR)/redragon-m811-battery.service; rm -f battery.tmp
	@if [ -z "$(DESTDIR)" ]; then \
	  udevadm control --reload-rules && udevadm trigger --subsystem-match=hidraw || true; \
	  systemctl --global enable redragon-m811-battery.service 2>/dev/null || true; \
	  python3 -c 'import gi; gi.require_foreign("cairo")' 2>/dev/null || \
	    echo "Warning: the drawing of the mouse needs PyGObject's cairo support (Debian/Ubuntu: python3-gi-cairo)."; \
	  echo "Installed. If the mouse does not show up, unplug and replug the receiver or cable."; \
	fi

uninstall:
	rm -rf $(DESTDIR)$(LIBDIR)
	-systemctl --global disable redragon-m811-battery.service 2>/dev/null
	rm -f $(DESTDIR)$(PREFIX)/bin/redragon-m811 $(DESTDIR)$(PREFIX)/bin/m811ctl $(DESTDIR)$(PREFIX)/bin/m811-battery
	rm -f $(DESTDIR)$(USERUNITDIR)/redragon-m811-battery.service
	rm -f $(DESTDIR)$(UDEVDIR)/60-redragon-m811.rules
	rm -f $(DESTDIR)$(PREFIX)/share/applications/$(APPID).desktop
	rm -f $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/$(APPID).svg

run:
	M811_LIBDIR=$(CURDIR) python3 bin/redragon-m811

test:
	python3 -m unittest discover -s tests

# translations (see docs/TRANSLATING.md)
i18n-update:
	python3 tools/i18n.py update

i18n-check:
	python3 tools/i18n.py check
