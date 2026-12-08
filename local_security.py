"""Windows-only private DACLs for an explicitly trusted TungOS data root.

No owner changes or deletes. Call before opening databases/accepting credentials.
"""
import csv
import ctypes
from ctypes import wintypes as W
import json
import os
import re
from pathlib import Path
import stat
import subprocess
import uuid


def _native():
    if os.name != 'nt':
        raise OSError('Windows ACL hardening requires Windows')
    a = ctypes.WinDLL('advapi32', use_last_error=True)
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    a.GetFileSecurityW.argtypes = [W.LPCWSTR, W.DWORD, W.LPVOID, W.DWORD, ctypes.POINTER(W.DWORD)]
    a.GetFileSecurityW.restype = W.BOOL
    a.SetNamedSecurityInfoW.argtypes = [W.LPWSTR, W.DWORD, W.DWORD, W.LPVOID, W.LPVOID, W.LPVOID, W.LPVOID]
    a.SetNamedSecurityInfoW.restype = W.DWORD
    a.GetSecurityDescriptorDacl.argtypes = [W.LPVOID, ctypes.POINTER(W.BOOL), ctypes.POINTER(W.LPVOID), ctypes.POINTER(W.BOOL)]
    a.GetSecurityDescriptorDacl.restype = W.BOOL
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [W.LPCWSTR, W.DWORD, ctypes.POINTER(W.LPVOID), ctypes.POINTER(W.DWORD)]
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = W.BOOL
    a.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [W.LPVOID, W.DWORD, W.DWORD, ctypes.POINTER(W.LPWSTR), ctypes.POINTER(W.DWORD)]
    a.ConvertSecurityDescriptorToStringSecurityDescriptorW.restype = W.BOOL
    a.GetSecurityDescriptorOwner.argtypes = [W.LPVOID, ctypes.POINTER(W.LPVOID), ctypes.POINTER(W.BOOL)]
    a.GetSecurityDescriptorOwner.restype = W.BOOL
    a.ConvertSidToStringSidW.argtypes = [W.LPVOID, ctypes.POINTER(W.LPWSTR)]
    a.ConvertSidToStringSidW.restype = W.BOOL
    k.LocalFree.argtypes = [W.LPVOID]
    k.LocalFree.restype = W.LPVOID
    return a, k


def current_sid():
    if os.name != 'nt':
        raise OSError('Windows ACL hardening requires Windows')
    exe = Path(os.environ['SystemRoot']) / 'System32' / 'whoami.exe'
    result = subprocess.run([str(exe), '/user', '/fo', 'csv', '/nh'], check=True, capture_output=True, text=True, timeout=3, creationflags=0x08000000)
    sid = next(csv.reader(result.stdout.splitlines()))[1]
    if not sid.startswith('S-1-5-') or any(c not in 'S-0123456789' for c in sid):
        raise ValueError('Invalid current user SID')
    return sid


