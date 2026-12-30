# shellcheck shell=bash
# SELinux (Fedora, openSUSE): loaded by the OS layers of distros that enforce it.

# os_label DIR TYPE: SELinux type for a folder and everything in it, kept
# across relabels (semanage), and checked.
os_label() {
  have getenforce && [ "$(getenforce 2>/dev/null)" != Disabled ] || return 0
  have semanage || pkg_ensure policycoreutils-python-utils >/dev/null
  if have semanage; then
    semanage fcontext -a -t "$2" "$1(/.*)?" 2>/dev/null || semanage fcontext -m -t "$2" "$1(/.*)?" || true
    restorecon -R "$1" || true
  else
    chcon -R -t "$2" "$1" || true
  fi
  [[ "$(stat -c %C "$1" 2>/dev/null)" == *":$2:"* ]] || warn "SELinux label $2 not set on $1"
}
