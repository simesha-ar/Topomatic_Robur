import os,struct,subprocess,pathlib
P=pathlib.Path(__file__).resolve().parent
os.chdir(P)
from bundle import build_script
payload = pathlib.Path("height_transfer.py.tmp")
groups={
 'KERNEL32.dll':'GetEnvironmentVariableW GetFileAttributesW FindFirstFileW FindNextFileW FindClose CreateDirectoryW CopyFileW DeleteFileW CreateFileW WriteFile ReadFile CloseHandle GetModuleFileNameW GetLastError CreateToolhelp32Snapshot Process32FirstW Process32NextW ExitProcess GetTickCount GetCurrentProcessId'.split(),
 'USER32.dll':['MessageBoxW'],
 'SHELL32.dll':['ShellExecuteW','IsUserAnAdmin']}
base=0x140000000
asm=['.section .idata,"aw"']
# Import descriptor slots (populated after ELF link); IAT follows descriptors.
asm+=['.globl imports','imports: .zero '+str(20*(len(groups)+1))]
for i,(dll,names) in enumerate(groups.items()):
 asm+=['.balign 8',f'.globl iat{i}',f'iat{i}:']
 for n in names:asm+=['.globl '+n,n+': .quad 0']
 asm+=['.quad 0',f'.globl ilt{i}',f'ilt{i}: .zero {8*(len(names)+1)}']
 asm+= [f'.globl dll{i}',f'dll{i}: .asciz "{dll}"']
 for n in names:asm+=['.balign 2',f'.globl hint_{n}',f'hint_{n}: .short 0',f'.asciz "{n}"']
asm+=['.section .rodata,"a"','.globl py_start,py_end,plugin_start,plugin_end','py_start: .incbin "height_transfer.py.tmp"','py_end:','plugin_start: .incbin "../src/height_transfer.plugin"','plugin_end:','.section .note.GNU-stack,"",@progbits']
pathlib.Path('payload.s').write_text('\n'.join(asm)+'\n')
pathlib.Path('link.ld').write_text(f'SECTIONS {{ . = {base+0x1000}; .text : {{ *(.text*) *(.rodata*) }} . = ALIGN(0x1000); .data : {{ *(.data*) *(.bss*) *(COMMON) BYTE(0) }} . = ALIGN(0x1000); .idata : {{ *(.idata) }} /DISCARD/ : {{ *(.comment*) *(.note*) *(.eh_frame*) }} }}')
def run(*a):return subprocess.check_output(a,text=True)
run('gcc','-c','-Os','-mabi=ms','-fshort-wchar','-ffreestanding','-fno-stack-protector','-fno-asynchronous-unwind-tables','-fpie','-fno-builtin','setup.c','-o','setup.o')
payload.write_bytes(build_script().encode('utf-8'))
try:
 run('as','payload.s','-o','payload.o')
finally:
 payload.unlink()
run('ld','-T','link.ld','-e','entry','setup.o','payload.o','-o','setup.elf')
syms={line.split()[2]:int(line.split()[0],16)-base for line in run('nm','-n','setup.elf').splitlines() if len(line.split())==3}
sections=[]
for name,flags in [('.text',0x60000020),('.data',0xc0000040),('.idata',0xc0000040)]:
 run('objcopy','--dump-section',name+'='+name+'.bin','setup.elf')
 blob=bytearray(pathlib.Path(name+'.bin').read_bytes())
 lines=run('objdump','-h','setup.elf').splitlines()
 row=next(l.split() for l in lines if len(l.split())>3 and l.split()[1]==name)
 rva=int(row[3],16)-base
 if name=='.idata':
  for i,(dll,names) in enumerate(groups.items()):
   struct.pack_into('<IIIII',blob,syms['imports']-rva+i*20,syms[f'ilt{i}'],0,0,syms[f'dll{i}'],syms[f'iat{i}'])
   for j,n in enumerate(names):
    for table in ('ilt','iat'):struct.pack_into('<Q',blob,syms[f'{table}{i}']-rva+j*8,syms['hint_'+n])
 sections.append((name,rva,blob,flags))
def align(n,a):return (n+a-1)//a*a
hdr=0x400;raw=hdr;sizeimage=align(sections[-1][1]+len(sections[-1][2]),0x1000)
out=bytearray(hdr);out[:2]=b'MZ';struct.pack_into('<I',out,0x3c,0x80)
out[0x80:0x84]=b'PE\0\0'
struct.pack_into('<HHIIIHH',out,0x84,0x8664,len(sections),0,0,0,240,0x23)
o=0x98
struct.pack_into('<HBBIIIIIQIIHHHHHHIIIIHHQQQQII',out,o,0x20b,0,0,align(len(sections[0][2]),512),sum(align(len(s[2]),512) for s in sections[1:]),0,syms['entry'],sections[0][1],base,4096,512,6,0,0,0,6,0,0,sizeimage,hdr,0,2,0x100,0x200000,0x1000,0x100000,0x1000,0,16)
struct.pack_into('<II',out,o+112+8,syms['imports'],20*(len(groups)+1))
for i,(name,rva,blob,flags) in enumerate(sections):
 size=align(len(blob),512)
 struct.pack_into('<8sIIIIIIHHI',out,o+240+40*i,name.encode(),len(blob),rva,size,raw,0,0,0,0,flags)
 out.extend(blob);out.extend(b'\0'*(size-len(blob)));raw+=size
for label,expected in [('py',build_script().encode('utf-8')),('plugin',pathlib.Path('../src/height_transfer.plugin').read_bytes())]:
 start = hdr + syms[label+'_start'] - sections[0][1]
 end = hdr + syms[label+'_end'] - sections[0][1]
 if out[start:end] != expected:
  raise ValueError('Embedded payload mismatch: '+label)
pathlib.Path('../setup.exe').write_bytes(out)
print('setup.exe',len(out),'bytes')
