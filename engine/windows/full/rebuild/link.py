"""Static Win64 relink of the pinned Rattle x86-64 build. No ELF loader."""
from pathlib import Path
from hashlib import sha256
import struct,subprocess
b=Path("forward").read_bytes()
if sha256(b).hexdigest()!="9966a8f4c684c4776fe0c1d7070a30442316467c706853d3293b6dcae457481f":
    raise SystemExit("Different build: verify the section map and Rattle calling convention first")
s=subprocess.check_output(['x86_64-w64-mingw32-ld','--verbose'],text=True).split('==================================================')[1]
s=s.replace('  .text  __image_base__ + ( __section_alignment__ < 0x1000 ? . : __section_alignment__ ) :', '''
  .rtconst __image_base__ + 0x1000 : { *(.rtconst) }
  .rtcode ALIGN(__section_alignment__) : { *(.rtcode) }
  .rtdata ALIGN(__section_alignment__) : { *(.rtdata) }
  .rtzero ALIGN(__section_alignment__) : { *(.rtzero) }
  .text ALIGN(__section_alignment__) :''')
assert '.rtzero' in s
Path("pe.ld").write_text(s)
out=open("model.s","w")
def emit(v):print(v,file=out)
emit('''.section .rtconst,"dr"
.globl rt_origin
rt_origin:
.zero 0x2000
.incbin "forward",0x2000,0x16600
.org 0x19000
.section .rtcode,"xr"
.incbin "forward",0x19000,0x7d390-0x19000
.globl rt_init
rt_init:
.incbin "forward",0x7d390,0x7d430-0x7d390''')
# Every former platform function goes to a named Win32 implementation.
entries={0x76220:'overflow',0x76230:'map',0x76390:'unmap',0x763c0:'spawn',0x76730:'wait',0x76790:'wake',0x767e0:'panic',0x767f0:'remap',0x76850:'report',0x76890:'read',0x768a0:'write',0x768b0:'open',0x768d0:'seek',0x768e0:'close',0x768f0:'unsupported',0x76900:'unsupported',0x76920:'mkdir',0x76930:'time'}
entries={k+0x7750:v for k,v in entries.items()}
for off,name in entries.items():
    emit(f'.org {off:#x}-0x19000,0xcc\njmp adapter_{name}')
emit('''.org 0x7e0c0-0x19000,0xcc
.incbin "forward",0x7e0c0,0x86860-0x7e0c0
.org 0x87000-0x19000,0xcc
.section .rtdata,"dw"''')
pos=0x87000
for p in range(0x1000,0x1750,24):
    off,kind,val=struct.unpack_from("<QQq",b,p)
    assert kind==8 and pos<=off<0x87ee0
    if off>pos:emit(f'.incbin "forward",{pos},{off-pos}')
    emit(f'.quad rt_origin+{val}')
    pos=off+8
if pos<0x87ee0:emit(f'.incbin "forward",{pos},{0x87ee0-pos}')
emit('''.org 0x1000
.section .rtzero,"b"
.space 0x100b2000-0x88000
.text''')
for name in sorted(set(entries.values())):
    emit(f'''adapter_{name}:
pushq %rbp
movq %rsp,%rbp
andq $-16,%rsp
subq $32,%rsp
movq %rcx,%r9
movq %rdx,%r8
movq %rsi,%rdx
movq %rdi,%rcx
call host_{name}
movq %rbp,%rsp
popq %rbp
ret''')
# Microsoft x64 -> Rattle including per-worker local storage and stack bound.
emit('''.globl rt_enter
rt_enter:
pushq %rbx
pushq %rbp
pushq %rsi
pushq %rdi
pushq %r12
pushq %r13
pushq %r14
pushq %r15
subq $168,%rsp''')
for i in range(6,16):emit(f'movdqu %xmm{i},{16*(i-6)}(%rsp)')
emit('''movq %rcx,%r15
movq %rdx,%r14
xorl %ebp,%ebp
testq %r8,%r8
jnz 1f
call rt_init
jmp 2f
1:
movq %r8,%r10
movq %r9,%rdi
movq -8(%r10),%rax
call *%rax
2:''')
for i in range(6,16):emit(f'movdqu {16*(i-6)}(%rsp),%xmm{i}')
emit('''addq $168,%rsp
popq %r15
popq %r14
popq %r13
popq %r12
popq %rdi
popq %rsi
popq %rbp
popq %rbx
ret''')
out.close()
