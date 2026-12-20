/* Windows platform layer for this pinned Rattle forward program.
   No model arithmetic. Only checkpoint reads, optional trace output, timing,
   allocation and scheduling. ABI declarations are private to this image. */
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <io.h>
#include <direct.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <stdlib.h>
#include <string.h>
typedef uintptr_t U;
typedef intptr_t I;
extern unsigned char rt_origin[];
extern I rt_enter(U low,U tls,U entry,U arg);
static U base;
static LARGE_INTEGER freq;
static U guard(void){
 ULONG_PTR low,high; GetCurrentThreadStackLimits(&low,&high);
 return low+65536;
}
I host_overflow(void){fputs("Rattle stack limit\n",stderr);ExitProcess(111);}
I host_panic(void){fputs("Rattle panic\n",stderr);ExitProcess(112);}
I host_unsupported(void){return -38;}
I host_read(int fd,void *p,U n){int v=_read(fd,p,(unsigned)n);return v<0?-errno:v;}
I host_write(int fd,const void *p,U n){int v=_write(fd,p,(unsigned)n);return v<0?-errno:v;}
I host_report(const void *p,U n){return host_write(2,p,n);}
I host_open(int dir,const char *name,int flags,int mode){
 (void)mode;
 if(dir!=-100)return -22;
 int f=_O_BINARY|_O_NOINHERIT;
 if((flags&3)==0)f|=_O_RDONLY;
 else if((flags&3)==1 && (flags&64))f|=_O_WRONLY|_O_CREAT|_O_EXCL;
 else return -13;
 int v=_open(name,f,_S_IREAD|_S_IWRITE);
 return v<0?-errno:v;
}
I host_close(int fd){return _close(fd)<0?-errno:0;}
I host_seek(int fd,I off,int whence){I p=_lseeki64(fd,off,whence);return p<0?-errno:p;}
I host_mkdir(const char *path){return _mkdir(path)<0?-errno:0;}
I host_time(int id,I *t){
 (void)id; LARGE_INTEGER v;QueryPerformanceCounter(&v);
 t[0]=v.QuadPart/freq.QuadPart;
 t[1]=(v.QuadPart%freq.QuadPart)*1000000000LL/freq.QuadPart;
 return 0;
}
U host_map(U n){
 return (U)VirtualAlloc(NULL,n?n:1,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
}
static SRWLOCK free_lock=SRWLOCK_INIT;
I host_unmap(void *ptr,U n){
 if(!n)return 0;
 AcquireSRWLockExclusive(&free_lock);
 MEMORY_BASIC_INFORMATION m;
 if(!VirtualQuery(ptr,&m,sizeof m))goto fail;
 void *start=m.AllocationBase;
 if(!start||!VirtualFree(ptr,n,MEM_DECOMMIT))goto fail;
 for(U p=(U)start; VirtualQuery((void*)p,&m,sizeof m)&&m.AllocationBase==start;p+=m.RegionSize){
   if(m.State==MEM_COMMIT)goto done;
 }
 VirtualFree(start,0,MEM_RELEASE);
done: ReleaseSRWLockExclusive(&free_lock);return 0;
fail: ReleaseSRWLockExclusive(&free_lock);return -22;
}
U host_remap(void *old,U n,U next){
 if(!n||next<n)return 0;
 U p=host_map(next);
 if(p){memcpy((void*)p,old,n);host_unmap(old,n);}
 return p;
}
I host_wait(volatile LONG *word,LONG expected,unsigned char timed,U nanos){
 if(timed&&!nanos){SwitchToThread();return 0;}
 DWORD ms=INFINITE;
 if(timed){U q=nanos/1000000+(nanos%1000000!=0);ms=q>=INFINITE?INFINITE-1:(DWORD)q;}
 WaitOnAddress(word,&expected,4,ms);return 0;
}
I host_wake(void *word,unsigned count){
 if(count==1)WakeByAddressSingle(word);else if(count)WakeByAddressAll(word);
 return 0;
}
struct worker {
 volatile LONG state;
 U entry,arg;
 __attribute__((aligned(64))) unsigned char local[4096];
};
static struct worker pool[16];
static DWORD WINAPI worker_thread(void *arg){
 struct worker *w=arg;
 U lo=guard();
 for(;;){
  LONG state=InterlockedCompareExchange(&w->state,3,2);
  if(state!=2){WaitOnAddress(&w->state,&state,4,INFINITE);continue;}
  memset(w->local,0,sizeof w->local);
  rt_enter(lo,(U)w->local-(base+0x100b1000),w->entry,w->arg);
  InterlockedExchange(&w->state,0);
 }
 return 0;
}
static unsigned slots;
static void start_workers(unsigned threads){
 if(threads<2)return;
 for(unsigned i=0;i<threads+1&&i<16;i++){
  HANDLE h=CreateThread(NULL,0,worker_thread,&pool[i],0,NULL);
  if(!h)break;
  CloseHandle(h);slots++;
 }
}
I host_spawn(U entry,U arg,U stack){
 if(stack>0x700000 || !slots)return 0;
 for(;;){
  for(unsigned i=0;i<slots;i++){
   struct worker *w=&pool[i];
   if(InterlockedCompareExchange(&w->state,1,0)==0){
    w->entry=entry;w->arg=arg;
    InterlockedExchange(&w->state,2);WakeByAddressSingle((void*)&w->state);
    return 1;
   }
  }
  SwitchToThread();
 }
}
