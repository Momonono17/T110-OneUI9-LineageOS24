#!/system/bin/sh
# Mandatory-root policy enforcement, run at every boot.
#
# Install as /data/adb/post-fs-data.d/t110-mandatory-root.sh (the
# general script directory, not a module: it must run even if a
# module is disabled). A late-start copy in /data/adb/service.d/
# additionally re-enables the manager package, which needs the
# package manager to be up.
#
# What this does, and what it deliberately does not do:
# - Forces the Zygisk setting on in the Magisk database, in case
#   the database was edited outside the manager. The patched
#   manager already refuses to write any other value.
# - Removes disable/remove flags from this ROM's module (legacy
#   module packaging only) and re-enables the manager package, so
#   the manager cannot be made to disappear from Settings.
# - Hardens the su directory (/data/adb): root-owned, mode 0700,
#   and the copied Magisk binaries/scripts not group/world
#   writable.
# - It does NOT make /data/adb read-only. That directory is
#   Magisk's live state: magisk.db holds su policies and settings,
#   modules are installed and updated there, and the manager's
#   environment setup rewrites /data/adb/magisk on version
#   changes. A read-only mount or immutable flags would break su
#   grants, module installs, and manager updates while adding no
#   real protection: any root shell can remount or clear flags.
#   Read-only su state is therefore not implemented; 0700 root
#   ownership is the safe subset.
#
# Untested on hardware.

# Force Zygisk on (best effort: the daemon may already have read
# the setting for this boot; the manager patch covers the UI and
# this covers external database edits from the next boot).
magisk --sqlite \
  "REPLACE INTO settings (key,value) VALUES ('zygisk',1)" \
  2>/dev/null

# Legacy module packaging: undo disable/remove of the ROM layer.
rm -f /data/adb/modules/t110_oneui9/disable \
      /data/adb/modules/t110_oneui9/remove

# su directory hardening (see header for why not read-only).
chown 0:0 /data/adb 2>/dev/null
chmod 0700 /data/adb 2>/dev/null
chmod -R go-w /data/adb/magisk 2>/dev/null

# Late-start only in practice: harmless if pm is not ready yet.
pm enable com.topjohnwu.magisk 2>/dev/null

exit 0
