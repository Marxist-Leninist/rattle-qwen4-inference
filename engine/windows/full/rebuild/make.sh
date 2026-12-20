set -eu
umask 077
python3 link.py
cat host1.c host2.c > win32.c
x86_64-w64-mingw32-gcc -O2 -Wall -Wextra -std=gnu11 -static -s -Xlinker --stack -Xlinker 8388608,8388608 -Wl,--no-insert-timestamp -Wl,-T,pe.ld -o q4native-O3.exe win32.c model.s -lsynchronization
x86_64-w64-mingw32-objdump -h q4native-O3.exe |head -31
x86_64-w64-mingw32-objdump -p q4native-O3.exe|grep -E 'DLL Name|Stack'
sha256sum q4native-O3.exe
