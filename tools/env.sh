# source tools/env.sh : build on a Linux box without root (Clang, wgpu-native and libraries unpacked in $HOME).
# Machines with the dev packages, wgpu-native v29 and Clang 19 installed system-wide do not need this.
O=$HOME/.local/opt
if [ -x "$O/bsdeps/bin/clang" ]; then
  export BLOOD_CC=$O/bsdeps/bin/clang
  export LIBRARY_PATH=$O/wgpu-29/lib:$O/bsdeps/root/usr/lib/x86_64-linux-gnu LD_LIBRARY_PATH=$O/wgpu-29/lib:$O/bsdeps/root/usr/lib/x86_64-linux-gnu
fi
export PATH=$HOME/.local/bin:$HOME/.blood/bin:$PATH
# The build cache lives in memory when that is possible: it is rewritten all the time and the disk here is nearly full.
[ -d /dev/shm ] && SIDEBENCH_CACHE=${SIDEBENCH_CACHE:-/dev/shm/sb-cache}
export BLOOD_CACHE_DIR=${SIDEBENCH_CACHE:-$HOME/.cache/blood-sb}; mkdir -p -m 700 "$BLOOD_CACHE_DIR"
