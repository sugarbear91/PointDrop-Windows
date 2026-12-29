// Own the temporary cursor session. Only read the physical left button when animated.
#define WIN32_LEAN_AND_MEAN
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

typedef struct { DWORD role; int animated; HCURSOR image; } Slot;
static Slot slots[13];
static HCURSOR frames[32];
static int delays[32], count, nframes;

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
            if (nframes>=32 || opt<25 || opt>2000) return 0;
            delays[nframes]=opt;
            frames[nframes++]=h;
        }
    }
    int ok=feof(f) && count && animated<=4 && (!!animated==!!nframes);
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

int wmain(int argc, wchar_t **argv) {
    if (argc!=2) return 2;
    if (!wcscmp(argv[1],L"--restore")) return restore();
    if (!load_plan()) return 3;
    if (!wcscmp(argv[1],L"--check")) return 0;
    if (wcscmp(argv[1],L"--run")) return 2;
    HANDLE parent=GetStdHandle(STD_INPUT_HANDLE);
    DWORD available;
    if (!PeekNamedPipe(parent,NULL,0,NULL,&available,NULL)) return 2;
    wchar_t base[MAX_PATH];
    if (!GetSystemDirectoryW(base,MAX_PATH) || !SetCurrentDirectoryW(base)) return 3;
    int ok=display(-1,1);
    if(ok) { puts("READY"); fflush(stdout); }
    int current=-1;
    ULONGLONG due=0;
    // The anonymous pipe breaks even when the editor exits abnormally.
    while(ok && PeekNamedPipe(parent,NULL,0,NULL,&available,NULL) && !available) {
        if (nframes) {
            int down=(GetAsyncKeyState(VK_LBUTTON)&0x8000)!=0;
            ULONGLONG now=GetTickCount64();
            int next=select_frame(current,down,now,due);
            if (next!=current) {
                ok=display(next,0);
                if(next>=0) due=now+(ULONGLONG)delays[next];
                current=next;
            }
        }
        Sleep(nframes ? 12 : 100);
    }
    int result=restore();
    return result ? result : (ok ? 0 : 4);
}
