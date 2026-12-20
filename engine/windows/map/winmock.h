/* Host-only Win32 test declarations; never linked into the Windows build. */
typedef void *HANDLE;
typedef uint16_t WCHAR;
typedef uint32_t DWORD;
typedef size_t SIZE_T;
typedef struct {uint32_t dwAllocationGranularity;} SYSTEM_INFO;
typedef struct {int64_t QuadPart;} LARGE_INTEGER;
#define ERROR_SUCCESS 0
#define ERROR_INVALID_FUNCTION 1
#define ERROR_ACCESS_DENIED 5
#define ERROR_INVALID_HANDLE 6
#define ERROR_INVALID_DATA 13
#define ERROR_HANDLE_EOF 38
#define ERROR_INVALID_PARAMETER 87
#define ERROR_BUSY 170
#define ERROR_ARITHMETIC_OVERFLOW 534
#define FILE_TYPE_DISK 1
#define FILE_SHARE_READ 1
#define GENERIC_READ 0x80000000UL
#define OPEN_EXISTING 3
#define FILE_ATTRIBUTE_NORMAL 0x80
#define PAGE_READONLY 2
#define FILE_MAP_READ 4
#define INVALID_HANDLE_VALUE ((void *)(intptr_t)-1)
DWORD GetLastError(void);
void GetSystemInfo(SYSTEM_INFO*);
HANDLE CreateFileW(const WCHAR *,DWORD,DWORD,void *,DWORD,DWORD,HANDLE);
DWORD GetFileType(HANDLE);
int GetFileSizeEx(HANDLE,LARGE_INTEGER*);
HANDLE CreateFileMappingW(HANDLE,void*,DWORD,DWORD,DWORD,const WCHAR*);
void *MapViewOfFile(HANDLE,DWORD,DWORD,DWORD,SIZE_T);
int UnmapViewOfFile(const void*);
int CloseHandle(HANDLE);
int QueryPerformanceFrequency(LARGE_INTEGER*);
int QueryPerformanceCounter(LARGE_INTEGER*);
