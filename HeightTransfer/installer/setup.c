typedef unsigned short W;
typedef unsigned int D;
typedef unsigned long long U;
typedef void *H;
#define INVALID ((H)(-1))
#define BAD ((D)-1)
#define N 1024
#define MAX_INSTALLS 128
#define MSG 65536
extern D (*GetEnvironmentVariableW)(const W*,W*,D);
extern D (*GetFileAttributesW)(const W*);
extern H (*FindFirstFileW)(const W*,void*);
extern D (*FindNextFileW)(H,void*);
extern D (*FindClose)(H);
extern D (*CreateDirectoryW)(const W*,void*);
extern D (*CopyFileW)(const W*,const W*,D);
extern D (*DeleteFileW)(const W*);
extern H (*CreateFileW)(const W*,D,D,void*,D,D,H);
extern D (*WriteFile)(H,const void*,D,D*,void*);
extern D (*ReadFile)(H,void*,D,D*,void*);
extern D (*CloseHandle)(H);
extern D (*GetModuleFileNameW)(H,W*,D);
extern D (*GetLastError)(void);
extern H (*CreateToolhelp32Snapshot)(D,D);
extern D (*Process32FirstW)(H,void*);
extern D (*Process32NextW)(H,void*);
extern void (*ExitProcess)(D);
extern D (*GetTickCount)(void);
extern D (*GetCurrentProcessId)(void);
extern int (*MessageBoxW)(H,const W*,const W*,D);
extern U (*ShellExecuteW)(H,const W*,const W*,const W*,const W*,int);
extern int (*IsUserAnAdmin)(void);
extern const unsigned char py_start[],py_end[],plugin_start[],plugin_end[];
static W base[N],backup[N],path[N],old[N],exe[N],message[MSG],pattern[N];
struct installation {W target[N];W backup[N];W name[260];int existed[2],touched[2];};
static struct installation installs[MAX_INSTALLS];
static unsigned count=0,skipped=0;
/* WIN32_FIND_DATAW, all fields DWORD or WCHAR, 592 bytes. */
struct find_data {D attributes,created[2],accessed[2],written[2],size_high,size_low,reserved[2];W name[260],alternate[14];};
static struct find_data fd;
_Static_assert(sizeof(struct find_data)==592,"WIN32_FIND_DATAW size");
static unsigned char verify[8192];
static const W *names[]={L"height_transfer.py",L"height_transfer.plugin"};
static const W *rels[]={L"\\Lib\\height_transfer.py",L"\\height_transfer.plugin"};
static int cat(W*d,const W*s,D cap){D i=0,j=0;while(i<cap&&d[i])i++;while(s[j]){if(i+1>=cap)return 0;d[i++]=s[j++];}if(i>=cap)return 0;d[i]=0;return 1;}
static int copy(W*d,const W*s,D cap){d[0]=0;return cat(d,s,cap);}
static int join(W*d,const W*a,const W*b){return copy(d,a,N)&&cat(d,b,N);}
static void number(W*d,D n,D cap){W tmp[12];int i=0;do{tmp[i++]=(W)('0'+n%10);n/=10;}while(n);while(i){W one[2]={tmp[--i],0};cat(d,one,cap);}}
static int show(const W*s,D f){return MessageBoxW(0,s,L"Height Transfer 0.0.34",f);}
static void die(const W*s){show(s,0x10);ExitProcess(1);}
static int environment(const W*n,W*d){D k=GetEnvironmentVariableW(n,d,N);return k&&k<N;}
static int dir(const W*p){D a=GetFileAttributesW(p);return a!=BAD&&(a&16);}
static int exists(const W*p){return GetFileAttributesW(p)!=BAD;}
static int mkdir(const W*p){return CreateDirectoryW(p,0)||dir(p);}
static W lower(W c){return c>='A'&&c<='Z'?c+32:c;}
static int equals(const W*a,const W*b){while(*a&&*b&&lower(*a)==lower(*b)){a++;b++;}return *a==*b;}
/* PROCESSENTRY32W, Windows x64, native alignment. */
struct proc {D size,usage,pid;U heap;D module,threads,parent;int priority;D flags;W name[260];};
static struct proc process;
static int executable_name(const W*name){
 if(equals(name,L"Robur.exe"))return 1;
 for(unsigned i=0;i<count;i++){
  if(!join(exe,installs[i].target,L"\\")||!cat(exe,name,N))return -1;
  D attr=GetFileAttributesW(exe);
  if(attr!=BAD&&!(attr&16))return 1;
  if(attr==BAD){D err=GetLastError();if(err!=2&&err!=3)return -1;}
 }
 return 0;
}
static int robur_running(void){
 H h=CreateToolhelp32Snapshot(2,0);if(h==INVALID)return -1;
 process.size=sizeof(process);
 if(!Process32FirstW(h,&process)){CloseHandle(h);return -1;}
 do{if(process.pid==GetCurrentProcessId())continue;int r=executable_name(process.name);if(r!=0){CloseHandle(h);return r;}}while(Process32NextW(h,&process));
 D err=GetLastError();CloseHandle(h);return err==18?0:-1;
}
static void check_closed(void){int r=robur_running();if(r!=0)die(r>0?L"Закройте все версии Topomatic Robur и повторите установку.":L"Не удалось проверить запущенные процессы.");}
static int file(const W*p){D a=GetFileAttributesW(p);return a!=BAD&&!(a&16);}
static int find(void){
 count=0;skipped=0;
 if(!copy(base,L"C:\\Program Files",N)||!join(pattern,base,L"\\Topomatic Robur*"))return -1;
 H h=FindFirstFileW(pattern,&fd);
 if(h==INVALID){D e=GetLastError();return (e==2||e==3)?0:-1;}
 int ok=1;
 do{
  if(!(fd.attributes&16))continue;
  if(fd.attributes&0x400){skipped++;continue;} /* no junctions/symlinks */
  if(!join(exe,base,L"\\")||!cat(exe,fd.name,N)||!join(path,exe,L"\\Lib")){ok=0;break;}
  D attr=GetFileAttributesW(path);
  if(attr==BAD){D e=GetLastError();if(e==2||e==3){skipped++;continue;}ok=0;break;}
  if(!(attr&16)||(attr&0x400)){skipped++;continue;}
  if(count>=MAX_INSTALLS){ok=0;break;}
  struct installation*t=&installs[count++];
  if(!copy(t->target,exe,N)||!copy(t->name,fd.name,260)){ok=0;break;}
 }while(FindNextFileW(h,&fd));
 D err=GetLastError();FindClose(h);
 return ok&&err==18?(int)count:-1;
}
static int write_verified(const W*p,const unsigned char*b,D size){
 H h=CreateFileW(p,0x40000000,0,0,2,0x80,0);if(h==INVALID)return 0;
 D count=0;int ok=WriteFile(h,b,size,&count,0)&&count==size;
 if(!CloseHandle(h)||!ok)return 0;
 h=CreateFileW(p,0x80000000,1,0,3,0x80,0);if(h==INVALID)return 0;
 D off=0;
 while(off<size){D want=size-off;if(want>sizeof(verify))want=sizeof(verify);
  if(!ReadFile(h,verify,want,&count,0)||count!=want){ok=0;break;}
  for(D i=0;i<count;i++)if(verify[i]!=b[off+i]){ok=0;break;}
  if(!ok)break;off+=count;
 }
 if(ok&&(!ReadFile(h,verify,1,&count,0)||count))ok=0;
 CloseHandle(h);return ok;
}
static int paths(struct installation*t,int i){
 return join(path,t->target,rels[i])&&join(old,t->backup,L"\\")&&cat(old,names[i],N);
}
static int rollback_all(void){
 int ok=1;
 for(int k=(int)count-1;k>=0;k--){
  struct installation*t=&installs[k];
  for(int j=1;j>=0;j--)if(t->touched[j]){
   if(!paths(t,j)){ok=0;continue;}
   if(t->existed[j]){if(!CopyFileW(old,path,0))ok=0;}
   else if(!DeleteFileW(path)){D err=GetLastError();if(err!=2&&err!=3)ok=0;}
  }
 }
 return ok;
}
void entry(void){
 int n=find();
 if(n<0)die(L"Не удалось полностью проверить каталоги C:\\Program Files\\Topomatic Robur*. Установка не начата.");
 if(!n)die(L"Не найдены каталоги C:\\Program Files\\Topomatic Robur* с папкой Lib.");
 if(!IsUserAnAdmin()){
  D len=GetModuleFileNameW(0,exe,N);
  if(!len||len>=N)die(L"Не удалось определить путь setup.exe.");
  if(ShellExecuteW(0,L"runas",exe,0,0,1)<=32)die(L"Установка отменена или не получены права администратора.");
  ExitProcess(0);
 }
 check_closed();
 message[0]=0;cat(message,L"Установить Height Transfer 0.0.34 во все найденные каталоги Robur (",MSG);number(message,count,MSG);cat(message,L"):\n",MSG);
 for(unsigned k=0;k<count;k++){cat(message,installs[k].target,MSG);cat(message,L"\n",MSG);}
 if(skipped){cat(message,L"\nПропущено каталогов без Lib или ссылок: ",MSG);number(message,skipped,MSG);cat(message,L".\n",MSG);}
 cat(message,L"\nРезервная копия будет создана отдельно для каждой установки.\nПроекты и штатные файлы Robur не изменяются.",MSG);
 if(show(message,0x124)!=6)ExitProcess(0);
 check_closed();
 if(!environment(L"ProgramData",base)||!join(backup,base,L"\\HeightTransfer")||!mkdir(backup)||!cat(backup,L"\\Backups",N)||!mkdir(backup)||!cat(backup,L"\\",N))die(L"Не удалось создать папку резервных копий.");
 number(backup,GetTickCount(),N);cat(backup,L"_",N);number(backup,GetCurrentProcessId(),N);
 if(!CreateDirectoryW(backup,0))die(L"Не удалось создать уникальную резервную копию.");
 /* Complete backups for every installation before writing any file. */
 for(unsigned k=0;k<count;k++){
  struct installation*t=&installs[k];
  if(!join(t->backup,backup,L"\\")||!cat(t->backup,t->name,N)||!CreateDirectoryW(t->backup,0))die(L"Не удалось создать резервную копию для одной из установок. Запись не начата.");
  for(int i=0;i<2;i++){
   if(!paths(t,i))die(L"Слишком длинный путь.");
   D a=GetFileAttributesW(path);
   if(a==BAD){D e=GetLastError();if(e!=2&&e!=3)die(L"Не удалось проверить прежние файлы плагина.");}
   else {if(a&(16|0x400))die(L"Файл плагина является каталогом или ссылкой. Запись не начата.");t->existed[i]=1;if(!CopyFileW(path,old,1))die(L"Не удалось сохранить прежние файлы плагина. Установка не начата.");}
  }
 }
 check_closed();
 const unsigned char*data[]={py_start,plugin_start};
 D lengths[]={(D)(py_end-py_start),(D)(plugin_end-plugin_start)};
 for(unsigned k=0;k<count;k++){
  struct installation*t=&installs[k];
  for(int i=0;i<2;i++){
   int ok=paths(t,i);
   if(ok){t->touched[i]=1;ok=write_verified(path,data[i],lengths[i]);}
   if(!ok){
    int rollback=rollback_all();
    message[0]=0;cat(message,rollback?L"Установка не завершена. Все изменённые файлы восстановлены.":L"Установка не завершена. Не все файлы удалось восстановить!",MSG);
    cat(message,L"\nОшибка в: ",MSG);cat(message,t->target,MSG);cat(message,L"\nРезервные копии: ",MSG);cat(message,backup,MSG);die(message);
   }
  }
 }
 message[0]=0;cat(message,L"Height Transfer 0.0.34 установлен в ",MSG);number(message,count,MSG);cat(message,L" каталог(а/ов):\n",MSG);
 for(unsigned k=0;k<count;k++){cat(message,installs[k].target,MSG);cat(message,L"\n",MSG);}
 cat(message,L"\nЗапустите Robur и откройте проект.\nРезервные копии:\n",MSG);cat(message,backup,MSG);show(message,0x40);ExitProcess(0);
}
