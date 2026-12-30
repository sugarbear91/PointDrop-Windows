// Own the login-session cursor independently of the editor. Only sample clicks when animated.
#define WIN32_LEAN_AND_MEAN
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

typedef struct { DWORD role; int animated; HCURSOR image; } Slot;
static Slot slots[13];
#ifndef MAX_FRAMES
#define MAX_FRAMES 128
#endif
static HCURSOR frames[MAX_FRAMES];
static int delays[MAX_FRAMES], count, nframes;

static int valid_role(DWORD id) {
    switch (id) {
    case 32512: case 32513: case 32514: case 32515: case 32642:
    case 32643: case 32644: case 32645: case 32646: case 32648:
    case 32649: case 32650: case 32651: return 1;
    default: return 0;
    }
}

static int load_plan(void) {
    FILE *f = fopen("plan.txt", "r");
    if (!f) return 0;
    DWORD role;
    int opt, size, x, y, line=0, animated=0;
    while (fscanf(f,"%lu %d %d %d %d",&role,&opt,&size,&x,&y)==5) {
        if (size<1 || size>256 || x<0 || y<0 || x>=size || y>=size) return 0;
        wchar_t name[32];
        swprintf_s(name,32,L"%d.cur",line++);
        HCURSOR h = (HCURSOR)LoadImageW(NULL,name,IMAGE_CURSOR,size,size,LR_LOADFROMFILE);
        ICONINFO ii;
        if (!h || !GetIconInfo(h,&ii)) return 0;
        DeleteObject(ii.hbmMask);
        if (ii.hbmColor) DeleteObject(ii.hbmColor);
        if (ii.fIcon || ii.xHotspot!=(DWORD)x || ii.yHotspot!=(DWORD)y) return 0;
        if (role) {
            if (count>=13 || !valid_role(role) || opt<0 || opt>1) return 0;
            for (int j=0;j<count;j++) if(slots[j].role==role) return 0;
            slots[count].role=role;
            slots[count].animated=opt;
            slots[count++].image=h;
            animated+=opt;
        } else {
            if (nframes>=MAX_FRAMES || opt<25 || opt>2000) return 0;
            delays[nframes]=opt;
            frames[nframes++]=h;
        }
    }
    int ok=feof(f) && count && animated<=13 && (!!animated==!!nframes);
    fclose(f);
    return ok;
}

static int display(int frame, int initial) {
    for (int i=0;i<count;i++) {
        if (!initial && !slots[i].animated) continue;
        HCURSOR image=frame<0 ? slots[i].image : frames[frame];
        // SetSystemCursor consumes the handle. Keep the original frame for reuse.
        HCURSOR copy=(HCURSOR)CopyIcon((HICON)image);
        if (!copy || !SetSystemCursor(copy,slots[i].role)) return 0;
    }
    return 1;
}

static int select_frame(int current, int down, ULONGLONG now, ULONGLONG due) {
    if (!down) return -1;
    if (current<0) return 0;
    if (nframes>1 && now>=due) return (current+1)%nframes;
    return current;
}

static int restore(void) {
    return SystemParametersInfoW(SPI_SETCURSORS,0,NULL,0) ? 0 : 5;
}

// Session-local kernel objects disappear when the owning helper exits. The
// command mutex serializes start and restore; the owner mutex is held until
// the saved scheme is restored and the session has stopped.
#define COMMAND_NAME L"Local\\PointDrop.CursorCommand.v1"
#define OWNER_NAME L"Local\\PointDrop.CursorOwner.v1"
#define STOP_NAME L"Local\\PointDrop.CursorStop.v1"
#define STATIC_NAME L"Local\\PointDrop.CursorStatic.v1"
#define REACTIVE_NAME L"Local\\PointDrop.CursorReactive.v1"

static int acquired(DWORD result) {
    return result == WAIT_OBJECT_0 || result == WAIT_ABANDONED;
}

