PREFIX ?= /usr
DESTDIR ?=
LIBDIR = $(PREFIX)/share/redragon-m811
UDEVDIR ?= $(PREFIX)/lib/udev/rules.d
APPID = io.github.rhayannss.RedragonM811

.PHONY: install uninstall run

install:
	install -d $(DESTDIR)$(LIBDIR)/m811
	install -m644 m811/*.py $(DESTDIR)$(LIBDIR)/m811/
	for b in redragon-m811 m811ctl; do \
	  sed 's|@LIBDIR@|$(LIBDIR)|' bin/$$b > $$b.tmp; \
	  install -Dm755 $$b.tmp $(DESTDIR)$(PREFIX)/bin/$$b; rm -f $$b.tmp; \
	done
	install -Dm644 data/60-redragon-m811.rules $(DESTDIR)$(UDEVDIR)/60-redragon-m811.rules
	install -Dm644 data/$(APPID).desktop $(DESTDIR)$(PREFIX)/share/applications/$(APPID).desktop
	install -Dm644 data/$(APPID).svg $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/$(APPID).svg
	@if [ -z "$(DESTDIR)" ]; then \
	  udevadm control --reload-rules && udevadm trigger --subsystem-match=hidraw || true; \
	  echo "Instalado. Se o mouse não aparecer, desconecte e reconecte o receptor."; \
	fi

uninstall:
	rm -rf $(DESTDIR)$(LIBDIR)
	rm -f $(DESTDIR)$(PREFIX)/bin/redragon-m811 $(DESTDIR)$(PREFIX)/bin/m811ctl
	rm -f $(DESTDIR)$(UDEVDIR)/60-redragon-m811.rules
	rm -f $(DESTDIR)$(PREFIX)/share/applications/$(APPID).desktop
	rm -f $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/$(APPID).svg

run:
	M811_LIBDIR=$(CURDIR) python3 bin/redragon-m811
