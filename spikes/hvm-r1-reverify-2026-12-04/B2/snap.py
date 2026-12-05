"""snap.py DIR: print one line per file/link/folder under DIR (not following links): type, mode, inode, nlink, sha256."""
import hashlib, os, stat, sys
root = sys.argv[1]
skip = tuple(sys.argv[2:])  # relative prefixes to leave out (e.g. the fake live checkout's .git)
rows = []
for parent, folders, files in os.walk(root):
    for name in sorted(folders + files):
        path = os.path.join(parent, name)
        rel = os.path.relpath(path, root)
        if rel.startswith(skip) and skip:
            continue
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            rows.append(f"L {rel} -> {os.readlink(path)}")
        elif stat.S_ISDIR(st.st_mode):
            rows.append(f"D {rel} {stat.S_IMODE(st.st_mode):o}")
        else:
            try:
                digest = hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]
            except OSError as e:
                digest = f"unreadable:{e.errno}"
            rows.append(f"F {rel} {stat.S_IMODE(st.st_mode):o} ino={st.st_ino} nlink={st.st_nlink} {digest}")
print("\n".join(sorted(rows)))