static HANDLE command_lock(void) {
    HANDLE h=CreateMutexW(NULL,FALSE,COMMAND_NAME);
    if (!h) return NULL;
    if (!acquired(WaitForSingleObject(h,5000))) {
        CloseHandle(h);
        return NULL;
    }
    return h;
}

static void unlock(HANDLE h) {
    ReleaseMutex(h);
    CloseHandle(h);
}

static int stop_session(void) {
    HANDLE command=command_lock();
    if (!command) return 6;
    int result=0;
    HANDLE owner=OpenMutexW(SYNCHRONIZE|MUTEX_MODIFY_STATE,FALSE,OWNER_NAME);
    if (owner) {
        DWORD status=WaitForSingleObject(owner,0);
        if (status==WAIT_TIMEOUT) {
            HANDLE stop=OpenEventW(EVENT_MODIFY_STATE,FALSE,STOP_NAME);
            if (!stop) result=6;
            else {
                if (!SetEvent(stop)) result=6;
                CloseHandle(stop);
            }
            if (!result) status=WaitForSingleObject(owner,5000);
        }
        if (acquired(status)) ReleaseMutex(owner);
        else result=6;
        CloseHandle(owner);
    } else if (GetLastError()!=ERROR_FILE_NOT_FOUND) result=6;
    // Do not race a still-running animation if it could not be stopped.
    if (!result) result=restore();
    unlock(command);
    return result;
}

static int run_session(void) {
    HANDLE command=command_lock();
    if (!command) return 6;
    HANDLE owner=CreateMutexW(NULL,FALSE,OWNER_NAME);
    if (!owner || !acquired(WaitForSingleObject(owner,0))) {
        if (owner) CloseHandle(owner);
        unlock(command);
        return 6;
    }
    SetLastError(ERROR_SUCCESS);
    HANDLE stop=CreateEventW(NULL,TRUE,FALSE,STOP_NAME);
    DWORD stop_error=GetLastError();
    SetLastError(ERROR_SUCCESS);
    HANDLE active=CreateEventW(NULL,TRUE,FALSE,nframes ? REACTIVE_NAME : STATIC_NAME);
    DWORD active_error=GetLastError();
    if (!stop || !active || stop_error==ERROR_ALREADY_EXISTS ||
        active_error==ERROR_ALREADY_EXISTS) {
        if (active) CloseHandle(active);
        if (stop) CloseHandle(stop);
        unlock(owner);
        unlock(command);
        return 6;
    }
    int ok=display(-1,1);
    if (ok) ok=SetEvent(active);
    if (ok) { puts("READY"); fflush(stdout); }
    unlock(command);
    int current=-1;
    ULONGLONG due=0;
    while (ok) {
        // A static session sleeps until explicitly stopped; only reactive
        // sessions wake to sample the physical left mouse button.
        DWORD status=WaitForSingleObject(stop,nframes ? 12 : INFINITE);
        if (status==WAIT_OBJECT_0) break;
        if (status!=WAIT_TIMEOUT || !nframes) { ok=0; break; }
        int down=(GetAsyncKeyState(VK_LBUTTON)&0x8000)!=0;
        ULONGLONG now=GetTickCount64();
        int next=select_frame(current,down,now,due);
        if (next!=current) {
            ok=display(next,0);
            if (next>=0) due=now+(ULONGLONG)delays[next];
            current=next;
        }
    }
    int result=restore();
    ResetEvent(active);
    CloseHandle(active);
    CloseHandle(stop);
    unlock(owner);
    return result ? result : (ok ? 0 : 4);
}

int wmain(int argc, wchar_t **argv) {
    if (argc!=2) return 2;
    if (!wcscmp(argv[1],L"--restore")) return stop_session();
    if (wcscmp(argv[1],L"--check") && wcscmp(argv[1],L"--run")) return 2;
    if (!load_plan()) return 3;
    if (!wcscmp(argv[1],L"--check")) return 0;
    wchar_t base[MAX_PATH];
    UINT length=GetSystemDirectoryW(base,MAX_PATH);
    if (!length || length>=MAX_PATH || !SetCurrentDirectoryW(base)) return 3;
    return run_session();
}
