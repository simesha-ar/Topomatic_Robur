/* Host-side test of the actual C installer's target enumeration and rollback.
   Compile with GCC -fshort-wchar -ffunction-sections -fdata-sections
   -Wl,--gc-sections. No Windows filesystem is modified. */
#include <assert.h>
#include <stdio.h>
#include "../installer/setup.c"

static unsigned last_error,offset,closed,copy_count,delete_count;
static const W *entries[]={
 L"Topomatic Robur edu 16.0",L"Topomatic Robur Pipes 16.0",
 L"Topomatic Robur notes",L"Topomatic Robur link",L"Topomatic Robur.txt",
 L"Topomatic Robur Road 17.0"
};
static D attributes[]={16,16,16,16|0x400,0,16};
static int fail_enum;
static H fake_first(const W *glob,void *out);
static D fake_next(H h,void *out);
static void fill(void *out){
 struct find_data *d=out;d->attributes=attributes[offset];
 assert(copy(d->name,entries[offset],260));
}
static H fake_first(const W *glob,void *out){
 assert(equals(glob,L"C:\\Program Files\\Topomatic Robur*"));
 offset=0;fill(out);return (H)1;
}
static D fake_next(H h,void *out){
 assert(h==(H)1);
 if(fail_enum&&offset==1){last_error=5;return 0;}
 if(++offset==sizeof(entries)/sizeof(entries[0])){last_error=18;return 0;}
 fill(out);return 1;
}
static D fake_close(H h){assert(h==(H)1);closed++;return 1;}
static D fake_attributes(const W *p){
 if(equals(p,L"C:\\Program Files\\Topomatic Robur edu 16.0\\Lib")||
    equals(p,L"C:\\Program Files\\Topomatic Robur Pipes 16.0\\Lib")||
    equals(p,L"C:\\Program Files\\Topomatic Robur Road 17.0\\Lib"))return 16;
 if(equals(p,L"C:\\Program Files\\Topomatic Robur Pipes 16.0\\RbPipes.exe"))return 0;
 last_error=2;return BAD;
}
static D fake_error(void){return last_error;}
static D fake_copy(const W*a,const W*b,D no_overwrite){
 assert(!no_overwrite);assert(equals(a,L"backup\\edu\\height_transfer.py"));
 assert(equals(b,L"C:\\Program Files\\Topomatic Robur edu 16.0\\Lib\\height_transfer.py"));
 copy_count++;return 1;
}
static D fake_delete(const W*p){
 assert(equals(p,L"C:\\Program Files\\Topomatic Robur Pipes 16.0\\height_transfer.plugin"));
 delete_count++;return 1;
}
H (*FindFirstFileW)(const W*,void*)=fake_first;
D (*FindNextFileW)(H,void*)=fake_next;
D (*FindClose)(H)=fake_close;
D (*GetFileAttributesW)(const W*)=fake_attributes;
D (*GetLastError)(void)=fake_error;
D (*CopyFileW)(const W*,const W*,D)=fake_copy;
D (*DeleteFileW)(const W*)=fake_delete;

int main(void){
 assert(find()==3);
 assert(count==3&&skipped==2&&closed==1);
 assert(equals(installs[0].target,L"C:\\Program Files\\Topomatic Robur edu 16.0"));
 assert(equals(installs[1].target,L"C:\\Program Files\\Topomatic Robur Pipes 16.0"));
 assert(equals(installs[2].target,L"C:\\Program Files\\Topomatic Robur Road 17.0"));
 assert(executable_name(L"RbPipes.exe")==1);
 assert(executable_name(L"Robur.exe")==1);
 assert(executable_name(L"notepad.exe")==0);
 assert(copy(installs[0].backup,L"backup\\edu",N));
 assert(copy(installs[1].backup,L"backup\\pipes",N));
 installs[0].existed[0]=1;installs[0].touched[0]=1;
 installs[1].touched[1]=1;
 assert(paths(&installs[1],1));
 assert(equals(old,L"backup\\pipes\\height_transfer.plugin"));
 assert(rollback_all()==1&&copy_count==1&&delete_count==1);
 fail_enum=1;
 assert(find()==-1&&closed==2);
 puts("Native installer: enumeration, variant process detection, backup paths, cross-target rollback and enumeration failure passed.");
 return 0;
}
