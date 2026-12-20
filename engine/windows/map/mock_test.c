// Use real Linux sparse-file windows behind mock Win32 calls. No Windows behavior claimed.
#define _GNU_SOURCE
#include "winmap.h"
#include "winmock.h"
#include <assert.h>
#include <fcntl.h>
#include <stdlib.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <string.h>
static const uint64_t SIZE=UINT64_C(11520258240); // actual second shard size, not contents
static const uint8_t marker[18]={23,18,55,65,7,57,12,83,42,16,3,5,89,31,88,12,66,94};
static int fd=-1, disk=1, mapfail=0, badclose=0, badunmap=0, file_closed, mapping_closed, view_count;
static DWORD error;
static DWORD high,low;
static size_t mapped_n;
static void *mapped_p;
static HANDLE const F=(void *)(uintptr_t)1,M=(void *)(uintptr_t)2;
DWORD GetLastError(void){return error;}
void GetSystemInfo(SYSTEM_INFO *s){s->dwAllocationGranularity=65536;}
HANDLE CreateFileW(const WCHAR *p,DWORD a,DWORD b,void*c,DWORD o,DWORD flags,HANDLE t){
 assert(p[0]=='x' && !p[1] && a==GENERIC_READ && b==FILE_SHARE_READ && o==OPEN_EXISTING && flags==FILE_ATTRIBUTE_NORMAL);
 assert(!c && !t);
 return F;
}
DWORD GetFileType(HANDLE h){assert(h==F);return disk?FILE_TYPE_DISK:0;}
int GetFileSizeEx(HANDLE h,LARGE_INTEGER *n){assert(h==F);n->QuadPart=(int64_t)SIZE;return 1;}
HANDLE CreateFileMappingW(HANDLE h,void *s,DWORD p,DWORD hi,DWORD lo,const WCHAR*n){
 assert(h==F && !s && p==PAGE_READONLY && !hi && !lo && !n);
 if(mapfail){error=ERROR_ACCESS_DENIED;return NULL;}return M;
}
void *MapViewOfFile(HANDLE h,DWORD a,DWORD hi,DWORD lo,SIZE_T n){
 assert(h==M && a==FILE_MAP_READ && n>0 && !mapped_p);
 high=hi;low=lo;mapped_n=n;
 uint64_t offset=((uint64_t)hi<<32)|lo;
 assert(offset%65536==0 && offset+n<=SIZE);
 mapped_p=mmap(NULL,n,PROT_READ,MAP_PRIVATE,fd,(off_t)offset);
 assert(mapped_p!=MAP_FAILED);++view_count;return mapped_p;
}
int UnmapViewOfFile(const void*p){
 assert(p==mapped_p);
 if(badunmap){error=ERROR_ACCESS_DENIED;return 0;}
 assert(munmap(mapped_p,mapped_n)==0);mapped_p=NULL;return 1;
}
int CloseHandle(HANDLE h){
 assert(h==F||h==M);
 if(badclose){error=ERROR_ACCESS_DENIED;return 0;}
 if(h==F)++file_closed;else ++mapping_closed;
 return 1;
}
int QueryPerformanceFrequency(LARGE_INTEGER *v){v->QuadPart=10000000;return 1;}
int QueryPerformanceCounter(LARGE_INTEGER *v){v->QuadPart=8000000000001ULL;return 1;}
int main(void){
 static const WCHAR file[]={120,0};
 qw_map m={0};qw_view v={0};uint64_t u;
 char path[]="/tmp/qw-ple-sparse-map.XXXXXX";
 fd=mkstemp(path);assert(fd>=0);
 assert(unlink(path)==0 && ftruncate(fd,(off_t)SIZE)==0);
 assert(pwrite(fd,marker,sizeof(marker),(off_t)(SIZE-sizeof(marker)))==(ssize_t)sizeof(marker));
 struct stat st;
 assert(fstat(fd,&st)==0&& (uint64_t)st.st_size==SIZE&&st.st_blocks<2048);
 assert(qw_map_open(NULL,file,SIZE)==ERROR_INVALID_PARAMETER);
 assert(qw_map_open(&m,file,SIZE+1)==ERROR_INVALID_DATA && !m.file && file_closed==1);
 disk=0;assert(qw_map_open(&m,file,SIZE)==ERROR_INVALID_DATA && !m.file && file_closed==2);disk=1;
 mapfail=1;assert(qw_map_open(&m,file,SIZE)==ERROR_ACCESS_DENIED && !m.file && file_closed==3);
 badclose=1;assert(qw_map_open(&m,file,SIZE)==ERROR_ACCESS_DENIED && m.file==F && !m.mapping);
 badclose=0;assert(qw_map_close(&m)==0&&file_closed==4);
 mapfail=0;assert(qw_map_open(&m,file,SIZE)==0);
 assert(m.size==SIZE && m.granularity==65536);
 assert(qw_map_open(&m,file,SIZE)==ERROR_INVALID_PARAMETER);
 assert(qw_map_view(&m,SIZE,1,&v)==ERROR_HANDLE_EOF);
 assert(qw_map_view(&m,UINT64_MAX,1,&v)==ERROR_HANDLE_EOF);
 assert(qw_map_view(&m,1,UINT64_MAX,&v)==ERROR_HANDLE_EOF);
 assert(qw_map_view(&m,0,0,&v)==ERROR_INVALID_PARAMETER);
 assert(view_count==0);
 assert(qw_map_view(&m,SIZE-18,18,&v)==0);
 assert(m.views==1 && v.bytes==18 && memcmp(v.data,marker,18)==0);
 const uint8_t *span;
 assert(qw_view_span(&v,9,9,&span)==0 && memcmp(span,marker+9,9)==0);
 assert(qw_view_span(&v,9,10,&span)==ERROR_HANDLE_EOF && !span);
 assert(qw_view_span(&v,UINT64_MAX,1,&span)==ERROR_HANDLE_EOF && !span);
 uint64_t off=SIZE-18,delta=off%65536;
 assert(high==2&&((uint64_t)high<<32|low)==off-delta&&mapped_n==delta+18);
 assert(qw_map_view(&m,0,18,&v)==ERROR_INVALID_PARAMETER);
 assert(qw_map_close(&m)==ERROR_BUSY);
 badunmap=1;assert(qw_view_close(&v)==ERROR_ACCESS_DENIED&&m.views==1&&v.base);
 badunmap=0;assert(qw_view_close(&v)==0&&!m.views&&!v.base&&!v.data);
 assert(qw_view_close(&v)==0);
 badclose=1;assert(qw_map_close(&m)==ERROR_ACCESS_DENIED&&m.mapping==M&&m.file==F);
 badclose=0;assert(qw_map_close(&m)==0&&!m.file&&!m.mapping&&!m.size);
 assert(mapping_closed==1&&file_closed==5&&qw_map_close(&m)==0);
 assert(qw_clock_info(&u)==0&&u==10000000&&qw_clock_now(&u)==0&&u==8000000000001ULL);
 assert(qw_clock_now(NULL)==ERROR_INVALID_PARAMETER);
 assert(close(fd)==0);
 printf("PASS Win32 API mock and host real sparse-file mapping, file=%llu, tail=%llu, hi=%u, lo=%u, aligned_view=%zu, requested=18, lifecycle/bounds/clock checks pass\n",
 (unsigned long long)SIZE,(unsigned long long)(SIZE-18),high,low,mapped_n);
}