def security(path):
    """Read owner and full owner/group/DACL SDDL; never reads file contents."""
    a, k = _native()
    size = W.DWORD()
    a.GetFileSecurityW(str(path), 7, None, 0, ctypes.byref(size))
    if not size.value:
        raise ctypes.WinError(ctypes.get_last_error())
    descriptor = ctypes.create_string_buffer(size.value)
    if not a.GetFileSecurityW(str(path), 7, descriptor, size, ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    owner, defaulted = W.LPVOID(), W.BOOL()
    if not a.GetSecurityDescriptorOwner(descriptor, ctypes.byref(owner), ctypes.byref(defaulted)):
        raise ctypes.WinError(ctypes.get_last_error())
    owner_text, sddl = W.LPWSTR(), W.LPWSTR()
    try:
        if not a.ConvertSidToStringSidW(owner, ctypes.byref(owner_text)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not a.ConvertSecurityDescriptorToStringSecurityDescriptorW(descriptor, 1, 7, ctypes.byref(sddl), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return {'owner': owner_text.value, 'sddl': sddl.value}
    finally:
        if owner_text: k.LocalFree(owner_text)
        if sddl: k.LocalFree(sddl)


def _set_dacl(path, sid, directory):
    a, k = _native()
    flags = 'OICI' if directory else ''
    descriptor = W.LPVOID()
    sddl = f'D:P(A;{flags};FA;;;SY)(A;{flags};FA;;;{sid})'
    if not a.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(descriptor), None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        present, defaulted, dacl = W.BOOL(), W.BOOL(), W.LPVOID()
        if not a.GetSecurityDescriptorDacl(descriptor, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)):
            raise ctypes.WinError(ctypes.get_last_error())
        error = a.SetNamedSecurityInfoW(str(path), 1, 0x80000004, None, None, dacl, None)
        if error:
            raise ctypes.WinError(error)
    finally:
        k.LocalFree(descriptor)


def _checked(path):
    # Reject every ancestor reparse point, including junctions, before resolution.
    path = Path(os.path.abspath(path))
    for p in [*reversed(path.parents), path]:
        s = p.lstat()
        if s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f'Reparse point forbidden: {p}')
    s = path.lstat()
    if not stat.S_ISDIR(s.st_mode) and (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1):
        raise ValueError(f'Only ordinary single-link files allowed: {path}')
    return path, s


def harden_data_root(data_root, trusted_parent, *, backup_parent):
    """Protect an owned data tree; retain old SDDL privately before any tree change.

    Caller supplies its configured trusted workspace/root boundary, not request data.
    backup_parent must already exist outside data_root. Returns rollback JSON path.
    Fail closed: caller must not start/accept credentials on failure. No auto rollback.
    """
    sid = current_sid()
    root, root_stat = _checked(data_root)
    parent, parent_stat = _checked(trusted_parent)
    backups, backup_stat = _checked(backup_parent)
    if not all(stat.S_ISDIR(s.st_mode) for s in [root_stat, parent_stat, backup_stat]):
        raise ValueError('Root and boundaries must be directories')
    if root == parent or not root.is_relative_to(parent) or backups.is_relative_to(root):
        raise ValueError('Data root must be below trusted parent; backup must be outside it')
    pending, entries = [root], []
    while pending:
        p, s = _checked(pending.pop())
        before = security(p)
        if before['owner'] != sid:
            raise ValueError(f'Current user does not own path: {p}')
        entries.append({'path': str(p), 'directory': stat.S_ISDIR(s.st_mode), 'device': s.st_dev, 'inode': s.st_ino, **before})
        if stat.S_ISDIR(s.st_mode):
            pending.extend(p.iterdir())
    # Create the rollback container, protect it, then write metadata (never secrets).
    private = backups / ('acl-rollback-' + uuid.uuid4().hex)
    private.mkdir()
    _set_dacl(private, sid, True)
    rollback = private / 'old-security.json'
    with rollback.open('x', encoding='utf-8') as stream:
        json.dump({'current_sid': sid, 'data_root': str(root), 'entries': entries}, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    _set_dacl(rollback, sid, False)
    # Protect children first: avoid inherited propagation changing unsnapshotted ACLs.
    for entry in reversed(entries):
        p, s = _checked(entry['path'])
        if (s.st_dev, s.st_ino) != (entry['device'], entry['inode']) or security(p)['owner'] != sid:
            raise ValueError(f'Path changed during ACL hardening; rollback retained: {rollback}')
        _set_dacl(p, sid, entry['directory'])
    return rollback


def require_private_path(path):
    """Validate an existing owned private directory/file without changing its ACL.

    Inherited ACEs are accepted; exactly two full-access allow ACEs are required.
    Returns the checked absolute path; reject before accepting/persisting credentials.
    """
    checked, _ = _checked(path)
    sid = current_sid()
    descriptor = security(checked)
    if descriptor['owner'] != sid or 'D:' not in descriptor['sddl']:
        raise ValueError(f'Private current-user-owned DACL required: {checked}')
    dacl = descriptor['sddl'].split('D:', 1)[1]
    aces = re.findall(r'\([^)]*\)', dacl)
    allowed = []
    for ace in aces:
        fields = ace[1:-1].split(';')
        if len(fields) != 6 or fields[0] != 'A' or fields[2] != 'FA' or fields[3] or fields[4]:
            raise ValueError(f'Only private full-access allow ACEs permitted: {checked}')
        # OI/CI inherit to children; ID marks inheritance. IO would not grant self.
        flags = fields[1]
        for flag in ['OI', 'CI', 'ID']:
            flags = flags.replace(flag, '')
        if flags:
            raise ValueError(f'Unsupported private ACE flags: {checked}')
        allowed.append(fields[5])
    if sorted(allowed) != sorted(['SY', sid]):
        raise ValueError(f'Only current user and SYSTEM may access: {checked}')
    return checked
